"""The specifications, TLC, the proofs and the correspondence between them."""

from __future__ import annotations

import dataclasses
import re
from itertools import pairwise

import pytest

from planproof.engine.definition import Invariant
from planproof.engine.induction import Prover
from planproof.evaluation.conformance import ABSTRACTIONS, check, model_constants
from planproof.registry import load_registry
from planproof.tlc import toolchain
from planproof.tlc.runner import ERROR, load_results, run
from planproof.tlc.values import parse_label, parse_state, parse_value
from planproof.workflows import OPERATIONS, REFUND, WORKFLOWS

REGISTRY = load_registry()
needs_tlc = pytest.mark.skipif(not toolchain.available(), reason="Java or TLC is not installed")
SMALL = [c for c in REGISTRY.configs() if c.name.endswith("_small")]


@needs_tlc
@pytest.mark.tlc
@pytest.mark.parametrize("config", SMALL, ids=lambda c: c.name)
def test_reference_models_pass(config):
    result, log = run(config)
    assert result.as_expected, log[-1500:]
    assert result.states_left == 0


@needs_tlc
@pytest.mark.tlc
@pytest.mark.parametrize("config", REGISTRY.lab_configs(), ids=lambda c: c.name)
def test_faulty_models_fail_as_predicted(config):
    result, log = run(config)
    assert result.as_expected, log[-1500:]
    if config.expected_violation:
        assert result.trace[0]["action"] == "Init"
        assert len(result.trace) > 1
    for before, after in pairwise(result.trace):
        assert (before["state"] == after["state"]) == (after["action"] == "Stuttering")
    assert (result.loop == "stuttering") == any(
        step["action"] == "Stuttering" for step in result.trace
    )


@needs_tlc
@pytest.mark.tlc
def test_broken_specification_is_an_error_not_a_pass(tmp_path):
    module = tmp_path / "Broken.tla"
    module.write_text("---- MODULE Broken ----\nNext == TRUE /\\ \n====\n")
    (tmp_path / "Broken.cfg").write_text("SPECIFICATION Spec\n")
    config = dataclasses.replace(SMALL[0], module=module, file=tmp_path / "Broken.cfg")
    result, _ = run(config)
    assert (result.status, result.as_expected) == (ERROR, False)


@needs_tlc
@pytest.mark.tlc
@pytest.mark.slow
@pytest.mark.parametrize(
    ("name", "states"),
    [("MCOperations_small", 113), ("MCRefund_small", 90), ("MCAccess_small", 90)],
)
def test_monitor_matches_tlc_state_graph(name, states):
    """A quick sample; ``planproof conform`` runs the full comparison."""
    report = check(REGISTRY.find(name), max_states=states, processes=2)
    assert report.states_compared == states
    assert report.allowed > 0
    assert report.denied > 0
    assert report.time_steps > 0
    assert report.mismatches == []


@needs_tlc
@pytest.mark.tlc
@pytest.mark.slow
def test_conformance_detects_a_wrong_monitor(monkeypatch):
    """The comparison must be able to fail: give the monitor another limit than TLC."""
    wrong = dataclasses.replace(
        ABSTRACTIONS["operations"], roles={**ABSTRACTIONS["operations"].roles, "tom": "operator"}
    )
    from planproof.evaluation import conformance

    config = REGISTRY.find("MCOperations_small")
    graph = conformance.export_graph(config)
    monkeypatch.setitem(conformance.ABSTRACTIONS, "operations", wrong)
    comparison = conformance.Comparison(config, graph)
    report = conformance.Report(config.name, "operations", 0, 0, False)
    comparison.compare(graph.initial[0], report)
    assert report.mismatches


@pytest.mark.parametrize("workflow", WORKFLOWS.values(), ids=lambda w: w.key)
def test_invariants_are_inductive(workflow):
    results = {o.name: o.result for o in Prover(workflow).prove()}
    assert set(results.values()) == {"proved"}, results


def test_prover_refutes_a_false_invariant():
    claim = Invariant("never_spends", lambda s, c: s.spent == 0, "false on purpose", shared=True)
    prover = Prover(dataclasses.replace(REFUND, invariants=(*REFUND.invariants, claim)))
    refuted = {o.name for o in prover.prove() if o.result == "refuted"}
    assert refuted == {"step(begin_execute)", "interference(begin_execute)"}


def test_prover_notices_a_missing_guard():
    removed = {(a.action, a.guard): a.broken for a in Prover(OPERATIONS).ablate() if a.broken}
    assert "independent_inspection" in removed["inspect", "independent_inspector"]
    assert "work_only_when_isolated" in removed["isolate", "rig_not_locked"]


@pytest.mark.parametrize("workflow", WORKFLOWS.values(), ids=lambda w: w.key)
def test_definition_and_specification_use_the_same_names(workflow):
    text = REGISTRY.specifications[workflow.key].module.read_text(encoding="utf-8")
    edges = text.split("AllowedEdges ==")[1].split("ValidTransitions")[0]
    assert set(re.findall(r'<<"(\w+)", "(\w+)">>', edges)) == workflow.edges
    for action in workflow.actions:
        assert re.search(rf"^{action.tla}\(", text, re.MULTILINE), action.tla
    for invariant in workflow.invariants:
        if invariant.tla:
            assert re.search(rf"^{invariant.tla} ==", text, re.MULTILINE)
    safety = {
        p.name for p in REGISTRY.specifications[workflow.key].properties if p.kind == "safety"
    }
    assert safety - {"ValidTransitions"} == {i.tla for i in workflow.invariants if i.tla}


def test_registry_and_configurations_agree():
    for specification in REGISTRY.specifications.values():
        checked = {p for c in specification.configs for p in c.checked_properties()}
        assert checked == {p.name for p in specification.properties}


def test_saved_results_are_complete_and_as_expected():
    results = load_results()
    assert len(results) == len(REGISTRY.configs()) + len(REGISTRY.lab_configs())
    assert all(r.as_expected for r in results)


def test_unknown_configuration():
    with pytest.raises(KeyError):
        REGISTRY.find("nope")


def test_model_constants():
    assert model_constants(REGISTRY.find("MCRefund_small"))["Budget"] == 5


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ('[a |-> 1, b |-> {"x", "y"}]', {"a": 1, "b": ["x", "y"]}),
        ('("r1" :> 1 @@ "r2" :> <<TRUE, -2>>)', {"r1": 1, "r2": (True, -2)}),
        ("{}", []),
        ('"a \\"quoted\\" word"', 'a "quoted" word'),
    ],
)
def test_parse_value(text, value):
    assert parse_value(text) == value


@pytest.mark.parametrize("text", ["[a -> 1]", "1 2", "|->", "(1 :> 2 ;"])
def test_parse_value_rejects_nonsense(text):
    with pytest.raises((ValueError, IndexError)):
        parse_value(text)


def test_parse_state_and_label():
    assert parse_state('/\\ x = 1\n/\\ y = [a |-> "b"]') == {"x": 1, "y": {"a": "b"}}
    assert parse_label('Create("r1",[amount |-> 3])') == ("Create", ("r1", {"amount": 3}))
    assert parse_label("Tick") == ("Tick", ())
