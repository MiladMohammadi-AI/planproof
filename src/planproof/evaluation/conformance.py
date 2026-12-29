"""Compare the runtime monitor with the state graph that TLC explored.

For every reachable state of a finite model, and for every action with every parameter
of the finite domain, the monitor must allow the action exactly when TLC has such an
edge, and must compute exactly the successor state that TLC computed.

This is exhaustive over the finite graph (or a seeded sample of its states, where the
report says so).  It is a test of the monitor, not a proof about it.
"""

from __future__ import annotations

import json
import os
import random
import re
import tempfile
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from planproof.engine.definition import Scope
from planproof.engine.monitor import Decision, Monitor
from planproof.engine.schema import State
from planproof.paths import project_root
from planproof.registry import ModelConfig, load_registry
from planproof.runtime.clock import remaining
from planproof.tlc.runner import PASSED, run
from planproof.tlc.values import StateGraph, read_graph
from planproof.workflows import WORKFLOWS

SEED = 20261229
MAX_STATES = 600  #: larger graphs are sampled

TlaState = dict[str, Any]


@dataclass
class Report:
    config: str
    workflow: str
    states_in_graph: int
    states_compared: int
    exhaustive: bool
    decisions: int = 0
    distinct_decisions: int = 0  #: solver runs; repeated questions are answered from a cache
    allowed: int = 0
    denied: int = 0
    time_steps: int = 0
    mismatches: list[dict[str, Any]] = field(default_factory=list)

    @property
    def agreement(self) -> float:
        return 1 - len(self.mismatches) / max(1, self.decisions + self.time_steps)


# --- Abstraction: how a TLA+ state looks to the monitor -------------------------------


def _refund(s: TlaState, r: str, role: Callable[[str], str]) -> State:
    approval, evidence = s["approval"][r], s["exec"][r]
    return {
        "id": r,
        "status": s["status"][r],
        "amount": s["args"][r]["amount"],
        "payee": s["args"][r]["payee"],
        "requester": s["requester"][r],
        "approver": approval["by"],
        "approver_role": role(approval["by"]),
        "approved_amount": approval["args"]["amount"],
        "approved_payee": approval["args"]["payee"],
        "ttl": s["ttl"][r],
        "amendments": s["amends"][r],
        "exec_count": evidence["count"],
        "exec_role": role(evidence["actor"]),
        "exec_amount": evidence["args"]["amount"],
        "exec_payee": evidence["args"]["payee"],
        "exec_approver": evidence["approval"]["by"],
        "exec_approver_role": role(evidence["approval"]["by"]),
        "exec_approved_amount": evidence["approval"]["args"]["amount"],
        "exec_approved_payee": evidence["approval"]["args"]["payee"],
        "exec_ttl": evidence["ttl"],
        "spent": s["spent"],
    }


def _access(s: TlaState, r: str, role: Callable[[str], str]) -> State:
    approval, evidence = s["approval"][r], s["grant"][r]
    return {
        "id": r,
        "status": s["status"][r],
        "permission": s["perm"][r],
        "restricted": s["perm"][r] == "prod.admin",
        "requester": s["requester"][r],
        "approver": approval["by"],
        "approver_role": role(approval["by"]),
        "approved_permission": approval["perm"],
        "ttl": s["ttl"][r],
        "amendments": s["amends"][r],
        "grant_count": evidence["count"],
        "grant_role": role(evidence["actor"]),
        "grant_permission": evidence["perm"],
        "grant_restricted": evidence["perm"] == "prod.admin",
        "grant_approver": evidence["approval"]["by"],
        "grant_approver_role": role(evidence["approval"]["by"]),
        "grant_approved_permission": evidence["approval"]["perm"],
        "grant_ttl": evidence["ttl"],
    }


def _operations(s: TlaState, w: str, role: Callable[[str], str]) -> State:
    evidence = s["start"][w]
    return {
        "id": w,
        "status": s["status"][w],
        "technician": s["tech"][w],
        "authorizer": s["auth"][w],
        "authorizer_role": role(s["auth"][w]),
        "ttl": s["ttl"][w],
        "inspector": s["inspector"][w],
        "inspector_role": role(s["inspector"][w]),
        "start_count": evidence["count"],
        "start_authorizer": evidence["auth"],
        "start_authorizer_role": role(evidence["auth"]),
        "start_ttl": evidence["ttl"],
        "start_energized": evidence["energized"],
        "start_lock": evidence["lock"],
        "energized": s["energized"],
        "lock": s["lock"],
        "ready": s["ready"],
        "operating": s["operating"],
    }


