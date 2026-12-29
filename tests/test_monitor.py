"""The decision procedure itself: every road that is not SAT-then-UNSAT is a denial."""

from __future__ import annotations

import dataclasses

import pytest
import z3
from hypothesis import given
from hypothesis import strategies as st

from planproof.engine.monitor import Monitor, Outcome
from planproof.engine.schema import SchemaError
from planproof.evaluation.rules import RULES
from planproof.workflows import ACCESS, OPERATIONS, REFUND, WORKFLOWS

CONFIG = REFUND.config_defaults
AGENT = {"actor": "bot", "role": "agent"}


def state(**changes):
    return {**REFUND.full.defaults(), "id": "r1", **changes}


VALIDATED = state(status="validated", amount=50, payee="carol", requester="bot")


@pytest.fixture
def monitor(monitors):
    return monitors["refund"]


def test_allowed_decision_reports_both_queries(monitor):
    decision = monitor.decide(VALIDATED, "begin_execute", AGENT, CONFIG)
    assert decision.allowed
    assert (decision.transition_result, decision.invariant_result) == ("sat", "unsat")
    assert decision.next_state["spent"] == 50
    assert decision.next_state["payee"] == "carol"


def test_denial_names_every_violated_guard_and_a_core(monitor):
    bad = state(status="pending", amount=900, payee="carol", requester="bot", ttl=5)
    decision = monitor.decide(bad, "begin_execute", {"actor": "x", "role": "viewer"}, CONFIG)
    assert set(decision.violated) == {
        "status",
        "agent_role",
        "approval_present",
        "within_request_limit",
    }
    assert decision.unsat_core
    assert decision.next_state is None


@pytest.mark.property("refund.TypeOK", "operations.TypeOK")
@pytest.mark.parametrize(
    ("change", "params"),
    [
        ({"status": "paid"}, AGENT),
        ({"amount": "50"}, AGENT),
        ({"amount": True}, AGENT),
        ({"amount": -1}, AGENT),
        ({"amount": 1.5}, AGENT),
        ({"surprise": 1}, AGENT),
        ({}, {"actor": "bot"}),
        ({}, {"actor": "bot", "role": "root"}),
        ({}, {"actor": "", "role": "agent"}),
        ({}, {"actor": "none", "role": "agent"}),
        ({}, {**AGENT, "force": True}),
        ({"id": "none"}, AGENT),
    ],
)
def test_malformed_input_is_denied(monitor, change, params):
    decision = monitor.decide({**VALIDATED, **change}, "begin_execute", params, CONFIG)
    assert decision.outcome is Outcome.MALFORMED


def test_incomplete_state_is_denied_not_guessed(monitor):
    """An unpinned variable would let the solver choose a convenient value."""
    for name in VALIDATED:
        partial = {k: v for k, v in VALIDATED.items() if k != name}
        assert not monitor.decide(partial, "begin_execute", AGENT, CONFIG).allowed


def test_unknown_action_is_denied(monitor):
    decision = monitor.decide(VALIDATED, "transfer_everything", AGENT, CONFIG)
    assert decision.outcome is Outcome.UNKNOWN_ACTION


def test_corrupt_stored_state_is_denied(monitor):
    corrupt = {**VALIDATED, "spent": 5000}
    decision = monitor.decide(corrupt, "amend", {**AGENT, "amount": 1, "payee": "carol"}, CONFIG)
    assert decision.outcome is Outcome.CORRUPT_STATE
    assert "budget_respected" in decision.explanation


class _Solver:
    """Delegates to a real solver but overrides the answers of check()."""

    def __init__(self, real, answers):
        self._real, self._answers = real, iter(answers)

    def __getattr__(self, name):
        return getattr(self._real, name)

    def check(self):
        real = self._real.check()
        answer = next(self._answers)
        if isinstance(answer, Exception):
            raise answer
        return real if answer is None else answer


@pytest.mark.parametrize(
    ("answers", "outcome"),
    [
        ([z3.unknown], Outcome.SOLVER_UNKNOWN),
        ([None, z3.unknown], Outcome.SOLVER_UNKNOWN),
        ([z3.Z3Exception("boom")], Outcome.SOLVER_ERROR),
        ([None, MemoryError()], Outcome.SOLVER_ERROR),
    ],
)
def test_solver_trouble_fails_closed(answers, outcome):
    monitor = Monitor(REFUND)
    compiled = monitor._compiled["begin_execute"]
    compiled.solver = _Solver(compiled.solver, answers)
    decision = monitor.decide(VALIDATED, "begin_execute", AGENT, CONFIG)
    assert (decision.allowed, decision.outcome) == (False, outcome)


