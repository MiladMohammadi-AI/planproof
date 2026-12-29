"""The dashboard API.  Every number it returns is read from the database or from
``results/``; nothing is made up when a result is missing, the field is null instead.

The API has no authentication: the caller names the actor.  It is a local demo
interface, and it binds to the loopback address by default.
"""

from __future__ import annotations

import json
import os
import statistics
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from functools import cache
from pathlib import Path
from typing import Annotated, Any, Literal

import z3
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StringConstraints

from planproof import __version__
from planproof.engine.definition import Scope, Workflow
from planproof.engine.schema import uses_z3
from planproof.paths import project_root
from planproof.registry import load_registry
from planproof.runtime.demo import TOOLS, open_service, reset_demo
from planproof.runtime.service import Executor, Proposal, Receipt, Service, encode
from planproof.tlc.runner import load_results, results_dir
from planproof.workflows import WORKFLOWS
from planproof.workflows.access import PERMISSIONS

Name = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9._-]{1,64}$")]
WorkflowKey = Literal["refund", "access", "operations"]


class ProposalBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Name
    actor: Name
    request: Name | None = None
    params: Annotated[dict[Name, StrictBool | StrictInt | Name], Field(max_length=8)] = {}
    expected_version: StrictInt | None = None
    idempotency_key: Name | None = None

    def proposal(self, workflow: str) -> Proposal:
        return Proposal(workflow=workflow, **self.model_dump())


class AdvanceBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seconds: Annotated[StrictInt, Field(ge=1, le=7 * 24 * 3600)]


@cache
@uses_z3
def action_edges(key: str) -> dict[str, list[tuple[str, str]]]:
    """Ask Z3 which lifecycle edges each action can realise."""
    workflow = WORKFLOWS[key]
    s, after = workflow.full.view("s"), workflow.full.view("after")
    c = workflow.config.view("c")
    found: dict[str, list[tuple[str, str]]] = {}
    for action in workflow.actions:
        if action.scope is Scope.SHARED:
            continue
        p = workflow.param_schema(action).view("p")
        solver = z3.Solver()
        solver.add(*(g.formula for g in workflow.all_guards(action, s, p, c)))
        solver.add(*workflow.transition(action, s, p, c, after))
        found[action.name] = [
            (a, b)
            for a, b in sorted(workflow.edges)
            if solver.check(s.status == workflow.status[a], after.status == workflow.status[b])
            == z3.sat
        ]
    return found


@uses_z3
def describe(workflow: Workflow) -> dict[str, Any]:
    s, p, c = workflow.full.view("s"), None, workflow.config.view("c")
    actions = []
    edges = action_edges(workflow.key)
    for action in workflow.actions:
        p = workflow.param_schema(action).view("p")
        actions.append(
            {
                "name": action.name,
                "tla": action.tla,
                "description": action.description,
                "scope": action.scope.value,
                "system": action.system,
                "protected": action.protected,
                "needs_version": action.needs_version,
                "params": [
                    {"name": f.name, "kind": f.kind.value}
                    for f in action.params
                    if f.name != "restricted"  # derived by the runtime
                ],
                "guards": [
                    {
                        "name": g.name,
                        "reason": g.reason,
                        "formula": " ".join(str(g.formula).split()),
                    }
                    for g in workflow.all_guards(action, s, p, c)
                ],
                "edges": edges.get(action.name, []),
            }
        )
    invariants = [
        {
            "name": i.name,
            "description": i.description,
            "tla": i.tla,
            "formula": " ".join(str(i.formula(s, c)).split()),
        }
        for i in workflow.invariants
    ]
    return {
        "key": workflow.key,
        "title": workflow.title,
        "module": workflow.module,
        "statuses": workflow.status.values,
        "terminal": sorted(workflow.terminal),
        "edges": sorted(workflow.edges),
        "create": workflow.create,
        "argument_fields": workflow.argument_fields,
        "principals": workflow.principals,
        "permissions": PERMISSIONS if workflow.key == "access" else None,
        "actions": actions,
        "invariants": invariants,
    }


@cache
def descriptions() -> list[dict[str, Any]]:
    return [describe(w) for w in WORKFLOWS.values()]


