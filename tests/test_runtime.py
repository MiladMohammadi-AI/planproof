"""Transactions, concurrency, idempotency, stale reviews and time."""

from __future__ import annotations

import gc
import inspect
import multiprocessing
import sqlite3
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import pytest
import z3

from planproof.api.app import describe
from planproof.engine import schema
from planproof.engine.induction import Prover
from planproof.engine.monitor import Monitor, Outcome
from planproof.runtime.clock import remaining
from planproof.runtime.demo import clear, open_service, reset_demo
from planproof.runtime.service import Executor, Proposal, Service
from planproof.runtime.store import Store
from planproof.workflows import REFUND

AGENT = "refund-agent"


def execute(request="r1", **extra):
    return Proposal("refund", "begin_execute", AGENT, request, {}, **extra)


@pytest.fixture
def refund(drive):
    return drive("refund")


@pytest.mark.property("refund.AtMostOnce")
def test_concurrent_execution_pays_once(refund):
    refund.must("create", AGENT, amount=50, payee="carol")
    with ThreadPoolExecutor(8) as pool:
        receipts = list(pool.map(lambda _: refund.executor.execute(execute()), range(16)))
    assert sum(r.allowed for r in receipts) == 1
    with refund.service.store.reading() as tx:
        assert tx.db.execute("SELECT count(*) FROM effects").fetchone()[0] == 1


@pytest.mark.property("refund.SpendingLimit")
def test_concurrent_requests_cannot_overdraw_the_budget(refund):
    for n in range(24):
        refund.must("create", AGENT, f"r{n}", amount=100, payee="carol")
    with ThreadPoolExecutor(8) as pool:
        receipts = list(pool.map(lambda n: refund.service.propose(execute(f"r{n}")), range(24)))
    assert sum(r.allowed for r in receipts) == 20
    assert refund.state("r0")["spent"] == 2000


def _attempt(path: str) -> bool:
    return Service(Store(path)).propose(execute()).allowed


@pytest.mark.slow
@pytest.mark.property("refund.AtMostOnce")
def test_separate_processes_are_serialised(tmp_path):
    path = str(tmp_path / "shared.db")
    service = Service(Store(path))
    create = Proposal("refund", "create", AGENT, "r1", {"amount": 5, "payee": "x"})
    assert service.propose(create).allowed
    service.settle("refund", "r1")
    with ProcessPoolExecutor(3, multiprocessing.get_context("spawn")) as pool:
        assert sum(pool.map(_attempt, [path] * 6)) == 1


def test_idempotency_key_returns_the_first_result(refund):
    refund.must("create", AGENT, amount=50, payee="carol")
    first = refund.executor.execute(execute(idempotency_key="k1"))
    second = refund.executor.execute(execute(idempotency_key="k1"))
    assert (first.replayed, second.replayed) == (False, True)
    assert second.seq == first.seq
    assert second.after == first.after
    with refund.service.store.reading() as tx:
        assert tx.db.execute("SELECT count(*) FROM effects").fetchone()[0] == 1


def test_idempotency_key_cannot_change_meaning(refund):
    refund.must("create", AGENT, amount=50, payee="carol")
    refund.must("create", AGENT, "r2", amount=50, payee="carol")
    assert refund.service.propose(execute(idempotency_key="k1")).allowed
    receipt = refund.service.propose(execute("r2", idempotency_key="k1"))
    assert receipt.decision.outcome is Outcome.KEY_REUSED


def test_denied_proposal_may_be_repeated_with_the_same_key(refund):
    refund.must("create", AGENT, amount=300, payee="carol")
    assert not refund.service.propose(execute(idempotency_key="k")).allowed
    refund.must("approve", "alice")
    assert refund.service.propose(execute(idempotency_key="k")).allowed


@pytest.mark.property("refund.ApprovalBinding")
def test_reviewer_cannot_approve_what_they_did_not_see(refund):
    refund.must("create", AGENT, amount=300, payee="carol")
    seen = refund.state("r1")["version"]
    refund.must("amend", AGENT, amount=300, payee="mallory")

    def approve(version):
        return refund.service.propose(
            Proposal("refund", "approve", "alice", "r1", {}, expected_version=version)
        )

    assert approve(seen).decision.outcome is Outcome.STALE_VERSION
    assert approve(None).decision.outcome is Outcome.STALE_VERSION
    assert approve(refund.state("r1")["version"]).allowed


@pytest.mark.parametrize(
    ("proposal", "outcome"),
    [
        (Proposal("refund", "begin_execute", "stranger", "r1"), Outcome.UNKNOWN_PRINCIPAL),
        (Proposal("refund", "begin_execute", "engine", "r1"), Outcome.UNKNOWN_PRINCIPAL),
        (Proposal("refund", "begin_execute", AGENT, "r9"), Outcome.UNKNOWN_REQUEST),
        (Proposal("refund", "begin_execute", AGENT), Outcome.UNKNOWN_REQUEST),
        (Proposal("refund", "drop_tables", AGENT, "r1"), Outcome.UNKNOWN_ACTION),
        (
            Proposal("refund", "begin_execute", AGENT, "r1", {"role": "agent"}),
            Outcome.GUARD_VIOLATED,
        ),
    ],
)
def test_untrusted_proposals_are_denied_and_logged(refund, proposal, outcome):
    refund.must("create", AGENT, amount=300, payee="carol")
    before = refund.state("r1")
    receipt = refund.service.propose(proposal)
    assert receipt.decision.outcome is outcome
    assert refund.state("r1") == before
    with refund.service.store.reading() as tx:
        row = tx.db.execute("SELECT * FROM decisions WHERE seq = ?", (receipt.seq,)).fetchone()
    assert (row["allowed"], row["outcome"]) == (0, outcome.value)


