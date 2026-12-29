"""The runtime monitor: decide one proposed action against one concrete state.

Meaning of the solver results
-----------------------------
All state variables, parameters and configuration values are pinned to constants before
the solver runs (``Schema.validate`` rejects anything incomplete).  Then:

Query 1, ``facts AND Inv(s) AND guards AND transition``
    SAT      the transition is enabled in exactly this state, and the model holds the
             unique successor state;
    UNSAT    at least one guard is false, or the stored state already breaks an invariant;
    UNKNOWN  no answer in time.

Query 2, ``query 1 AND NOT Inv(s')``
    UNSAT    the successor satisfies every invariant;
    SAT      the transition would break an invariant;
    UNKNOWN  no answer in time.

An action is allowed only for SAT followed by UNSAT.  Everything else, including any
exception, is a denial.
"""

from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import z3

from planproof.engine.definition import Action, Guard, Workflow
from planproof.engine.schema import (
    NOBODY,
    Fact,
    Interner,
    Pinner,
    Schema,
    SchemaError,
    State,
    View,
    read,
    uses_z3,
)


class Outcome(Enum):
    ALLOWED = "allowed"
    GUARD_VIOLATED = "guard_violated"
    INVARIANT_VIOLATED = "invariant_violated"
    CORRUPT_STATE = "corrupt_state"
    MALFORMED = "malformed"
    UNKNOWN_ACTION = "unknown_action"
    SOLVER_UNKNOWN = "solver_unknown"
    SOLVER_ERROR = "solver_error"
    #: The outcomes below come from the runtime service, not from the solver.
    UNKNOWN_PRINCIPAL = "unknown_principal"
    UNKNOWN_REQUEST = "unknown_request"
    STALE_VERSION = "stale_version"
    KEY_REUSED = "idempotency_key_reused"


@dataclass(frozen=True)
class Check:
    """One constraint as evaluated for this decision."""

    name: str
    satisfied: bool
    reason: str
    formula: str


@dataclass(frozen=True)
class Decision:
    allowed: bool
    outcome: Outcome
    action: str
    explanation: str
    checks: tuple[Check, ...] = ()
    unsat_core: tuple[str, ...] = ()
    transition_result: str = "not_run"
    invariant_result: str = "not_run"
    next_state: State | None = field(default=None, repr=False)
    latency_ms: float = 0.0

    @property
    def violated(self) -> tuple[str, ...]:
        return tuple(c.name for c in self.checks if not c.satisfied)


def denied(action: str, outcome: Outcome, explanation: str, **extra: Any) -> Decision:
    return Decision(False, outcome, action, explanation, **extra)


@dataclass
class _Compiled:
    """An action translated once; only the facts change between decisions."""

    action: Action
    state: Schema
    params: Schema
    s: View
    p: View
    c: View
    after: View
    guards: list[Guard]
    formulas: list[str]
    solver: z3.Solver
    violation: Any


