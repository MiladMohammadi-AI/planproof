"""Just-in-time access requests.  Mirrors ``specs/access/Access.tla``."""

from __future__ import annotations

from typing import Any

import z3

from planproof.engine.definition import Action, Guard, Invariant, Workflow, implies
from planproof.engine.schema import Domain, Schema, View, boolean, choice, ident, integer

STATUS = Domain(
    "access.status",
    ("none", "submitted", "pending", "approved", "active", "revoked", "rejected", "expired"),
)
ROLE = Domain("access.role", ("system", "assistant", "employee", "manager", "security"))

INSTANCE = Schema(
    (
        ident("id"),
        choice("status", STATUS, "none"),
        ident("permission"),
        boolean("restricted"),
        ident("requester"),
        ident("approver"),
        choice("approver_role", ROLE, "employee"),
        ident("approved_permission"),
        integer("ttl"),
        integer("amendments"),
        # Evidence captured at the moment of provisioning: grant[r] in the TLA+ model.
        integer("grant_count"),
        choice("grant_role", ROLE, "employee"),
        ident("grant_permission"),
        boolean("grant_restricted"),
        ident("grant_approver"),
        choice("grant_approver_role", ROLE, "employee"),
        ident("grant_approved_permission"),
        integer("grant_ttl"),
    )
)
CONFIG = Schema(
    (
        integer("approval_ttl", minimum=1),
        integer("grant_ttl", minimum=1),
        integer("max_amendments"),
    )
)

#: Synthetic catalogue.  The runtime derives ``restricted`` from it; callers cannot set it.
PERMISSIONS = {
    "wiki.read": False,
    "crm.read": False,
    "prod.admin": True,
    "payroll.write": True,
}


def _status(s: View, *values: str) -> Guard:
    return Guard(
        "status", STATUS.among(s.status, *values), f"The status must be {' or '.join(values)}."
    )


def _set_status(value: str, **more: Any) -> dict[str, Any]:
    return {"status": STATUS[value], **more}


ACTIONS = (
    Action(
        "submit",
        "Submit",
        "Ask for a permission.",
        params=(ident("permission"), boolean("restricted")),
        guards=lambda s, p, c: [
            _status(s, "none"),
            Guard(
                "may_submit",
                ROLE.among(p.role, "employee", "manager", "security"),
                "Only people may ask for access.",
            ),
        ],
        effects=lambda s, p, c: _set_status(
            "submitted", permission=p.permission, restricted=p.restricted, requester=p.actor
        ),
    ),
    Action(
        "route",
        "Route",
        "Open the review window.",
        system=True,
        guards=lambda s, p, c: [_status(s, "submitted")],
        effects=lambda s, p, c: _set_status("pending", ttl=c.approval_ttl),
    ),
    Action(
        "approve",
        "Approve",
        "Approve exactly the permission under review.",
        needs_version=True,
        guards=lambda s, p, c: [
            _status(s, "pending"),
            Guard("window_open", s.ttl > 0, "The review window has closed."),
            Guard(
                "approver_role",
                z3.If(
                    s.restricted,
                    p.role == ROLE.security,
                    ROLE.among(p.role, "manager", "security"),
                ),
                "This role may not approve this permission.",
            ),
            Guard(
                "independent_approver",
                p.actor != s.requester,
                "Nobody may approve their own request.",
            ),
        ],
        effects=lambda s, p, c: _set_status(
            "approved",
            approver=p.actor,
            approver_role=p.role,
            approved_permission=s.permission,
            ttl=c.approval_ttl,
        ),
    ),
    Action(
        "reject",
        "Reject",
        "Refuse a pending request or withdraw an approval.",
        guards=lambda s, p, c: [
            _status(s, "pending", "approved"),
            Guard(
                "may_reject",
                ROLE.among(p.role, "manager", "security"),
                "Only a manager or security may reject.",
            ),
        ],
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
        "Ask for something else; an existing approval no longer matches.",
        params=(ident("permission"), boolean("restricted")),
        guards=lambda s, p, c: [
            _status(s, "submitted", "pending", "approved"),
            Guard("own_request", p.actor == s.requester, "Only the requester may amend."),
            Guard(
                "amendments_left",
                s.amendments < c.max_amendments,
                "No further amendments are allowed.",
            ),
            Guard(
                "permission_changes",
                p.permission != s.permission,
                "The amendment changes nothing.",
            ),
        ],
        effects=lambda s, p, c: {
            "permission": p.permission,
            "restricted": p.restricted,
            "amendments": s.amendments + 1,
        },
    ),
    Action(
        "provision",
        "Provision",
        "Turn an approval into simulated access.",
        protected=True,
        guards=lambda s, p, c: [
            _status(s, "approved"),
            Guard("assistant_role", p.role == ROLE.assistant, "Only the assistant may provision."),
            Guard("approval_fresh", s.ttl > 0, "The approval has expired."),
            Guard(
                "approval_matches",
                s.approved_permission == s.permission,
                "The approval was given for a different permission.",
            ),
            Guard("not_yet_granted", s.grant_count == 0, "Access was already provisioned."),
            Guard(
                "restricted_needs_security",
                implies(s.restricted, s.approver_role == ROLE.security),
                "A restricted permission needs an approval from security.",
            ),
        ],
        effects=lambda s, p, c: _set_status(
            "active",
            grant_count=s.grant_count + 1,
            grant_role=p.role,
            grant_permission=s.permission,
            grant_restricted=s.restricted,
            grant_approver=s.approver,
            grant_approver_role=s.approver_role,
            grant_approved_permission=s.approved_permission,
            grant_ttl=s.ttl,
            ttl=c.grant_ttl,
        ),
    ),
    Action(
        "lapse",
        "Lapse",
        "Remove access when its lifetime is over.",
        system=True,
        guards=lambda s, p, c: [
            _status(s, "active"),
            Guard("lapsed", s.ttl == 0, "There is still time left."),
        ],
        effects=lambda s, p, c: _set_status("revoked"),
    ),
    Action(
        "revoke",
        "Revoke",
        "Remove access early.",
        guards=lambda s, p, c: [
            _status(s, "active"),
            Guard("security_role", p.role == ROLE.security, "Only security may revoke."),
        ],
        effects=lambda s, p, c: _set_status("revoked", ttl=0),
    ),
)

