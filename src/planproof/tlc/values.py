"""A small parser for the TLA+ values that TLC prints, and for its state graphs."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_TOKEN = re.compile(
    r'\s*(?:(?P<string>"(?:[^"\\]|\\.)*")|(?P<number>-?\d+)|(?P<symbol>\|->|:>|@@|<<|>>|[\[\]{}(),])'
    r"|(?P<name>\w+))"
)


class _Parser:
    def __init__(self, text: str) -> None:
        self.tokens: list[tuple[str, str]] = []
        position = 0
        text = text.rstrip()
        while position < len(text):
            match = _TOKEN.match(text, position)
            if match is None:
                raise ValueError(f"cannot read TLA+ value at {text[position : position + 20]!r}")
            assert match.lastgroup is not None
            self.tokens.append((match.lastgroup, match[match.lastgroup]))
            position = match.end()
        self.index = 0

    def peek(self) -> str:
        return self.tokens[self.index][1] if self.index < len(self.tokens) else ""

    def take(self, expected: str | None = None) -> tuple[str, str]:
        token = self.tokens[self.index]
        if expected is not None and token[1] != expected:
            raise ValueError(f"expected {expected!r}, found {token[1]!r}")
        self.index += 1
        return token

    def items(self, close: str) -> Iterator[None]:
        while self.peek() != close:
            yield
            if self.peek() == ",":
                self.take()
        self.take(close)

    def value(self) -> Any:
        kind, text = self.take()
        if kind == "string":
            return text[1:-1].replace('\\"', '"').replace("\\\\", "\\")
        if kind == "number":
            return int(text)
        if kind == "name":
            return {"TRUE": True, "FALSE": False}.get(text, text)
        if text == "[":
            record: dict[Any, Any] = {}
            for _ in self.items("]"):
                key = self.take()[1]
                self.take("|->")
                record[key] = self.value()
            return record
        if text == "{":
            return [self.value() for _ in self.items("}")]
        if text == "<<":
            return tuple(self.value() for _ in self.items(">>"))
        if text == "(":
            function: dict[Any, Any] = {}
            while True:
                key = self.value()
                self.take(":>")
                function[key] = self.value()
                if self.take()[1] == ")":
                    return function
        raise ValueError(f"unexpected {text!r}")


def parse_value(text: str) -> Any:
    parser = _Parser(text)
    result = parser.value()
    if parser.index != len(parser.tokens):
        raise ValueError(f"trailing text in {text!r}")
    return result


def parse_state(text: str) -> dict[str, Any]:
    r"""Parse a conjunction such as ``/\ x = 1 /\ y = "a"``."""
    state = {}
    for part in re.split(r"(?:^|\n)/\\ ", text):
        if part.strip():
            name, _, value = part.partition(" = ")
            state[name.strip()] = parse_value(value)
    return state


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    action: str
    arguments: tuple[Any, ...]


@dataclass(frozen=True)
class StateGraph:
    states: dict[str, dict[str, Any]]
    edges: list[Edge]
    initial: tuple[str, ...]


_NODE = re.compile(r'^(-?\d+) \[label="((?:[^"\\]|\\.)*)"(.*)\];?$')
_EDGE = re.compile(r'^(-?\d+) -> (-?\d+) \[label="((?:[^"\\]|\\.)*)"')


def _unescape(text: str) -> str:
    return re.sub(r"\\(.)", lambda m: "\n" if m[1] == "n" else m[1], text)


def parse_label(label: str) -> tuple[str, tuple[Any, ...]]:
    """Split ``Create("r1","agent",[...])`` into a name and argument values."""
    name, bracket, rest = label.partition("(")
    if not bracket:
        return name, ()
    return name, parse_value(f"<<{rest[:-1]}>>")


def read_graph(path: Path) -> StateGraph:
    """Read the output of ``-dump dot,actionlabels``."""
    states: dict[str, dict[str, Any]] = {}
    edges: list[Edge] = []
    initial: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if edge := _EDGE.match(line):
            edges.append(Edge(edge[1], edge[2], *parse_label(_unescape(edge[3]))))
        elif node := _NODE.match(line):
            states.setdefault(node[1], parse_state(_unescape(node[2])))
            if "style = filled" in node[3]:
                initial.append(node[1])
    return StateGraph(states, edges, tuple(initial))
