"""Typed state variables and their translation to and from Z3."""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from enum import Enum
from functools import wraps
from typing import Any

import z3

Value = int | bool | str
State = dict[str, Value]

_Z3_LOCK = threading.RLock()


def uses_z3[**P, R](function: Callable[P, R]) -> Callable[P, R]:
    """Let only one thread at a time run functions that touch Z3.

    Z3's default context is not thread safe, and that includes creating *and freeing*
    expressions.  A ``with`` block inside a function would release the lock before the
    local expressions are freed.  Here the function has returned, and its locals are gone,
    before the lock is released.  The result must therefore not contain expressions,
    unless the caller holds the lock or keeps them alive.  Objects that own expressions
    free them in a ``__del__`` with this decorator.
    """

    @wraps(function)
    def locked(*args: P.args, **kwargs: P.kwargs) -> R:
        with _Z3_LOCK:
            return function(*args, **kwargs)

    return locked


#: Identifier that stands for "nobody" or "nothing", as in the TLA+ models.
NOBODY = "none"


class SchemaError(ValueError):
    """A state, parameter set or configuration does not match its schema."""


class Kind(Enum):
    INT = "int"
    BOOL = "bool"
    ENUM = "enum"
    IDENT = "ident"


class Domain:
    """A finite set of names, available as Z3 constants through attribute access."""

    def __init__(self, name: str, values: Iterable[str]) -> None:
        self.name = name
        self.values = tuple(values)
        self.sort, constants = z3.EnumSort(name, [f"{name}.{v}" for v in self.values])
        self._constants = dict(zip(self.values, constants, strict=True))

    def __getattr__(self, value: str) -> Any:
        try:
            return self.__dict__["_constants"][value]
        except KeyError:
            raise AttributeError(f"{value!r} is not in this domain") from None

    def __getitem__(self, value: str) -> Any:
        return self._constants[value]

    def __contains__(self, value: object) -> bool:
        return value in self._constants

    def among(self, expression: Any, *values: str) -> Any:
        return z3.Or([expression == self._constants[v] for v in values])


@dataclass(frozen=True)
class Field:
    name: str
    kind: Kind
    default: Value
    domain: Domain | None = None
    minimum: int | None = None

    def const(self, prefix: str) -> Any:
        name = f"{prefix}.{self.name}"
        if self.kind is Kind.BOOL:
            return z3.Bool(name)
        if self.kind is Kind.ENUM:
            assert self.domain is not None
            return z3.Const(name, self.domain.sort)
        return z3.Int(name)

    def check(self, value: object) -> Value:
        """Validate strictly: no coercion, so ``True`` is never accepted as ``1``."""
        if self.kind is Kind.BOOL:
            if isinstance(value, bool):
                return value
        elif self.kind is Kind.INT:
            if isinstance(value, int) and not isinstance(value, bool):
                if self.minimum is not None and value < self.minimum:
                    raise SchemaError(f"{self.name} must be at least {self.minimum}")
                return value
        elif (
            isinstance(value, str)
            and value
            and (self.kind is Kind.IDENT or (self.domain is not None and value in self.domain))
        ):
            return value
        raise SchemaError(f"{self.name} has an invalid value: {value!r}")


def integer(name: str, default: int = 0, *, minimum: int | None = 0) -> Field:
    return Field(name, Kind.INT, default, minimum=minimum)


def boolean(name: str, default: bool = False) -> Field:
    return Field(name, Kind.BOOL, default)


def ident(name: str) -> Field:
    return Field(name, Kind.IDENT, NOBODY)


def choice(name: str, domain: Domain, default: str) -> Field:
    return Field(name, Kind.ENUM, default, domain=domain)


class View:
    """Attribute access to a set of Z3 constants, e.g. ``s.status``."""

    def __init__(self, expressions: Mapping[str, Any]) -> None:
        self.expressions = dict(expressions)

    def __getattr__(self, name: str) -> Any:
        try:
            return self.__dict__["expressions"][name]
        except KeyError:
            raise AttributeError(name) from None


class Schema:
    """An ordered set of fields that must always be complete."""

    def __init__(self, fields: Iterable[Field]) -> None:
        self.fields = tuple(fields)
        self.by_name = {f.name: f for f in self.fields}
        if len(self.by_name) != len(self.fields):
            raise ValueError("duplicate field names")

    def __add__(self, other: Schema) -> Schema:
        return Schema(self.fields + other.fields)

    def view(self, prefix: str) -> View:
        return View({f.name: f.const(prefix) for f in self.fields})

    def defaults(self) -> State:
        return {f.name: f.default for f in self.fields}

    def validate(self, values: Mapping[str, object]) -> State:
        """Return checked values.  Missing or unknown names are errors.

        Completeness matters for soundness: a variable without a value would be
        existentially quantified by the solver, and SAT would then only mean that
        *some* value permits the action.
        """
        unknown = sorted(set(values) - set(self.by_name))
        missing = sorted(set(self.by_name) - set(values))
        if unknown or missing:
            raise SchemaError(f"unknown fields {unknown}, missing fields {missing}")
        return {name: f.check(values[name]) for name, f in self.by_name.items()}


class Interner:
    """Map the identifiers of one decision to distinct integers.

    Only equality between identifiers matters, so any injective mapping is exact.
    """

    def __init__(self) -> None:
        self._codes: dict[str, int] = {NOBODY: 0}
        self._names: list[str] = [NOBODY]

    def code(self, name: str) -> int:
        if name not in self._codes:
            self._codes[name] = len(self._names)
            self._names.append(name)
        return self._codes[name]

    def name(self, code: int) -> str:
        return self._names[code]


@dataclass(frozen=True)
class Fact:
    """``variable == constant``, kept in both forms."""

    variable: Any
    constant: Any
    formula: Any


class Pinner:
    """Builds facts and remembers them, because building Z3 terms is the slow part."""

    LIMIT = 50_000

    def __init__(self) -> None:
        self._facts: dict[tuple[int, str, Value], Fact] = {}

    def pin(self, schema: Schema, view: View, values: State, interner: Interner) -> list[Fact]:
        """Constrain every variable of ``view`` to its concrete value."""
        if len(self._facts) > self.LIMIT:
            self._facts.clear()
        facts = []
        for f in schema.fields:
            value = values[f.name]
            if f.kind is Kind.IDENT:
                value = interner.code(str(value))
            key = (id(view), f.name, value)
            fact = self._facts.get(key)
            if fact is None:
                variable = view.expressions[f.name]
                if f.kind is Kind.ENUM:
                    assert f.domain is not None
                    constant = f.domain[str(value)]
                elif f.kind is Kind.BOOL:
                    constant = z3.BoolVal(value)
                else:
                    constant = z3.IntVal(value)
                fact = self._facts[key] = Fact(variable, constant, variable == constant)
            facts.append(fact)
        return facts


def read(schema: Schema, view: View, model: Any, interner: Interner) -> State:
    """Decode the values that a Z3 model gives to ``view``."""
    state: State = {}
    for f in schema.fields:
        result = model.eval(view.expressions[f.name], model_completion=False)
        if f.kind is Kind.BOOL:
            state[f.name] = z3.is_true(result)
        elif f.kind is Kind.ENUM:
            state[f.name] = str(result).rsplit(".", 1)[-1]
        elif f.kind is Kind.IDENT:
            state[f.name] = interner.name(result.as_long())
        else:
            state[f.name] = result.as_long()
    return state