def test_monitor_recovers_after_solver_trouble():
    monitor = Monitor(REFUND)
    compiled = monitor._compiled["begin_execute"]
    real = compiled.solver
    compiled.solver = _Solver(real, [z3.Z3Exception("boom")])
    monitor.decide(VALIDATED, "begin_execute", AGENT, CONFIG)
    compiled.solver = real
    assert monitor.decide(VALIDATED, "begin_execute", AGENT, CONFIG).allowed


def test_second_query_catches_a_forgotten_guard():
    """Remove the budget guard: the invariant check still blocks the overdraft."""
    original = REFUND.by_name["begin_execute"]
    careless = dataclasses.replace(
        original,
        guards=lambda s, p, c: [g for g in original.guards(s, p, c) if g.name != "within_budget"],
    )
    actions = tuple(careless if a is original else a for a in REFUND.actions)
    monitor = Monitor(dataclasses.replace(REFUND, actions=actions))
    decision = monitor.decide({**VALIDATED, "spent": 1990}, "begin_execute", AGENT, CONFIG)
    assert decision.outcome is Outcome.INVARIANT_VIOLATED
    assert (decision.transition_result, decision.invariant_result) == ("sat", "sat")


def test_effects_may_only_write_declared_fields():
    original = REFUND.by_name["complete"]
    wrong = dataclasses.replace(original, effects=lambda s, p, c: {"typo": s.amount})
    s, after = REFUND.full.view("s"), REFUND.full.view("after")
    with pytest.raises(ValueError, match="typo"):
        REFUND.transition(wrong, s, s, s, after)


def test_schema_rejects_unknown_and_missing_names():
    with pytest.raises(SchemaError, match="missing"):
        REFUND.config.validate({})


# --- Differential testing against an independent implementation -------------------------

IDENTS = st.sampled_from(["none", "ann", "ben", "cat"])


def _values(field):
    kind = field.kind.value
    if kind == "bool":
        return st.booleans()
    if kind == "enum":
        return st.sampled_from(field.domain.values)
    if kind == "ident":
        return IDENTS
    return st.integers(0, 4)


@st.composite
def situations(draw, workflow):
    """Random state, action and limits, including combinations that are unreachable."""
    action = draw(st.sampled_from(workflow.actions))
    current = {f.name: draw(_values(f)) for f in workflow.state_schema(action).fields}
    params = {f.name: draw(_values(f)) for f in workflow.param_schema(action).fields}
    config = {f.name: draw(st.integers(max(1, f.minimum or 0), 4)) for f in workflow.config.fields}
    if "id" in current:
        current["id"] = "r1"
    if params["actor"] == "none":
        params["actor"] = "ann"
    return action, current, params, config


@pytest.mark.parametrize("workflow", [REFUND, ACCESS, OPERATIONS], ids=lambda w: w.key)
def test_monitor_agrees_with_handwritten_rules(workflow, monitors):
    """The plain Python rules share no code with the Z3 definitions."""

    @given(situations(workflow))
    def compare(situation):
        action, current, params, config = situation
        decision = monitors[workflow.key].decide(current, action.name, params, config)
        expected = RULES[workflow.key](current, action.name, params, config)
        if decision.outcome is Outcome.CORRUPT_STATE:
            return  # the monitor additionally distrusts states that break an invariant
        assert decision.outcome in {Outcome.ALLOWED, Outcome.GUARD_VIOLATED}, decision
        assert decision.allowed == expected

    compare()


@pytest.mark.parametrize("workflow", WORKFLOWS.values(), ids=lambda w: w.key)
def test_allowed_steps_keep_every_invariant(workflow, monitors):
    """Random walks: whatever is allowed leads to a state from which work can go on."""

    @given(st.data())
    def walk(data):
        monitor = monitors[workflow.key]
        config = workflow.config_defaults
        current = {**workflow.full.defaults(), "id": "r1"}
        for _ in range(8):
            action = data.draw(st.sampled_from(workflow.actions))
            params = {f.name: data.draw(_values(f)) for f in workflow.param_schema(action).fields}
            if params["actor"] == "none":
                params["actor"] = "ann"
            visible = {f.name: current[f.name] for f in workflow.state_schema(action).fields}
            decision = monitor.decide(visible, action.name, params, config)
            assert decision.outcome in {Outcome.ALLOWED, Outcome.GUARD_VIOLATED}
            if decision.allowed:
                current.update(decision.next_state)

    walk()