@dataclass(frozen=True)
class Abstraction:
    state: Callable[[TlaState, str, Callable[[str], str]], State]
    roles: dict[str, str]
    default_role: str  #: the role stored while nobody has acted yet
    constants: dict[str, str]  #: runtime configuration name -> TLA+ constant
    #: Turn the third TLA+ argument, if there is one, into runtime parameters.
    argument: Callable[[Any], dict[str, Any]] = lambda _: {}


ABSTRACTIONS = {
    "refund": Abstraction(
        _refund,
        {"agent": "agent", "alice": "reviewer", "bob": "reviewer"},
        "viewer",
        {
            "request_limit": "RequestLimit",
            "approval_threshold": "ApprovalThreshold",
            "budget": "Budget",
            "approval_ttl": "ApprovalTTL",
            "max_amendments": "MaxAmendments",
        },
        lambda x: {"amount": x["amount"], "payee": x["payee"]},
    ),
    "access": Abstraction(
        _access,
        {
            "assistant": "assistant",
            "emma": "employee",
            "max": "manager",
            "sara": "security",
            "omar": "security",
        },
        "employee",
        {
            "approval_ttl": "ApprovalTTL",
            "grant_ttl": "GrantTTL",
            "max_amendments": "MaxAmendments",
        },
        lambda p: {"permission": p, "restricted": p == "prod.admin"},
    ),
    "operations": Abstraction(
        _operations,
        {
            "agent": "operator",
            "tom": "technician",
            "ines": "inspector",
            "ivan": "inspector",
            "sue": "supervisor",
        },
        "operator",
        {"auth_ttl": "AuthTTL"},
    ),
}


def model_constants(config: ModelConfig) -> dict[str, int]:
    """Read the integer constants of a TLC configuration."""
    text = "\n".join(config.sections()["CONSTANTS"])
    return {k: int(v) for k, v in re.findall(r"(\w+) = (\d+)", text)}


class Comparison:
    """Compares the monitor with one graph."""

    def __init__(self, config: ModelConfig, graph: StateGraph) -> None:
        self.config = config
        self.graph = graph
        self.workflow = WORKFLOWS[config.workflow]
        self.abstraction = ABSTRACTIONS[config.workflow]
        self.monitor = Monitor(self.workflow, timeout_ms=10_000)
        constants = model_constants(config)
        self.settings = {k: constants[v] for k, v in self.abstraction.constants.items()}
        self.edges: dict[tuple[str, str, str], str] = {}
        values: dict[str, Any] = {}
        actors: set[str] = set()
        for edge in graph.edges:
            self.edges[edge.source, edge.action, repr(edge.arguments)] = edge.target
            for extra in edge.arguments[2:]:
                values[repr(extra)] = extra
            actors.update(
                a for a in edge.arguments if isinstance(a, str) and a in self.abstraction.roles
            )
        self.values = [values[k] for k in sorted(values)]
        self.actors = sorted(actors)
        # decide() is a pure function, and many graph states look the same to one request.
        self.cache: dict[str, Decision] = {}

    def role(self, actor: str) -> str:
        return self.abstraction.roles.get(actor, self.abstraction.default_role)

    def abstract(self, state: TlaState, request: str) -> State:
        return self.abstraction.state(state, request, self.role)

    def decide(self, state: State, action: str, params: State, report: Report) -> Decision:
        key = repr((action, sorted(state.items()), sorted(params.items())))
        if key not in self.cache:
            report.distinct_decisions += 1
            self.cache[key] = self.monitor.decide(state, action, params, self.settings)
        return self.cache[key]

    def compare(self, node: str, report: Report) -> None:
        state = self.graph.states[node]
        requests = sorted(state["status"])
        for action in self.workflow.actions:
            shared = action.scope is Scope.SHARED
            for request in requests[:1] if shared else requests:
                concrete = self.abstract(state, request)
                if shared:
                    concrete = {f.name: concrete[f.name] for f in self.workflow.shared.fields}
                for actor in ["engine"] if action.system else self.actors:
                    for value in self.values if action.params else [None]:
                        arguments: list[Any] = [] if shared else [request]
                        if not action.system:
                            arguments.append(actor)
                        params: dict[str, Any] = {"actor": actor, "role": "system"}
                        if not action.system:
                            params["role"] = self.role(actor)
                        if value is not None:
                            arguments.append(value)
                            params |= self.abstraction.argument(value)
                        target = self.edges.get((node, action.tla, repr(tuple(arguments))))
                        decision = self.decide(concrete, action.name, params, report)
                        expected = None
                        if target is not None:
                            expected = self.abstract(self.graph.states[target], request)
                            if shared:
                                expected = {k: expected[k] for k in concrete}
                        report.decisions += 1
                        report.allowed += decision.allowed
                        report.denied += not decision.allowed
                        if decision.next_state != expected:
                            report.mismatches.append(
                                {
                                    "node": node,
                                    "action": action.name,
                                    "arguments": repr(arguments),
                                    "tlc": expected,
                                    "monitor": decision.next_state,
                                    "outcome": decision.outcome.value,
                                }
                            )
        target = self.edges.get((node, "Tick", "()"))
        if target is not None:
            self._compare_time(node, target, report)

    def _compare_time(self, node: str, target: str, report: Report) -> None:
        """One TLA+ tick corresponds to one second of the runtime clock."""
        now = 1_000
        for request in self.graph.states[node]["status"]:
            before = self.abstract(self.graph.states[node], request)
            expires_at = now + int(before["ttl"])
            later = {**before, "ttl": remaining(expires_at, now + 1)}
            report.time_steps += 1
            if later != self.abstract(self.graph.states[target], request):
                report.mismatches.append({"node": node, "action": "Tick", "monitor": later})


