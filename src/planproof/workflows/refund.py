"""Simulated customer refunds.  Mirrors ``specs/refund/Refund.tla``."""

from __future__ import annotations

from typing import Any

import z3

from planproof.engine.definition import Action, Guard, Invariant, Workflow, implies, when
from planproof.engine.schema import Domain, Schema, View, choice, ident, integer

STATUS = Domain(
    "refund.status",
    (
        "none",
        "created",
        "validated",
        "pending",
        "approved",
        "executing",
        "completed",
        "failed",
        "rejected",
        "expired",
    ),
)
ROLE = Domain("refund.role", ("system", "agent", "reviewer", "viewer"))

INSTANCE = Schema(
    (
        ident("id"),
        choice("status", STATUS, "none"),
        integer("amount"),
        ident("payee"),
        ident("requester"),
        ident("approver"),
        choice("approver_role", ROLE, "viewer"),
        integer("approved_amount"),
        ident("approved_payee"),
        integer("ttl"),
        integer("amendments"),
        # Evidence captured at the moment of execution: exec[r] in the TLA+ model.
        integer("exec_count"),
        choice("exec_role", ROLE, "viewer"),
        integer("exec_amount"),
        ident("exec_payee"),
        ident("exec_approver"),
        choice("exec_approver_role", ROLE, "viewer"),
        integer("exec_approved_amount"),
        ident("exec_approved_payee"),
        integer("exec_ttl"),
    )
)
SHARED = Schema((integer("spent"),))
CONFIG = Schema(
    (
        integer("request_limit", minimum=1),
        integer("approval_threshold"),
        integer("budget"),
        integer("approval_ttl", minimum=1),
        integer("max_amendments"),
    )
)


def _status(s: View, *values: str) -> Guard:
    return Guard(
        "status", STATUS.among(s.status, *values), f"The status must be {' or '.join(values)}."
    )


def _limit(s: View, c: View) -> Guard:
    return Guard(
        "within_request_limit",
        z3.And(s.amount > 0, s.amount <= c.request_limit),
        "The amount must be positive and within the limit for one refund.",
    )


def _budget(s: View, c: View) -> Guard:
    return Guard(
        "within_budget",
        s.spent + s.amount <= c.budget,
        "The remaining budget does not cover this amount.",
    )


def _sensitive(s: View, c: View) -> Any:
    return s.amount > c.approval_threshold


def _reviewer(p: View) -> Guard:
    return Guard("reviewer_role", p.role == ROLE.reviewer, "Only a reviewer may do this.")


def _set_status(value: str, **more: Any) -> dict[str, Any]:
    return {"status": STATUS[value], **more}