class Monitor:
    @uses_z3
    def __init__(self, workflow: Workflow, timeout_ms: int = 1000) -> None:
        self.workflow = workflow
        self.timeout_ms = timeout_ms
        self._pinner = Pinner()
        self._compiled = {a.name: self._compile(a) for a in workflow.actions}

    @uses_z3
    def __del__(self) -> None:
        """Free the expressions under the lock, whichever thread drops the last reference."""
        self.__dict__.clear()

    def _compile(self, action: Action) -> _Compiled:
        w = self.workflow
        state, params = w.state_schema(action), w.param_schema(action)
        s, after = state.view("s"), state.view("s'")
        p, c = params.view("p"), w.config.view("c")
        guards = w.all_guards(action, s, p, c)
        invariants = w.invariants_for(action)
        solver = z3.Solver()
        solver.set("timeout", self.timeout_ms)
        solver.set("unsat_core", True)
        solver.set("core.minimize", True)
        for guard in guards:
            solver.assert_and_track(guard.formula, f"guard:{guard.name}")
        for invariant in invariants:
            solver.assert_and_track(invariant.formula(s, c), f"state:{invariant.name}")
        solver.add(w.transition(action, s, p, c, after))
        violation = z3.Not(z3.And([z3.BoolVal(True), *(i.formula(after, c) for i in invariants)]))
        formulas = [" ".join(str(g.formula).split()) for g in guards]
        return _Compiled(action, state, params, s, p, c, after, guards, formulas, solver, violation)

    def decide(
        self,
        state: Mapping[str, object],
        action: str,
        params: Mapping[str, object],
        config: Mapping[str, object],
    ) -> Decision:
        """Decide without side effects.  Never raises: every failure is a denial."""
        started = time.perf_counter()
        decision = self._fail_closed(state, action, params, config)
        elapsed = (time.perf_counter() - started) * 1000
        return Decision(**{**decision.__dict__, "latency_ms": elapsed})

    @uses_z3
    def _fail_closed(
        self,
        state: Mapping[str, object],
        action: str,
        params: Mapping[str, object],
        config: Mapping[str, object],
    ) -> Decision:
        try:
            return self._decide(state, action, params, config)
        except SchemaError as error:
            return denied(action, Outcome.MALFORMED, f"Malformed proposal: {error}.")
        except Exception as error:  # whatever went wrong, the answer is no
            return denied(
                action, Outcome.SOLVER_ERROR, f"Verification failed: {type(error).__name__}."
            )

    def _decide(
        self,
        state: Mapping[str, object],
        action: str,
        params: Mapping[str, object],
        config: Mapping[str, object],
    ) -> Decision:
        compiled = self._compiled.get(action)
        if compiled is None:
            return denied(action, Outcome.UNKNOWN_ACTION, "This action is not in the model.")
        w = self.workflow
        state_values = compiled.state.validate(state)
        param_values = compiled.params.validate(params)
        config_values = w.config.validate(config)
        # The induction proofs assume that actors and requests are somebody and something.
        if param_values["actor"] == NOBODY or state_values.get("id") == NOBODY:
            raise SchemaError(f"{NOBODY!r} cannot name an actor or a request")
        interner = Interner()
        pin = self._pinner.pin
        facts = [
            *pin(compiled.state, compiled.s, state_values, interner),
            *pin(compiled.params, compiled.p, param_values, interner),
            *pin(w.config, compiled.c, config_values, interner),
        ]
        solver = compiled.solver
        solver.push()
        try:
            solver.add([f.formula for f in facts])
            return self._solve(compiled, facts, interner)
        finally:
            solver.pop()

    def _solve(self, compiled: _Compiled, facts: list[Fact], interner: Interner) -> Decision:
        name, solver = compiled.action.name, compiled.solver
        first = solver.check()
        if first == z3.sat:  # then every guard is true, there is nothing left to evaluate
            checks = tuple(
                Check(g.name, True, g.reason, formula)
                for g, formula in zip(compiled.guards, compiled.formulas, strict=True)
            )
        else:
            checks = self._evaluate(compiled, facts)
        if first == z3.unsat:
            core = tuple(sorted(str(c) for c in solver.unsat_core()))
            failed = [c for c in checks if not c.satisfied]
            if not failed:
                broken = ", ".join(c.removeprefix("state:") for c in core)
                return denied(
                    name,
                    Outcome.CORRUPT_STATE,
                    f"The stored state already violates: {broken}.",
                    checks=checks,
                    unsat_core=core,
                    transition_result="unsat",
                )
            return denied(
                name,
                Outcome.GUARD_VIOLATED,
                " ".join(c.reason for c in failed),
                checks=checks,
                unsat_core=core,
                transition_result="unsat",
            )
        if first != z3.sat:
            return denied(
                name,
                Outcome.SOLVER_UNKNOWN,
                f"The solver gave no answer ({solver.reason_unknown()}).",
                checks=checks,
                transition_result="unknown",
            )
        successor = read(compiled.state, compiled.after, solver.model(), interner)
        solver.add(compiled.violation)
        second = solver.check()
        if second != z3.unsat:
            broken_after = second == z3.sat
            return denied(
                name,
                Outcome.INVARIANT_VIOLATED if broken_after else Outcome.SOLVER_UNKNOWN,
                "The resulting state would violate an invariant."
                if broken_after
                else "The solver could not confirm the invariants.",
                checks=checks,
                transition_result="sat",
                invariant_result=str(second),
            )
        return Decision(
            True,
            Outcome.ALLOWED,
            name,
            "Every guard holds and the resulting state satisfies every invariant.",
            checks=checks,
            transition_result="sat",
            invariant_result="unsat",
            next_state=successor,
        )

    def _evaluate(self, compiled: _Compiled, facts: list[Fact]) -> tuple[Check, ...]:
        """Evaluate each guard separately, because an unsat core names only some of them."""
        substitution = [(fact.variable, fact.constant) for fact in facts]
        # One substitution over the conjunction is much cheaper than one per guard.
        together = z3.And([g.formula for g in compiled.guards])
        evaluated = z3.substitute(together, *substitution).children()
        return tuple(
            Check(
                g.name,
                z3.is_true(z3.simplify(result)),
                g.reason,
                formula,
            )
            for g, formula, result in zip(
                compiled.guards, compiled.formulas, evaluated, strict=True
            )
        )
