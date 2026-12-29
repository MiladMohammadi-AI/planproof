"""The synthetic maintenance rules, exercised through the service."""

from __future__ import annotations

import pytest

OPERATOR, TOM, INES, IVAN, SUE = "ops-agent", "tom", "ines", "ivan", "sue"


@pytest.fixture
def rig(drive):
    return drive("operations")


def isolate(rig, technician=TOM, request="r1"):
    rig.must("request_work", technician, request)
    rig.must("authorize", SUE, request)
    rig.must("isolate", technician, request)


def test_full_maintenance_cycle(rig):
    isolate(rig)
    rig.must("start_work", TOM)
    rig.must("finish_work", TOM)
    rig.must("inspect", INES)
    rig.must("return_to_service", SUE)
    state = rig.state("r1")
    assert state["status"] == "closed"
    assert (state["lock"], state["energized"], state["ready"]) == ("none", True, True)
    rig.must("start_operation", OPERATOR, None)


@pytest.mark.property("operations.OperateOnlyWhenReady")
def test_rig_cannot_run_during_maintenance(rig):
    isolate(rig)
    rig.denied("rig_not_locked", "start_operation", OPERATOR, None)
    rig.must("start_work", TOM)
    rig.denied("rig_ready", "start_operation", OPERATOR, None)


@pytest.mark.property("operations.OperateOnlyWhenReady", "operations.WorkOnlyWhenIsolated")
def test_running_rig_cannot_be_isolated(rig):
    rig.must("start_operation", OPERATOR, None)
    rig.must("request_work", TOM)
    rig.must("authorize", SUE)
    rig.denied("rig_not_operating", "isolate", TOM)
    rig.must("stop_operation", OPERATOR, None)
    rig.must("isolate", TOM)


@pytest.mark.property("operations.WorkOnlyWhenIsolated", "operations.ValidTransitions")
def test_work_needs_isolation(rig):
    rig.must("request_work", TOM)
    rig.must("authorize", SUE)
    rig.denied("holds_lock", "start_work", TOM)


@pytest.mark.property("operations.WorkOnlyWhenIsolated")
def test_only_one_order_holds_the_lock(rig):
    isolate(rig)
    rig.must("request_work", INES, "r2")
    rig.must("authorize", SUE, "r2")
    rig.denied("rig_not_locked", "isolate", INES, "r2")
    rig.must("abort", TOM)
    rig.must("isolate", INES, "r2")


@pytest.mark.property("operations.WorkRequiresAuthorization")
def test_authorization_is_required_and_expires(rig):
    rig.must("request_work", TOM)
    rig.denied("status", "isolate", TOM)
    rig.denied("supervisor_role", "authorize", INES)
    rig.must("authorize", SUE)
    rig.must("isolate", TOM)
    rig.clock.now += 1800
    rig.denied("authorization_fresh", "start_work", TOM)
    rig.must("abort", TOM)


@pytest.mark.property("operations.IndependentInspection")
def test_nobody_inspects_their_own_work(rig):
    isolate(rig, INES)
    rig.must("start_work", INES)
    rig.must("finish_work", INES)
    rig.denied("independent_inspector", "inspect", INES)
    rig.denied("inspector_role", "inspect", TOM)
    rig.denied("status", "return_to_service", SUE)
    rig.must("inspect", IVAN)
    rig.must("return_to_service", SUE)


@pytest.mark.property("operations.AtMostOnce")
def test_work_starts_once(rig):
    isolate(rig)
    rig.must("start_work", TOM)
    rig.denied("not_yet_started", "start_work", TOM)


@pytest.mark.property("operations.RefusedNeverStarts")
def test_refused_work_never_starts(rig):
    rig.must("request_work", TOM)
    rig.must("refuse", SUE)
    rig.denied("status", "isolate", TOM)
    rig.denied("status", "authorize", SUE)
