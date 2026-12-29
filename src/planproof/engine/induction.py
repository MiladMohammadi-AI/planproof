"""Prove that a workflow definition preserves its invariants, for all values.

TLC explores a small finite instance exhaustively.  This module asks a different
question of the Z3 encoding: starting from *any* state that satisfies the invariants,
with *any* parameters and *any* admissible configuration, can one step break them?  An
UNSAT answer to that question is an inductive proof that is independent of the number
of requests, the amounts and the limits.

Obligations
    init            the initial state satisfies the invariants
    step(A)         action A on request i preserves the invariants of i
    interference(A) action A on request i preserves the invariants of any other request j
    edges(A)        A changes the status only along an edge of the lifecycle
    enabled(A)      some state satisfying the invariants lets A happen; without this the
                    proofs about A could hold vacuously
    time            letting any amount of time pass preserves the invariants

The proof is about the encoding in ``planproof.workflows``.  It says nothing about
liveness, about the database layer or about Python itself.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import z3

from planproof.engine.definition import Action, Scope, Workflow
from planproof.engine.schema import NOBODY, Kind, Schema, View, uses_z3


@dataclass(frozen=True)
class Obligation:
    workflow: str
    name: str
    result: str  #: "proved", "refuted" or "unknown"
    duration_ms: float
    counterexample: dict[str, str] | None = None


@dataclass(frozen=True)
class Ablation:
    """What breaks when one guard is removed."""

    workflow: str
    action: str
    guard: str
    broken: tuple[str, ...]  #: invariants, or "edges", that can no longer be proved


def _typing(schema: Schema, view: View) -> list[Any]:
    """What ``Schema.validate`` guarantees about every stored value."""
    return [
        view.expressions[f.name] >= (f.minimum or 0)
        for f in schema.fields
        if f.kind is Kind.IDENT or f.minimum is not None
    ]


def _defaults(schema: Schema, view: View, skip: tuple[str, ...] = ()) -> list[Any]:
    facts = []
    for f in schema.fields:
        if f.name in skip:
            continue
        variable = view.expressions[f.name]
        if f.kind is Kind.ENUM:
            assert f.domain is not None
            facts.append(variable == f.domain[str(f.default)])
        elif f.kind is Kind.IDENT:
            assert f.default == NOBODY
            facts.append(variable == 0)
        else:
            facts.append(variable == f.default)
    return facts


class Prover:
    @uses_z3
    def __init__(self, workflow: Workflow, timeout_ms: int = 20_000) -> None:
        self.w = workflow
        self.timeout_ms = timeout_ms
        self.c = workflow.config.view("c")
        self.background = [
            *_typing(workflow.config, self.c),
            *workflow.config_assumptions(self.c),
        ]

    @uses_z3
    def __del__(self) -> None:
        """Free the expressions under the lock, whichever thread drops the last reference."""
        self.__dict__.clear()

    def _views(self) -> tuple[View, View]:
        """Two requests that share one copy of the shared variables."""
        shared = self.w.shared.view("shared").expressions
        return (
            View({**self.w.instance.view("i").expressions, **shared}),
            View({**self.w.instance.view("j").expressions, **shared}),
        )

    def _invariant(self, view: View, *, shared_only: bool = False) -> Any:
        chosen = [i for i in self.w.invariants if i.shared or not shared_only]
        return z3.And([z3.BoolVal(True), *(i.formula(view, self.c) for i in chosen)])

    def _prove(self, name: str, assumptions: list[Any], goal: Any) -> Obligation:
        solver = z3.Solver()
        solver.set("timeout", self.timeout_ms)
        solver.add(*self.background, *assumptions, z3.Not(goal))
        started = time.perf_counter()
        result = solver.check()
        elapsed = (time.perf_counter() - started) * 1000
        counterexample = None
        if result == z3.sat:
            model = solver.model()
            counterexample = {str(d): str(model[d]) for d in model.decls()}
        verdict = "proved" if result == z3.unsat else "refuted" if result == z3.sat else "unknown"
        return Obligation(self.w.key, name, verdict, elapsed, counterexample)

    def _satisfiable(self, name: str, assumptions: list[Any]) -> Obligation:
        solver = z3.Solver()
        solver.set("timeout", self.timeout_ms)
        started = time.perf_counter()
        result = solver.check(*self.background, *assumptions)
        elapsed = (time.perf_counter() - started) * 1000
        verdict = "proved" if result == z3.sat else "refuted" if result == z3.unsat else "unknown"
        return Obligation(self.w.key, name, verdict, elapsed)

    @uses_z3
    def prove(self) -> list[Obligation]:
        i, _ = self._views()
        initial = [*_typing(self.w.full, i), *_defaults(self.w.full, i, skip=("id",))]
        obligations = [self._prove("init", [*initial, i.id != 0], self._invariant(i))]
        for action in self.w.actions:
            obligations += self._prove_action(action)
        obligations.append(self._prove_time())
        return obligations

    @uses_z3
    def ablate(self) -> list[Ablation]:
        """Remove each guard in turn and record which guarantees it was protecting.

        An empty result means that the remaining guards and lemmas already imply the
        invariants, i.e. the guard is redundant for safety (defence in depth) or
        serves a purpose that no invariant expresses.
        """
        results = []
        for action in self.w.actions:
            p = self.w.param_schema(action).view("p")
            i, _ = self._views()
            for guard in self.w.all_guards(action, i, p, self.c):
                broken = set()
                together = self._prove_action(action, without=guard.name)
                if any(o.result != "proved" for o in together):
                    broken = {
                        o.name.rsplit("/", 1)[-1]
                        for o in self._prove_action(action, without=guard.name, each=True)
                        if o.result != "proved"
                    }
                results.append(Ablation(self.w.key, action.name, guard.name, tuple(sorted(broken))))
        return results

    def _goals(
        self, name: str, view: View, *, shared_only: bool = False, each: bool
    ) -> list[tuple[str, Any]]:
        if not each:
            return [(name, self._invariant(view, shared_only=shared_only))]
        return [
            (f"{name}/{i.name}", i.formula(view, self.c))
            for i in self.w.invariants
            if i.shared or not shared_only
        ]

    def _prove_action(
        self, action: Action, without: str | None = None, each: bool = False
    ) -> list[Obligation]:
        """All obligations of one action, optionally with a guard left out."""
        w, (i, j) = self.w, self._views()
        schema = w.state_schema(action)
        params = w.param_schema(action)
        p = params.view("p")
        after = schema.view("after")
        actor_is_somebody = p.actor != 0
        step = [
            *_typing(w.full, i),
            *_typing(params, p),
            actor_is_somebody,
            *(g.formula for g in w.all_guards(action, i, p, self.c) if g.name != without),
            *w.transition(action, i, p, self.c, after),
        ]
        shared_only = action.scope is Scope.SHARED
        before = [*step, i.id != 0, self._invariant(i, shared_only=shared_only)]
        obligations = []
        if without is None:
            obligations.append(self._satisfiable(f"enabled({action.name})", before))
        for name, goal in self._goals(
            f"step({action.name})", after, shared_only=shared_only, each=each
        ):
            obligations.append(self._prove(name, before, goal))
        if not shared_only:
            follows_edge = z3.Or(
                after.status == i.status,
                *(
                    z3.And(i.status == w.status[a], after.status == w.status[b])
                    for a, b in sorted(w.edges)
                ),
            )
            name = f"edges({action.name})"
            obligations.append(self._prove(f"{name}/edges" if each else name, before, follows_edge))
        # The other request keeps its own fields and sees the new shared state.
        if not w.shared.fields:
            return obligations
        j_after = View(
            {
                **{f.name: j.expressions[f.name] for f in w.instance.fields},
                **{f.name: after.expressions[f.name] for f in w.shared.fields},
            }
        )
        others = [*before, self._invariant(j), *_typing(w.full, j), j.id != 0]
        if not shared_only:
            others.append(i.id != j.id)
        for name, goal in self._goals(f"interference({action.name})", j_after, each=each):
            obligations.append(self._prove(name, others, goal))
        return obligations

    def _prove_time(self) -> Obligation:
        i, _ = self._views()
        elapsed = z3.Int("elapsed")
        remaining = z3.If(i.ttl > elapsed, i.ttl - elapsed, 0)
        later = View({**i.expressions, "ttl": remaining})
        return self._prove(
            "time",
            [*_typing(self.w.full, i), i.id != 0, elapsed >= 0, self._invariant(i)],
            self._invariant(later),
        )
