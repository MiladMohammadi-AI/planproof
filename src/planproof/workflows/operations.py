"""Maintenance on one synthetic test rig.  Mirrors ``specs/operations/Operations.tla``.

This is an illustration of the method, not certified safety software.
"""

from __future__ import annotations

from typing import Any

import z3

from planproof.engine.definition import Action, Guard, Invariant, Scope, Workflow, implies
from planproof.engine.schema import Domain, Schema, View, boolean, choice, ident, integer

STATUS = Domain(
    "operations.status",
    (
        "none",
        "requested",
        "authorized",
        "isolated",
        "in_progress",
        "work_done",
        "inspected",
        "closed",
        "rejected",
        "expired",
        "aborted",
    ),
)
ROLE = Domain("operations.role", ("system", "operator", "technician", "inspector", "supervisor"))

INSTANCE = Schema(
    (
        ident("id"),
        choice("status", STATUS, "none"),
        ident("technician"),
        ident("authorizer"),
        choice("authorizer_role", ROLE, "operator"),
        integer("ttl"),
        ident("inspector"),
        choice("inspector_role", ROLE, "operator"),
        # Evidence captured when work started: start[w] in the TLA+ model.
        integer("start_count"),
        ident("start_authorizer"),
        choice("start_authorizer_role", ROLE, "operator"),
        integer("start_ttl"),
        boolean("start_energized"),
        ident("start_lock"),
    )
)
SHARED = Schema(
    (
        boolean("energized", True),
        ident("lock"),
        boolean("ready", True),
        boolean("operating", False),
    )
)
CONFIG = Schema((integer("auth_ttl", minimum=1),))


def _status(s: View, *values: str) -> Guard:
    return Guard(
        "status", STATUS.among(s.status, *values), f"The status must be {' or '.join(values)}."
    )


def _set_status(value: str, **more: Any) -> dict[str, Any]:
    return {"status": STATUS[value], **more}


def _own_order(s: View, p: View) -> Guard:
    return Guard(
        "assigned_technician",
        p.actor == s.technician,
        "Only the technician who requested this work may do this.",
    )


def _supervisor(p: View) -> Guard:
    return Guard("supervisor_role", p.role == ROLE.supervisor, "Only a supervisor may do this.")


def _operator(p: View) -> Guard:
    return Guard("operator_role", p.role == ROLE.operator, "Only the operator may do this.")


def _fresh(s: View) -> Guard:
    return Guard("authorization_fresh", s.ttl > 0, "The authorization has expired.")


def _holds_lock(s: View) -> Guard:
    return Guard("holds_lock", s.lock == s.id, "This work order does not hold the lockout.")