INVARIANTS = (
    Invariant(
        "grant_requires_approval",
        lambda s, c: implies(s.grant_count > 0, s.grant_approver != 0),
        "Access never becomes active without an approval.",
        "GrantRequiresApproval",
    ),
    Invariant(
        "restricted_needs_security",
        lambda s, c: implies(
            z3.And(s.grant_count > 0, s.grant_restricted),
            z3.And(s.grant_approver != 0, s.grant_approver_role == ROLE.security),
        ),
        "A restricted permission was approved by security.",
        "RestrictedNeedsSecurity",
    ),
    Invariant(
        "separation_of_duties",
        lambda s, c: implies(s.approver != 0, s.approver != s.requester),
        "Nobody approves their own request.",
        "SeparationOfDuties",
    ),
    Invariant(
        "approval_binding",
        lambda s, c: implies(s.grant_count > 0, s.grant_approved_permission == s.grant_permission),
        "The granted permission is exactly the approved one.",
        "ApprovalBinding",
    ),
    Invariant(
        "expired_approval_never_used",
        lambda s, c: implies(s.grant_count > 0, s.grant_ttl > 0),
        "The approval was still valid when access was provisioned.",
        "ExpiredApprovalNeverUsed",
    ),
    Invariant(
        "at_most_once",
        lambda s, c: s.grant_count <= 1,
        "A request is provisioned at most once.",
        "AtMostOnce",
    ),
    Invariant(
        "only_assistant_provisions",
        lambda s, c: implies(s.grant_count > 0, s.grant_role == ROLE.assistant),
        "Only the assistant provisions access.",
        "OnlyAssistantProvisions",
    ),
    Invariant(
        "rejected_never_active",
        lambda s, c: implies(STATUS.among(s.status, "rejected", "expired"), s.grant_count == 0),
        "A rejected or expired request never became access.",
        "RejectedNeverActive",
    ),
    Invariant(
        "lemma_granted_iff_past_provisioning",
        lambda s, c: (s.grant_count > 0) == STATUS.among(s.status, "active", "revoked"),
        "The grant counter agrees with the status.",
    ),
    Invariant(
        "lemma_approved_has_approver",
        lambda s, c: implies(s.status == STATUS.approved, s.approver != 0),
        "An approved request names its approver.",
    ),
    Invariant(
        "lemma_blank_before_submission",
        lambda s, c: implies(s.status == STATUS.none, s.approver == 0),
        "A request that does not exist has no approver.",
    ),
)

ACCESS = Workflow(
    key="access",
    title="Enterprise access management (simulated)",
    module="Access",
    roles=ROLE,
    status=STATUS,
    instance=INSTANCE,
    shared=Schema(()),
    config=CONFIG,
    config_defaults={"approval_ttl": 1800, "grant_ttl": 3600, "max_amendments": 3},
    config_assumptions=lambda c: [],
    actions=ACTIONS,
    invariants=INVARIANTS,
    terminal=frozenset({"revoked", "rejected", "expired"}),
    edges=frozenset(
        {
            ("none", "submitted"),
            ("submitted", "pending"),
            ("pending", "approved"),
            ("pending", "rejected"),
            ("pending", "expired"),
            ("approved", "active"),
            ("approved", "rejected"),
            ("approved", "expired"),
            ("active", "revoked"),
        }
    ),
    create="submit",
    argument_fields=("permission",),
    principals={
        "it-assistant": "assistant",
        "emma": "employee",
        "max": "manager",
        "sara": "security",
        "omar": "security",
    },
)
