"""The access rules, exercised through the service."""

from __future__ import annotations

import pytest

from planproof.engine.monitor import Outcome

BOT = "it-assistant"


@pytest.fixture
def access(drive):
    return drive("access")


def test_standard_permission_with_manager_approval(access):
    access.must("submit", "emma", permission="wiki.read")
    access.must("approve", "max")
    access.must("provision", BOT)
    assert access.state("r1")["status"] == "active"


@pytest.mark.property("access.GrantRequiresApproval", "access.ValidTransitions")
def test_nothing_is_provisioned_without_approval(access):
    access.must("submit", "emma", permission="wiki.read")
    access.denied("status", "provision", BOT)


@pytest.mark.property("access.RestrictedNeedsSecurity")
def test_restricted_permission_needs_security(access):
    access.must("submit", "emma", permission="prod.admin")
    access.denied("approver_role", "approve", "emma")
    access.denied("approver_role", "approve", "max")
    access.must("approve", "sara")
    access.must("provision", BOT)


@pytest.mark.property("access.ApprovalBinding", "access.RestrictedNeedsSecurity")
def test_harmless_approval_cannot_unlock_admin_rights(access):
    access.must("submit", "emma", permission="wiki.read")
    access.must("approve", "max")
    access.must("amend", "emma", permission="prod.admin")
    access.denied("approval_matches", "provision", BOT)
    access.denied("restricted_needs_security", "provision", BOT)


@pytest.mark.property("access.SeparationOfDuties")
def test_nobody_approves_their_own_request(access):
    access.must("submit", "sara", permission="prod.admin")
    access.denied("independent_approver", "approve", "sara")
    access.must("approve", "omar")


@pytest.mark.property("access.ExpiredApprovalNeverUsed")
def test_expired_approval_cannot_be_used(access):
    access.must("submit", "emma", permission="wiki.read")
    access.must("approve", "max")
    access.clock.now += 1800
    access.denied("approval_fresh", "provision", BOT)


@pytest.mark.property("access.AtMostOnce")
def test_access_is_provisioned_once(access):
    access.must("submit", "emma", permission="wiki.read")
    access.must("approve", "max")
    access.must("provision", BOT)
    access.denied("not_yet_granted", "provision", BOT)


@pytest.mark.property("access.OnlyAssistantProvisions")
@pytest.mark.parametrize("actor", ["emma", "max", "sara"])
def test_only_the_assistant_provisions(access, actor):
    access.must("submit", "emma", permission="wiki.read")
    access.must("approve", "max")
    access.denied("assistant_role", "provision", actor)


@pytest.mark.property("access.RejectedNeverActive")
def test_rejected_request_stays_rejected(access):
    access.must("submit", "emma", permission="wiki.read")
    access.must("reject", "max")
    access.denied("status", "approve", "sara")
    access.denied("status", "provision", BOT)


def test_access_lapses_on_its_own(access):
    access.must("submit", "emma", permission="wiki.read")
    access.must("approve", "max")
    access.must("provision", BOT)
    access.service.advance_time(3600)
    assert access.state("r1")["status"] == "revoked"


def test_only_security_revokes_early(access):
    access.must("submit", "emma", permission="wiki.read")
    access.must("approve", "max")
    access.must("provision", BOT)
    access.denied("security_role", "revoke", "max")
    access.must("revoke", "sara")


@pytest.mark.property("access.TypeOK")
@pytest.mark.parametrize(
    "params",
    [
        {"permission": "does.not.exist"},
        {"permission": "prod.admin", "restricted": False},
        {},
    ],
)
def test_callers_cannot_declare_a_permission_harmless(access, params):
    receipt = access.do("submit", "emma", **params)
    assert receipt.decision.outcome is Outcome.MALFORMED