def test_proposed_role_is_ignored(refund):
    """The role comes from the registry of principals, never from the proposal."""
    refund.must("create", AGENT, amount=300, payee="carol")
    receipt = refund.service.propose(
        Proposal("refund", "reject", "victor", "r1", {"role": "reviewer"})
    )
    assert "reviewer_role" in receipt.decision.violated


def test_crash_before_commit_changes_nothing(refund, monkeypatch):
    refund.must("create", AGENT, amount=50, payee="carol")
    before = refund.state("r1")

    def crash(*_):
        raise sqlite3.OperationalError("disk full")

    monkeypatch.setattr("planproof.runtime.store.Transaction.log", crash)
    with pytest.raises(sqlite3.OperationalError):
        refund.executor.execute(execute())
    assert refund.state("r1") == before


def test_crash_after_commit_never_repeats_the_effect(refund):
    """The request stays in "executing"; the budget stays reserved; nothing runs twice."""
    refund.must("create", AGENT, amount=50, payee="carol")
    assert refund.service.propose(execute()).allowed  # the process dies before the tool runs
    assert not refund.executor.execute(execute()).allowed
    assert refund.state("r1")["status"] == "executing"


@pytest.mark.property("refund.ExpiredApprovalNeverUsed")
def test_setting_the_clock_back_does_not_revive_an_approval(refund):
    refund.must("create", AGENT, amount=300, payee="carol")
    refund.must("approve", "alice")
    refund.clock.now += 2000
    assert not refund.service.propose(execute()).allowed
    refund.clock.now -= 2000
    assert not refund.service.propose(execute()).allowed


def test_time_only_moves_forward(service):
    with pytest.raises(ValueError, match="backwards"):
        service.advance_time(-1)


@pytest.mark.parametrize(("expires", "now", "left"), [(10, 9.5, 0), (10, 9, 1), (10, 12, 0)])
def test_remaining_time_is_rounded_down(expires, now, left):
    assert remaining(expires, now) == left


def test_preview_has_no_side_effects(refund):
    refund.must("create", AGENT, amount=50, payee="carol")
    before = refund.state("r1")
    assert refund.service.preview(execute()).allowed
    assert not refund.service.preview(Proposal("refund", "nope", AGENT, "r1")).allowed
    assert not refund.service.preview(Proposal("refund", "reject", "nobody", "r1")).allowed
    assert not refund.service.preview(execute("r9")).allowed
    assert refund.state("r1") == before


def test_outcomes_are_a_closed_set(service):
    with pytest.raises(ValueError, match="not an outcome"):
        service.report_outcome("refund", "r1", "approve")


def test_demo_data_can_be_recreated(tmp_path):
    path = tmp_path / "demo.db"

    def count(service):
        with service.store.reading() as tx:
            return tx.db.execute("SELECT count(*), sum(allowed) FROM decisions").fetchone()[:]

    first = count(open_service(path))
    assert count(open_service(path)) == first  # opening again does not seed again
    reset_demo(path)
    assert count(open_service(path)) == first
    clear(path)


def test_tools_run_only_for_allowed_actions(refund):
    calls = []
    executor = Executor(
        refund.service, {("refund", "begin_execute"): lambda s: calls.append(s) or {}}
    )
    refund.must("create", AGENT, amount=300, payee="carol")
    executor.execute(execute())
    assert calls == []


def test_every_z3_call_holds_the_lock(monkeypatch):
    """Also the calls that free expressions, when a monitor or prover is dropped.

    A missed lock shows up here every time, and in a stress test only once in a while.
    """
    unlocked = []

    def watched(name, function):
        def call(*args):
            if not schema._Z3_LOCK._is_owned():
                unlocked.append(name)
            return function(*args)

        return call

    for name, function in vars(z3.z3).copy().items():
        if name.startswith("Z3_") and inspect.isroutine(function):
            monkeypatch.setattr(z3.z3, name, watched(name, function))
    monitor = Monitor(REFUND)
    state = {**REFUND.full.defaults(), "id": "r", "status": "validated"}
    for amount in (5, 900):
        monitor.decide(
            {**state, "amount": amount},
            "begin_execute",
            {"actor": "refund-agent", "role": "agent"},
            REFUND.config_defaults,
        )
    assert unlocked == []
    del monitor
    Prover(REFUND)
    describe(REFUND)
    gc.collect()
    assert unlocked == []


def test_z3_survives_parallel_use():
    """Z3's shared context crashes the process if two threads touch it at once.

    The threads describe workflows, decide and build monitors at the same time.  They run
    in a process of their own, because a failure can be an access violation.
    """
    code = """
from concurrent.futures import ThreadPoolExecutor
from planproof.api.app import describe
from planproof.engine.monitor import Monitor
from planproof.workflows import REFUND, WORKFLOWS

monitor = Monitor(REFUND)
state = {**REFUND.full.defaults(), "id": "r", "status": "validated", "amount": 5}

def job(n):
    if n % 4 == 0:
        return len(describe(list(WORKFLOWS.values())[n % 3])["actions"]) > 0
    if n % 4 == 1:
        return bool(Monitor(REFUND).workflow)
    amount = 5 if n % 4 == 2 else 900
    decision = monitor.decide(
        {**state, "amount": amount}, "begin_execute",
        {"actor": "refund-agent", "role": "agent"}, REFUND.config_defaults,
    )
    return decision.outcome.value == ("allowed" if amount == 5 else "guard_violated")

with ThreadPoolExecutor(8) as pool:
    assert all(pool.map(job, range(80)))
"""
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=120
    )
    assert result.returncode == 0, result.stderr[-2000:]
