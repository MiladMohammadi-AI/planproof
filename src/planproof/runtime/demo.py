"""Simulated tools and the synthetic data that the dashboard starts with."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Any

from planproof.engine.schema import State
from planproof.paths import project_root
from planproof.runtime.service import Executor, Proposal, Service, Tool
from planproof.runtime.store import Store

#: Paying this synthetic customer always fails, to show the failure path.
UNREACHABLE_PAYEE = "customer-unreachable"


def pay(state: State) -> dict[str, Any]:
    if state["payee"] == UNREACHABLE_PAYEE:
        raise ConnectionError("simulated payment provider is down")
    return {"simulated": "payment", "amount": state["amount"], "payee": state["payee"]}


def grant(state: State) -> dict[str, Any]:
    return {
        "simulated": "access grant",
        "permission": state["permission"],
        "to": state["requester"],
    }


def rig(state: State) -> dict[str, Any]:
    return {"simulated": "rig command", "energized": state["energized"], "lock": state["lock"]}


TOOLS: dict[tuple[str, str], Tool] = {
    ("refund", "begin_execute"): pay,
    ("access", "provision"): grant,
    ("operations", "isolate"): rig,
    ("operations", "return_to_service"): rig,
    ("operations", "start_operation"): rig,
}


def database_path() -> Path:
    return Path(os.environ.get("PLANPROOF_DB", project_root() / "planproof.db"))


def seed(service: Service) -> None:
    """Replay a small synthetic history through the monitor; nothing is written directly."""
    executor = Executor(service, TOOLS)

    def act(workflow: str, request: str | None, action: str, actor: str, **params: Any) -> None:
        version = None
        if action in {"approve", "authorize"} and request is not None:
            with service.store.reading() as tx:
                snapshot = tx.request(workflow, request)
                version = snapshot.version if snapshot else None
        executor.execute(Proposal(workflow, action, actor, request, params, version))
        if request is not None:
            service.settle(workflow, request)

    refund, agent = "refund", "refund-agent"
    act(refund, "R-1001", "create", agent, amount=45, payee="customer-17")
    act(refund, "R-1001", "begin_execute", agent)
    act(refund, "R-1001", "begin_execute", agent)  # replay: denied
    act(refund, "R-1002", "create", agent, amount=320, payee="customer-08")
    act(refund, "R-1002", "begin_execute", agent)  # no approval: denied
    act(refund, "R-1002", "approve", agent)  # wrong role: denied
    act(refund, "R-1002", "approve", "alice")
    act(refund, "R-1002", "begin_execute", agent)
    act(refund, "R-1003", "create", agent, amount=280, payee="customer-31")
    act(refund, "R-1003", "approve", "bob")
    act(refund, "R-1003", "amend", agent, amount=280, payee="customer-99")
    act(refund, "R-1003", "begin_execute", agent)  # approval for another payee: denied
    act(refund, "R-1004", "create", agent, amount=9000, payee="customer-40")  # declined
    act(refund, "R-1005", "create", agent, amount=150, payee="customer-22")
    act(refund, "R-1006", "create", agent, amount=60, payee=UNREACHABLE_PAYEE)
    act(refund, "R-1006", "begin_execute", agent)  # the simulated payment fails

    access = "access"
    act(access, "A-201", "submit", "emma", permission="wiki.read")
    act(access, "A-201", "approve", "max")
    act(access, "A-201", "provision", "it-assistant")
    act(access, "A-202", "submit", "emma", permission="prod.admin")
    act(access, "A-202", "approve", "max")  # a manager is not enough: denied
    act(access, "A-203", "submit", "sara", permission="payroll.write")
    act(access, "A-203", "approve", "sara")  # own request: denied
    act(access, "A-203", "approve", "omar")

    rig_flow = "operations"
    act(rig_flow, None, "start_operation", "ops-agent")
    act(rig_flow, "W-31", "request_work", "ines")
    act(rig_flow, "W-31", "authorize", "sue")
    act(rig_flow, "W-31", "isolate", "ines")  # the rig is running: denied
    act(rig_flow, None, "stop_operation", "ops-agent")
    act(rig_flow, "W-31", "isolate", "ines")
    act(rig_flow, "W-31", "start_work", "ines")
    act(rig_flow, None, "start_operation", "ops-agent")  # work in progress: denied
    act(rig_flow, "W-31", "finish_work", "ines")
    act(rig_flow, "W-31", "inspect", "ines")  # own work: denied
    act(rig_flow, "W-32", "request_work", "tom")


def open_service(path: Path | None = None) -> Service:
    """Open the demo database and seed it when it is new."""
    service = Service(Store(path or database_path()))
    with service.store.reading() as tx:
        empty = tx.db.execute("SELECT 1 FROM decisions LIMIT 1").fetchone() is None
    if empty:
        seed(service)
    return service


TABLES = (
    "effects",
    "idempotency",
    "decisions",
    "requests",
    "shared",
    "principals",
    "config",
    "meta",
)


def clear(path: Path) -> None:
    """Empty PlanProof's own tables; other tables in the file are left alone."""
    with sqlite3.connect(path) as db:
        for table in TABLES:
            db.execute(f"DELETE FROM {table}")  # noqa: S608 - fixed names
    db.close()


def reset_demo(path: Path | None = None) -> str:
    target = path or database_path()
    Store(target)
    clear(target)
    open_service(target)
    return "Synthetic demo data was recreated."