ACTIONS = (
    Action(
        "request_work",
        "RequestWork",
        "Ask for maintenance on the rig.",
        guards=lambda s, p, c: [
            _status(s, "none"),
            Guard(
                "may_request",
                ROLE.among(p.role, "technician", "inspector"),
                "Only a technician or an inspector may request work.",
            ),
        ],
        effects=lambda s, p, c: _set_status("requested", technician=p.actor, ttl=c.auth_ttl),
    ),
    Action(
        "authorize",
        "Authorize",
        "Authorize the work for a limited time.",
        needs_version=True,
        guards=lambda s, p, c: [
            _status(s, "requested"),
            Guard("window_open", s.ttl > 0, "The request has lapsed."),
            _supervisor(p),
        ],
        effects=lambda s, p, c: _set_status(
            "authorized", authorizer=p.actor, authorizer_role=p.role, ttl=c.auth_ttl
        ),
    ),
    Action(
        "refuse",
        "Refuse",
        "Refuse the work or withdraw the authorization.",
        guards=lambda s, p, c: [_status(s, "requested", "authorized"), _supervisor(p)],
        effects=lambda s, p, c: _set_status("rejected", ttl=0),
    ),
    Action(
        "expire",
        "Expire",
        "Close a request or authorization that has run out.",
        system=True,
        guards=lambda s, p, c: [
            _status(s, "requested", "authorized"),
            Guard("lapsed", s.ttl == 0, "There is still time left."),
        ],
        effects=lambda s, p, c: _set_status("expired"),
    ),
    Action(
        "isolate",
        "Isolate",
        "Lock out and de-energize the simulated rig.",
        protected=True,
        guards=lambda s, p, c: [
            _status(s, "authorized"),
            _own_order(s, p),
            _fresh(s),
            Guard("rig_not_locked", s.lock == 0, "Another work order holds the lockout."),
            Guard("rig_not_operating", z3.Not(s.operating), "An operation is running."),
        ],
        effects=lambda s, p, c: _set_status("isolated", lock=s.id, energized=z3.BoolVal(False)),
    ),
    Action(
        "start_work",
        "StartWork",
        "Begin work on the isolated rig.",
        protected=True,
        guards=lambda s, p, c: [
            _status(s, "isolated"),
            _own_order(s, p),
            _fresh(s),
            _holds_lock(s),
            Guard("rig_de_energized", z3.Not(s.energized), "The rig is energized."),
            Guard("not_yet_started", s.start_count == 0, "The work already started."),
        ],
        effects=lambda s, p, c: _set_status(
            "in_progress",
            start_count=s.start_count + 1,
            start_authorizer=s.authorizer,
            start_authorizer_role=s.authorizer_role,
            start_ttl=s.ttl,
            start_energized=s.energized,
            start_lock=s.lock,
            ttl=0,
            ready=z3.BoolVal(False),
        ),
    ),
    Action(
        "abort",
        "Abort",
        "Leave the rig untouched and release the lockout.",
        guards=lambda s, p, c: [_status(s, "isolated"), _own_order(s, p)],
        effects=lambda s, p, c: _set_status(
            "aborted", ttl=0, lock=z3.IntVal(0), energized=z3.BoolVal(True)
        ),
    ),
    Action(
        "finish_work",
        "FinishWork",
        "Report the work as done.",
        guards=lambda s, p, c: [_status(s, "in_progress"), _own_order(s, p)],
        effects=lambda s, p, c: _set_status("work_done"),
    ),
    Action(
        "inspect",
        "Inspect",
        "Inspect work that somebody else did.",
        guards=lambda s, p, c: [
            _status(s, "work_done"),
            Guard("inspector_role", p.role == ROLE.inspector, "Only an inspector may do this."),
            Guard(
                "independent_inspector",
                p.actor != s.technician,
                "Nobody may inspect their own work.",
            ),
        ],
        effects=lambda s, p, c: _set_status("inspected", inspector=p.actor, inspector_role=p.role),
    ),
    Action(
        "return_to_service",
        "ReturnToService",
        "Release the lockout after a successful inspection.",
        protected=True,
        guards=lambda s, p, c: [_status(s, "inspected"), _supervisor(p), _holds_lock(s)],
        effects=lambda s, p, c: _set_status(
            "closed",
            lock=z3.IntVal(0),
            energized=z3.BoolVal(True),
            ready=z3.BoolVal(True),
        ),
    ),
    Action(
        "start_operation",
        "StartOperation",
        "Run the simulated rig.",
        scope=Scope.SHARED,
        protected=True,
        guards=lambda s, p, c: [
            _operator(p),
            Guard("not_operating", z3.Not(s.operating), "An operation is already running."),
            Guard("rig_ready", s.ready, "The rig is not ready for operation."),
            Guard("rig_energized", s.energized, "The rig is de-energized."),
            Guard("rig_not_locked", s.lock == 0, "The rig is locked out for maintenance."),
        ],
        effects=lambda s, p, c: {"operating": z3.BoolVal(True)},
    ),
    Action(
        "stop_operation",
        "StopOperation",
        "Stop the simulated rig.",
        scope=Scope.SHARED,
        guards=lambda s, p, c: [
            _operator(p),
            Guard("is_operating", s.operating, "No operation is running."),
        ],
        effects=lambda s, p, c: {"operating": z3.BoolVal(False)},
    ),
)


def _work_open(s: View) -> Any:
    return STATUS.among(s.status, "in_progress", "work_done", "inspected")