def saved(name: str) -> Any:
    """Read a versioned result, or None if it has not been produced yet."""
    path = project_root() / "results" / name
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def receipt_body(receipt: Receipt) -> dict[str, Any]:
    return {
        "seq": receipt.seq,
        "replayed": receipt.replayed,
        "version": receipt.version,
        "before": receipt.before,
        "after": receipt.after,
        "decision": encode(receipt.decision),
    }


def percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))]


def create_app(database: Path | None = None) -> FastAPI:
    service: Service = open_service(database)
    executor = Executor(service, TOOLS)
    app = FastAPI(
        title="PlanProof API",
        version=__version__,
        description="Local interface to the runtime monitor and to the saved evidence.",
    )
    hosts = os.environ.get("PLANPROOF_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts.split(","))

    @contextmanager
    def rows(query: str, *arguments: object) -> Iterator[list[dict[str, Any]]]:
        with service.store.reading() as tx:
            yield [dict(r) for r in tx.db.execute(query, arguments)]

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.get("/api/overview")
    def overview() -> dict[str, Any]:
        with rows("SELECT workflow, allowed, outcome, latency_ms FROM decisions") as decisions:
            latencies = [d["latency_ms"] for d in decisions]
            outcomes: dict[str, int] = {}
            for d in decisions:
                outcomes[d["outcome"]] = outcomes.get(d["outcome"], 0) + 1
        proofs, conformance = saved("proofs.json"), saved("conformance.json")
        checks = load_results()
        properties = [
            {"workflow": key, **asdict(p)}
            for key, s in load_registry().specifications.items()
            for p in s.properties
        ]
        passed = {
            (r.workflow, name)
            for r in checks
            if not r.lab and r.status == "passed"
            for name in r.checked
        }
        return {
            "properties": [
                {**p, "verified": (p["workflow"], p["name"]) in passed} for p in properties
            ],
            "models": [{**asdict(r), "trace": None} for r in checks if not r.lab],
            "lab": {
                "total": sum(r.lab for r in checks),
                "refuted": sum(r.lab and r.status == "violated" for r in checks),
                "as_expected": sum(r.lab and r.as_expected for r in checks),
            },
            "proofs": proofs
            and {
                "total": len(proofs["obligations"]),
                "proved": sum(o["result"] == "proved" for o in proofs["obligations"]),
            },
            "conformance": conformance
            and {
                "decisions": sum(r["decisions"] for r in conformance["reports"]),
                "mismatches": sum(len(r["mismatches"]) for r in conformance["reports"]),
            },
            "runtime": {
                "decisions": len(latencies),
                "allowed": outcomes.get("allowed", 0),
                "blocked": len(latencies) - outcomes.get("allowed", 0),
                "outcomes": outcomes,
                "latency_median_ms": statistics.median(latencies) if latencies else None,
                "latency_p95_ms": percentile(latencies, 0.95) if latencies else None,
            },
        }

    @app.get("/api/workflows")
    def workflows() -> list[dict[str, Any]]:
        return descriptions()

    @app.get("/api/workflows/{key}/requests")
    def requests(key: WorkflowKey) -> dict[str, Any]:
        with service.store.reading() as tx:
            return {
                "now": tx.now,
                "config": tx.config(key),
                "shared": tx.shared(key),
                "requests": [{"version": s.version, "state": s.state} for s in tx.requests(key)],
            }

    @app.get("/api/workflows/{key}/requests/{request}/options")
    def options(key: WorkflowKey, request: Name) -> list[dict[str, Any]]:
        """For every action without parameters: who could do it now, and why not."""
        workflow = WORKFLOWS[key]
        result = []
        for action in workflow.actions:
            if action.params or action.scope is Scope.SHARED:
                continue
            actors = ["engine"] if action.system else list(workflow.principals)
            for actor in actors:
                decision = service.preview(Proposal(key, action.name, actor, request))
                result.append(
                    {
                        "action": action.name,
                        "actor": actor,
                        "allowed": decision.allowed,
                        "violated": decision.violated,
                        "explanation": decision.explanation,
                    }
                )
        return result

    @app.post("/api/workflows/{key}/proposals")
    def propose(key: WorkflowKey, body: ProposalBody) -> dict[str, Any]:
        """Verify a proposal and carry it out if it is allowed.

        A denial is a normal answer, not an HTTP error.
        """
        receipt = executor.execute(body.proposal(key))
        settled = service.settle(key, body.request) if body.request else []
        return {**receipt_body(receipt), "settled": [receipt_body(r) for r in settled]}

    @app.post("/api/workflows/{key}/preview")
    def preview(key: WorkflowKey, body: ProposalBody) -> dict[str, Any]:
        decision = service.preview(body.proposal(key))
        return {**encode(decision), "next_state": decision.next_state}

    @app.get("/api/decisions")
    def decisions(
        workflow: WorkflowKey | None = None,
        request: Name | None = None,
        allowed: bool | None = None,
        limit: Annotated[int, Query(ge=1, le=500)] = 100,
    ) -> list[dict[str, Any]]:
        query = (
            "SELECT seq, at, body FROM decisions WHERE (?1 IS NULL OR workflow = ?1) "
            "AND (?2 IS NULL OR request = ?2) AND (?3 IS NULL OR allowed = ?3) "
            "ORDER BY seq DESC LIMIT ?4"
        )
        with rows(query, workflow, request, allowed, limit) as found:
            return [{"seq": r["seq"], "at": r["at"], **json.loads(r["body"])} for r in found]

    @app.post("/api/time/advance")
    def advance(body: AdvanceBody) -> dict[str, Any]:
        settled = service.advance_time(body.seconds)
        return {"settled": [receipt_body(r) for r in settled]}

    @app.post("/api/demo/reset")
    def reset() -> dict[str, str]:
        return {"message": reset_demo(Path(service.store.path))}

    @app.get("/api/specs")
    def specs() -> list[dict[str, Any]]:
        return [
            {
                "workflow": s.workflow,
                "module": s.module.name,
                "source": s.module.read_text(encoding="utf-8"),
                "model": s.model.read_text(encoding="utf-8"),
                "configs": [
                    {"name": c.name, "source": c.file.read_text(encoding="utf-8")}
                    for c in s.configs
                ],
                "properties": [asdict(p) for p in s.properties],
            }
            for s in load_registry().specifications.values()
        ]

    @app.get("/api/model-checks")
    def model_checks() -> list[dict[str, Any]]:
        folder = results_dir() / "models"
        return [
            {**asdict(r), "has_log": (folder / f"{r.config}.log").is_file()}
            for r in load_results()
            if not r.lab
        ]

    @app.get("/api/model-checks/{name}/log", response_class=PlainTextResponse)
    def model_check_log(name: Name) -> str:
        try:
            config = load_registry().find(name)  # only names from the registry reach the disk
        except KeyError:
            raise HTTPException(404, "unknown configuration") from None
        file = results_dir() / ("lab" if config.is_lab else "models") / f"{config.name}.log"
        if not file.is_file():
            raise HTTPException(404, "no log here; planproof check writes it")
        return file.read_text(encoding="utf-8")

    @app.get("/api/lab")
    def lab() -> list[dict[str, Any]]:
        results = {r.config: r for r in load_results() if r.lab}
        return [
            {
                "name": case.config.name,
                "workflow": case.config.workflow,
                "defect": case.defect,
                "explanation": case.trace,
                "assumption": case.assumption,
                "source": case.config.module.read_text(encoding="utf-8"),
                "result": asdict(results[case.config.name])
                if case.config.name in results
                else None,
            }
            for case in load_registry().lab
        ]

    @app.get("/api/evidence/{name}")
    def evidence(name: Literal["proofs", "conformance", "traceability", "benchmark"]) -> Any:
        found = saved("benchmark/summary.json" if name == "benchmark" else f"{name}.json")
        if found is None:
            raise HTTPException(404, "this result has not been produced yet")
        return found

    dist = project_root() / "frontend" / "dist"
    if (dist / "index.html").is_file():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")
        public = {f.name for f in dist.iterdir() if f.is_file()}

        @app.get("/{path:path}", include_in_schema=False)
        def page(path: str) -> FileResponse:
            if path.startswith("api/"):
                raise HTTPException(404)
            return FileResponse(dist / (path if path in public else "index.html"))

    return app
