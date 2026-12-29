"""The refund rules, exercised through the service."""

from __future__ import annotations

import pytest

from planproof.runtime.demo import UNREACHABLE_PAYEE

AGENT = "refund-agent"


@pytest.fixture
def refund(drive):
    return drive("refund")


def create(refund, amount=300, payee="carol", request="r1", actor=AGENT):
    refund.must("create", actor, request, amount=amount, payee=payee)


def effects(refund):
    with refund.service.store.reading() as tx:
        return [tuple(r) for r in tx.db.execute("SELECT request, action FROM effects")]


def test_small_refund_completes_without_approval(refund):
    create(refund, amount=100)
    refund.must("begin_execute", AGENT)
    state = refund.state("r1")
    assert (state["status"], state["spent"], state["exec_count"]) == ("completed", 100, 1)
    assert effects(refund) == [("r1", "begin_execute")]


def test_sensitive_refund_completes_with_approval(refund):
    create(refund)
    assert refund.state("r1")["status"] == "pending"
    refund.must("approve", "alice")
    refund.must("begin_execute", AGENT)
    state = refund.state("r1")
    assert state["status"] == "completed"
    assert (state["exec_approver"], state["exec_approved_amount"]) == ("alice", 300)


@pytest.mark.property("refund.ApprovalRequired")
def test_sensitive_refund_needs_approval(refund):
    create(refund)
    refund.denied("status", "begin_execute", AGENT)
    assert effects(refund) == []


@pytest.mark.property("refund.ApprovalRequired")
def test_threshold_is_exact(refund):
    create(refund, amount=100, request="at")
    create(refund, amount=101, request="above")
    assert refund.state("at")["status"] == "validated"
    assert refund.state("above")["status"] == "pending"


@pytest.mark.property("refund.SpendingLimit")
@pytest.mark.parametrize(
    ("amount", "status"), [(500, "pending"), (501, "rejected"), (0, "rejected")]
)
def test_request_limit(refund, amount, status):
    create(refund, amount=amount)
    assert refund.state("r1")["status"] == status


@pytest.mark.property("refund.SpendingLimit")
def test_budget_is_shared_between_requests(refund):
    for n in range(5):
        create(refund, amount=500, request=f"r{n}")
        refund.must("approve", "alice", f"r{n}")
    for n in range(4):
        refund.must("begin_execute", AGENT, f"r{n}")
    refund.denied("within_budget", "begin_execute", AGENT, "r4")
    assert refund.state("r4")["spent"] == 2000


@pytest.mark.property("refund.RejectedNeverExecutes")
def test_rejected_refund_cannot_execute(refund):
    create(refund)
    refund.must("reject", "alice")
    refund.denied("status", "begin_execute", AGENT)
    refund.denied("status", "approve", "bob")
    assert effects(refund) == []


@pytest.mark.property("refund.RejectedNeverExecutes")
def test_withdrawn_approval_cannot_execute(refund):
    create(refund)
    refund.must("approve", "alice")
    refund.must("reject", "bob")
    refund.denied("status", "begin_execute", AGENT)


@pytest.mark.property("refund.ExpiredApprovalNeverUsed")
def test_expired_approval_cannot_execute(refund):
    create(refund)
    refund.must("approve", "alice")
    refund.clock.now += 899.5  # less than one whole second is left
    refund.denied("approval_fresh", "begin_execute", AGENT)
    assert refund.state("r1")["status"] == "expired"


@pytest.mark.property("refund.ExpiredApprovalNeverUsed")
def test_approval_works_until_shortly_before_it_expires(refund):
    create(refund)
    refund.must("approve", "alice")
    refund.clock.now += 898
    refund.must("begin_execute", AGENT)


@pytest.mark.property("refund.AtMostOnce")
def test_completed_refund_cannot_run_again(refund):
    create(refund, amount=50)
    refund.must("begin_execute", AGENT)
    refund.denied("not_yet_executed", "begin_execute", AGENT)
    assert len(effects(refund)) == 1


@pytest.mark.property("refund.AtMostOnce")
def test_failed_refund_cannot_be_retried_and_keeps_its_budget(refund):
    create(refund, amount=50, payee=UNREACHABLE_PAYEE)
    refund.must("begin_execute", AGENT)
    assert refund.state("r1")["status"] == "failed"
    assert refund.state("r1")["spent"] == 50
    refund.denied("not_yet_executed", "begin_execute", AGENT)


@pytest.mark.property("refund.RolesRespected")
def test_only_an_independent_reviewer_approves(refund):
    create(refund)
    refund.denied("reviewer_role", "approve", AGENT)
    refund.denied("reviewer_role", "approve", "victor")
    create(refund, request="r2", actor="alice")
    refund.denied("independent_reviewer", "approve", "alice", "r2")
    refund.must("approve", "bob", "r2")


@pytest.mark.property("refund.RolesRespected")
def test_only_the_agent_executes(refund):
    create(refund, amount=50)
    refund.denied("agent_role", "begin_execute", "alice")
    refund.denied("agent_role", "begin_execute", "victor")


@pytest.mark.property("refund.ApprovalBinding")
@pytest.mark.parametrize("change", [{"payee": "mallory"}, {"amount": 301}, {"amount": 299}])
def test_approval_does_not_cover_other_arguments(refund, change):
    create(refund)
    refund.must("approve", "alice")
    refund.must("amend", AGENT, **{"amount": 300, "payee": "carol", **change})
    refund.denied("approval_matches", "begin_execute", AGENT)


@pytest.mark.property("refund.ApprovalBinding")
def test_amending_back_restores_the_approval(refund):
    create(refund)
    refund.must("approve", "alice")
    refund.must("amend", AGENT, amount=300, payee="mallory")
    refund.must("amend", AGENT, amount=300, payee="carol")
    refund.must("begin_execute", AGENT)


@pytest.mark.property("refund.ValidTransitions")
def test_lifecycle_cannot_be_skipped(refund):
    create(refund)
    refund.denied("status", "create", AGENT, amount=1, payee="carol")
    refund.must("approve", "alice")
    refund.denied("status", "approve", "bob")


@pytest.mark.property("refund.ValidTransitions")
@pytest.mark.parametrize("action", ["validate", "expire", "complete", "fail", "decline"])
def test_principals_cannot_take_system_steps(refund, action):
    create(refund)
    refund.denied("system_only", action, AGENT)


def test_amendments_are_limited(refund):
    create(refund, amount=1)
    for amount in (2, 3, 4):
        refund.must("amend", AGENT, amount=amount, payee="carol")
    refund.denied("amendments_left", "amend", AGENT, amount=5, payee="carol")


def test_unanswered_request_expires(refund):
    create(refund)
    refund.service.advance_time(900)
    assert refund.state("r1")["status"] == "expired"