ACTIONS = (
    Action(
        "create",
        "Create",
        "Propose a refund.",
        params=(integer("amount", minimum=None), ident("payee")),
        guards=lambda s, p, c: [
            _status(s, "none"),
            Guard(
                "may_create",
                ROLE.among(p.role, "agent", "reviewer"),
                "Only an agent or a reviewer may create a refund.",
            ),
            Guard("amount_not_negative", p.amount >= 0, "An amount cannot be negative."),
        ],
        effects=lambda s, p, c: _set_status(
            "created", amount=p.amount, payee=p.payee, requester=p.actor
        ),
    ),
    Action(
        "validate",
        "Validate",
        "Check the limits before anything else happens.",
        system=True,
        guards=lambda s, p, c: [_status(s, "created"), _limit(s, c), _budget(s, c)],
        effects=lambda s, p, c: _set_status("validated"),
    ),
    Action(
        "decline",
        "Decline",
        "Turn down a refund that can no longer be paid.",
        system=True,
        guards=lambda s, p, c: [
            _status(s, "created", "validated"),
            Guard(
                "cannot_be_paid",
                z3.Not(z3.And(_limit(s, c).formula, _budget(s, c).formula)),
                "The refund is within all limits.",
            ),
        ],
        effects=lambda s, p, c: _set_status("rejected"),
    ),
    Action(
        "request_approval",
        "RequestApproval",
        "Open the review window for a sensitive refund.",
        system=True,
        guards=lambda s, p, c: [
            _status(s, "validated"),
            Guard("is_sensitive", _sensitive(s, c), "This amount needs no approval."),
        ],
        effects=lambda s, p, c: _set_status("pending", ttl=c.approval_ttl),
    ),
    Action(
        "approve",
        "Approve",
        "Approve exactly the arguments under review.",
        needs_version=True,
        guards=lambda s, p, c: [
            _status(s, "pending"),
            Guard("window_open", s.ttl > 0, "The review window has closed."),
            _reviewer(p),
            Guard(
                "independent_reviewer",
                p.actor != s.requester,
                "Nobody may approve their own request.",
            ),
        ],
        effects=lambda s, p, c: _set_status(
            "approved",
            approver=p.actor,
            approver_role=p.role,
            approved_amount=s.amount,
            approved_payee=s.payee,
            ttl=c.approval_ttl,
        ),
    ),
    Action(
        "reject",
        "Reject",
        "Refuse a pending refund or withdraw an approval.",
        guards=lambda s, p, c: [_status(s, "pending", "approved"), _reviewer(p)],
        effects=lambda s, p, c: _set_status("rejected", ttl=0),
    ),
    Action(
        "expire",
        "Expire",
        "Close a review window or approval that has run out.",
        system=True,
        guards=lambda s, p, c: [
            _status(s, "pending", "approved"),
            Guard("lapsed", s.ttl == 0, "There is still time left."),
        ],
        effects=lambda s, p, c: _set_status("expired"),
    ),
    Action(
        "amend",
        "Amend",
        "Change the arguments; an existing approval no longer matches.",
        params=(integer("amount", minimum=None), ident("payee")),
        guards=lambda s, p, c: [
            _status(s, "created", "validated", "pending", "approved"),
            Guard("own_request", p.actor == s.requester, "Only the requester may amend."),
            Guard(
                "amendments_left",
                s.amendments < c.max_amendments,
                "No further amendments are allowed.",
            ),
            Guard(
                "arguments_change",
                z3.Or(p.amount != s.amount, p.payee != s.payee),
                "The amendment changes nothing.",
            ),
            Guard("amount_not_negative", p.amount >= 0, "An amount cannot be negative."),
        ],
        effects=lambda s, p, c: {
            "amount": p.amount,
            "payee": p.payee,
            "amendments": s.amendments + 1,
            "status": when(s.status == STATUS.validated, STATUS.created, s.status),
        },
    ),
    Action(
        "begin_execute",
        "BeginExecute",
        "Reserve the budget and release the simulated payment.",
        protected=True,
        guards=lambda s, p, c: [
            _status(s, "validated", "approved"),
            Guard("agent_role", p.role == ROLE.agent, "Only the agent may execute."),
            Guard(
                "approval_present",
                implies(_sensitive(s, c), s.status == STATUS.approved),
                "This amount needs an approval first.",
            ),
            Guard(
                "approval_fresh",
                implies(s.status == STATUS.approved, s.ttl > 0),
                "The approval has expired.",
            ),
            Guard(
                "approval_matches",
                implies(
                    s.status == STATUS.approved,
                    z3.And(s.approved_amount == s.amount, s.approved_payee == s.payee),
                ),
                "The approval was given for different arguments.",
            ),
            Guard("not_yet_executed", s.exec_count == 0, "This refund was already executed."),
            _limit(s, c),
            _budget(s, c),
        ],
        effects=lambda s, p, c: _set_status(
            "executing",
            exec_count=s.exec_count + 1,
            exec_role=p.role,
            exec_amount=s.amount,
            exec_payee=s.payee,
            exec_approver=s.approver,
            exec_approver_role=s.approver_role,
            exec_approved_amount=s.approved_amount,
            exec_approved_payee=s.approved_payee,
            exec_ttl=s.ttl,
            spent=s.spent + s.amount,
            ttl=0,
        ),
    ),
    Action(
        "complete",
        "Complete",
        "Record that the simulated payment succeeded.",
        system=True,
        guards=lambda s, p, c: [_status(s, "executing")],
        effects=lambda s, p, c: _set_status("completed"),
    ),
    Action(
        "fail",
        "Fail",
        "Record that the simulated payment failed; the budget stays reserved.",
        system=True,
        guards=lambda s, p, c: [_status(s, "executing")],
        effects=lambda s, p, c: _set_status("failed"),
    ),
)


