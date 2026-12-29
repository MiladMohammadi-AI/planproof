"""The vocabulary in which a workflow is written once and used everywhere.

A definition mirrors a TLA+ module: guards are preconditions, effects are the primed
assignments, and everything an effect does not mention stays unchanged.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from functools import cached_property
from typing import Any

import z3

from planproof.engine.schema import Domain, Field, Schema, View, choice, ident


@dataclass(frozen=True)
class Guard:
    name: str
    formula: Any
    reason: str


class Scope(Enum):
    INSTANCE = "instance"  #: reads and writes one request plus the shared state
    SHARED = "shared"  #: reads and writes the shared state only


@dataclass(frozen=True)
class Action:
    """One transition.  ``tla`` names the corresponding action of the TLA+ module."""

    name: str
    tla: str
    description: str
    guards: Callable[[View, View, View], list[Guard]]
    effects: Callable[[View, View, View], dict[str, Any]]
    params: tuple[Field, ...] = ()
    scope: Scope = Scope.INSTANCE
    system: bool = False  #: performed by the workflow engine, never by a principal
    protected: bool = False  #: has an external side effect
    needs_version: bool = False  #: the caller must name the state version they reviewed


@dataclass(frozen=True)
class Invariant:
    """A state predicate.  ``tla`` is None for lemmas that only support the induction."""

    name: str
    formula: Callable[[View, View], Any]
    description: str
    tla: str | None = None
    shared: bool = False


@dataclass(frozen=True)
class Workflow:
    key: str
    title: str
    module: str
    roles: Domain
    status: Domain
    instance: Schema
    shared: Schema
    config: Schema
    config_defaults: dict[str, int]
    config_assumptions: Callable[[View], list[Any]]
    actions: tuple[Action, ...]
    invariants: tuple[Invariant, ...]
    terminal: frozenset[str]
    edges: frozenset[tuple[str, str]]  #: AllowedEdges in the TLA+ module
    create: str  #: the action that brings a request into existence
    argument_fields: tuple[str, ...]  #: what an approval is about
    principals: dict[str, str] = field(default_factory=dict)  #: synthetic demo principals

    @cached_property
    def by_name(self) -> dict[str, Action]:
        return {a.name: a for a in self.actions}

    @cached_property
    def full(self) -> Schema:
        return self.instance + self.shared

    def state_schema(self, action: Action) -> Schema:
        return self.full if action.scope is Scope.INSTANCE else self.shared

    def param_schema(self, action: Action) -> Schema:
        return Schema((ident("actor"), choice("role", self.roles, "system"), *action.params))

    def invariants_for(self, action: Action) -> tuple[Invariant, ...]:
        if action.scope is Scope.INSTANCE:
            return self.invariants
        return tuple(i for i in self.invariants if i.shared)

    def all_guards(self, action: Action, s: View, p: View, c: View) -> list[Guard]:
        """The action's own guards plus the rule about who drives system steps."""
        if action.system:
            who = Guard("system_only", p.role == self.roles.system, "Only the engine does this.")
        else:
            who = Guard(
                "not_system", p.role != self.roles.system, "A named principal must do this."
            )
        return [who, *action.guards(s, p, c)]

    def transition(self, action: Action, s: View, p: View, c: View, after: View) -> list[Any]:
        """The next-state relation, including the frame condition."""
        effects = action.effects(s, p, c)
        schema = self.state_schema(action)
        stray = set(effects) - set(schema.by_name)
        if stray:
            raise ValueError(f"{action.name} writes unknown fields {sorted(stray)}")
        return [
            after.expressions[f.name] == effects.get(f.name, s.expressions[f.name])
            for f in schema.fields
        ]


def implies(a: Any, b: Any) -> Any:
    return z3.Implies(a, b)


def when(condition: Any, then: Any, otherwise: Any) -> Any:
    return z3.If(condition, then, otherwise)