INVARIANTS = (
    Invariant(
        "work_only_when_isolated",
        lambda s, c: z3.And(
            implies(_work_open(s), z3.And(z3.Not(s.energized), s.lock == s.id)),
            implies(s.start_count > 0, z3.And(z3.Not(s.start_energized), s.start_lock == s.id)),
        ),
        "Work happens only on a locked-out, de-energized rig.",
        "WorkOnlyWhenIsolated",
    ),
    Invariant(
        "work_requires_authorization",
        lambda s, c: implies(
            s.start_count > 0,
            z3.And(
                s.start_authorizer != 0,
                s.start_authorizer_role == ROLE.supervisor,
                s.start_ttl > 0,
            ),
        ),
        "Work started under a valid authorization from a supervisor.",
        "WorkRequiresAuthorization",
    ),
    Invariant(
        "operate_only_when_ready",
        lambda s, c: implies(s.operating, z3.And(s.ready, s.energized, s.lock == 0)),
        "The rig operates only when it is ready, energized and not locked out.",
        "OperateOnlyWhenReady",
        shared=True,
    ),
    Invariant(
        "no_operation_during_work",
        lambda s, c: implies(s.operating, z3.Not(_work_open(s))),
        "The rig never operates while work is open.",
        "OperateOnlyWhenReady",
    ),
    Invariant(
        "independent_inspection",
        lambda s, c: z3.And(
            implies(s.status == STATUS.closed, s.inspector != 0),
            implies(
                s.inspector != 0,
                z3.And(s.inspector_role == ROLE.inspector, s.inspector != s.technician),
            ),
        ),
        "Somebody other than the technician inspected the work.",
        "IndependentInspection",
    ),
    Invariant(
        "at_most_once",
        lambda s, c: s.start_count <= 1,
        "A work order starts at most once.",
        "AtMostOnce",
    ),
    Invariant(
        "refused_never_starts",
        lambda s, c: implies(
            STATUS.among(s.status, "rejected", "expired", "aborted"), s.start_count == 0
        ),
        "Refused, expired or aborted work never started.",
        "RefusedNeverStarts",
    ),
    Invariant(
        "lemma_lock_matches_status",
        lambda s, c: implies(
            z3.Or(s.status == STATUS.isolated, _work_open(s)),
            z3.And(s.lock == s.id, z3.Not(s.energized)),
        ),
        "An isolated or open work order holds the lockout.",
    ),
    Invariant(
        "lemma_started_iff_past_start",
        lambda s, c: (s.start_count > 0) == z3.Or(_work_open(s), s.status == STATUS.closed),
        "The start counter agrees with the status.",
    ),
    Invariant(
        "lemma_authorized_by_supervisor",
        lambda s, c: implies(
            STATUS.among(s.status, "authorized", "isolated"),
            z3.And(s.authorizer != 0, s.authorizer_role == ROLE.supervisor),
        ),
        "An authorized work order names a supervisor.",
    ),
    Invariant(
        "lemma_inspected_has_inspector",
        lambda s, c: (s.inspector != 0) == STATUS.among(s.status, "inspected", "closed"),
        "An inspector is recorded exactly from the inspection on.",
    ),
)

OPERATIONS = Workflow(
    key="operations",
    title="Test-rig maintenance (synthetic, not certified)",
    module="Operations",
    roles=ROLE,
    status=STATUS,
    instance=INSTANCE,
    shared=SHARED,
    config=CONFIG,
    config_defaults={"auth_ttl": 1800},
    config_assumptions=lambda c: [],
    actions=ACTIONS,
    invariants=INVARIANTS,
    terminal=frozenset({"closed", "rejected", "expired", "aborted"}),
    edges=frozenset(
        {
            ("none", "requested"),
            ("requested", "authorized"),
            ("requested", "rejected"),
            ("requested", "expired"),
            ("authorized", "isolated"),
            ("authorized", "rejected"),
            ("authorized", "expired"),
            ("isolated", "in_progress"),
            ("isolated", "aborted"),
            ("in_progress", "work_done"),
            ("work_done", "inspected"),
            ("inspected", "closed"),
        }
    ),
    create="request_work",
    argument_fields=("technician",),
    principals={
        "ops-agent": "operator",
        "tom": "technician",
        "ines": "inspector",
        "ivan": "inspector",
        "sue": "supervisor",
    },
)