def _needed_approval(s: View, c: View) -> Any:
    return z3.And(s.exec_count > 0, s.exec_amount > c.approval_threshold)


INVARIANTS = (
    Invariant(
        "approval_required",
        lambda s, c: implies(_needed_approval(s, c), s.exec_approver != 0),
        "A sensitive refund never executes without an approval.",
        "ApprovalRequired",
    ),
    Invariant(
        "budget_respected",
        lambda s, c: s.spent <= c.budget,
        "The total committed amount never exceeds the budget.",
        "SpendingLimit",
        shared=True,
    ),
    Invariant(
        "request_limit_respected",
        lambda s, c: s.exec_amount <= c.request_limit,
        "No executed refund exceeds the limit for one refund.",
        "SpendingLimit",
    ),
    Invariant(
        "rejected_never_executes",
        lambda s, c: implies(STATUS.among(s.status, "rejected", "expired"), s.exec_count == 0),
        "A rejected or expired refund was never executed.",
        "RejectedNeverExecutes",
    ),
    Invariant(
        "expired_approval_never_used",
        lambda s, c: implies(_needed_approval(s, c), s.exec_ttl > 0),
        "The approval was still valid at the moment of execution.",
        "ExpiredApprovalNeverUsed",
    ),
    Invariant(
        "at_most_once",
        lambda s, c: s.exec_count <= 1,
        "A refund executes at most once.",
        "AtMostOnce",
    ),
    Invariant(
        "roles_respected",
        lambda s, c: z3.And(
            implies(s.exec_count > 0, s.exec_role == ROLE.agent),
            implies(
                s.approver != 0,
                z3.And(s.approver_role == ROLE.reviewer, s.approver != s.requester),
            ),
        ),
        "Only agents execute; only independent reviewers approve.",
        "RolesRespected",
    ),
    Invariant(
        "approval_binding",
        lambda s, c: implies(
            _needed_approval(s, c),
            z3.And(s.exec_approved_amount == s.exec_amount, s.exec_approved_payee == s.exec_payee),
        ),
        "The executed arguments are exactly the approved ones.",
        "ApprovalBinding",
    ),
    # Lemmas: not interesting on their own, needed to make the others inductive.
    Invariant(
        "lemma_executed_iff_past_execution",
        lambda s, c: (
            (s.exec_count > 0) == STATUS.among(s.status, "executing", "completed", "failed")
        ),
        "The execution counter agrees with the status.",
    ),
    Invariant(
        "lemma_approved_has_approver",
        lambda s, c: implies(s.status == STATUS.approved, s.approver != 0),
        "An approved refund names its approver.",
    ),
    Invariant(
        "lemma_no_evidence_before_execution",
        lambda s, c: implies(s.exec_count == 0, s.exec_amount == 0),
        "Without an execution there is no executed amount.",
    ),
    Invariant(
        "lemma_blank_before_creation",
        lambda s, c: implies(s.status == STATUS.none, s.approver == 0),
        "A request that does not exist has no approver.",
    ),
)

REFUND = Workflow(
    key="refund",
    title="Financial operations: customer refunds (simulated)",
    module="Refund",
    roles=ROLE,
    status=STATUS,
    instance=INSTANCE,
    shared=SHARED,
    config=CONFIG,
    config_defaults={
        "request_limit": 500,
        "approval_threshold": 100,
        "budget": 2000,
        "approval_ttl": 900,
        "max_amendments": 3,
    },
    config_assumptions=lambda c: [],
    actions=ACTIONS,
    invariants=INVARIANTS,
    terminal=frozenset({"completed", "failed", "rejected", "expired"}),
    edges=frozenset(
        {
            ("none", "created"),
            ("created", "validated"),
            ("created", "rejected"),
            ("validated", "created"),
            ("validated", "pending"),
            ("validated", "rejected"),
            ("validated", "executing"),
            ("pending", "approved"),
            ("pending", "rejected"),
            ("pending", "expired"),
            ("approved", "rejected"),
            ("approved", "expired"),
            ("approved", "executing"),
            ("executing", "completed"),
            ("executing", "failed"),
        }
    ),
    create="create",
    argument_fields=("amount", "payee"),
    principals={
        "refund-agent": "agent",
        "alice": "reviewer",
        "bob": "reviewer",
        "victor": "viewer",
    },
)