def export_graph(config: ModelConfig) -> StateGraph:
    with tempfile.TemporaryDirectory(prefix="planproof-graph-") as folder:
        path = Path(folder) / "graph.dot"
        result, log = run(config, graph=path)
        if result.status != PASSED:
            raise RuntimeError(f"TLC did not pass for {config.name}:\n{log[-2000:]}")
        graph = read_graph(path)
    if len(graph.states) != result.distinct_states:
        raise RuntimeError(f"incomplete state graph for {config.name}")
    return graph


_worker: Comparison | None = None


def _start_worker(name: str, graph: StateGraph) -> None:
    global _worker
    _worker = Comparison(load_registry().find(name), graph)


def _compare_chunk(nodes: list[str]) -> Report:
    assert _worker is not None
    report = Report(_worker.config.name, _worker.workflow.key, 0, len(nodes), False)
    for node in nodes:
        _worker.compare(node, report)
    return report


def check(
    config: ModelConfig,
    *,
    max_states: int = MAX_STATES,
    processes: int | None = None,
    graph: StateGraph | None = None,
) -> Report:
    graph = graph or export_graph(config)
    # TLC numbers the states differently in each run, so the sample is drawn by content.
    nodes = sorted(graph.states, key=lambda n: str(graph.states[n]))
    exhaustive = len(nodes) <= max_states
    if not exhaustive:
        nodes = random.Random(SEED).sample(nodes, max_states)  # noqa: S311
    total = Report(config.name, config.workflow, len(graph.states), len(nodes), exhaustive)
    processes = processes or max(1, min(8, (os.cpu_count() or 2) // 2))
    # States that look alike to a request go to the same worker, where the cache helps.
    nodes.sort(key=lambda n: repr(sorted(graph.states[n]["status"].items())))
    size = max(1, len(nodes) // (processes * 4))
    chunks = [nodes[i : i + size] for i in range(0, len(nodes), size)]
    with ProcessPoolExecutor(processes, None, _start_worker, (config.name, graph)) as pool:
        for part in pool.map(_compare_chunk, chunks):
            for name in ("decisions", "distinct_decisions", "allowed", "denied", "time_steps"):
                setattr(total, name, getattr(total, name) + getattr(part, name))
            total.mismatches += part.mismatches
    return total


def run_conformance() -> int:
    registry = load_registry()
    configs = [
        registry.find(name) for s in registry.specifications.values() for name in s.conformance
    ]
    with ThreadPoolExecutor(max_workers=len(configs)) as pool:
        graphs = list(pool.map(export_graph, configs))
    reports = []
    for config, graph in zip(configs, graphs, strict=True):
        report = check(config, graph=graph)
        reports.append(report)
        scope = "all" if report.exhaustive else f"{report.states_compared} sampled"
        print(
            f"{report.config:<22}{report.states_in_graph:>7} states ({scope}), "
            f"{report.decisions} decisions ({report.distinct_decisions} distinct), "
            f"{report.allowed} allowed, {report.time_steps} time steps, "
            f"{len(report.mismatches)} mismatches",
            flush=True,
        )
    target = project_root() / "results" / "conformance.json"
    target.parent.mkdir(exist_ok=True)
    data = {
        "seed": SEED,
        "max_states": MAX_STATES,
        "reports": [{**asdict(r), "agreement": r.agreement} for r in reports],
    }
    target.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0 if all(not r.mismatches for r in reports) else 1
