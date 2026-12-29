"""The committed charts show the committed measurements."""

import csv
import json
from xml.etree import ElementTree

import pytest

from benchmarks import plot

SVG = "{http://www.w3.org/2000/svg}"


@pytest.fixture(scope="module")
def drawn():
    return {name: chart.svg() for name, chart in plot.charts().items()}


def texts(svg):
    return [t.text for t in ElementTree.fromstring(svg).iter(f"{SVG}text")]


def test_files_are_up_to_date(drawn):
    assert {f.stem for f in plot.OUT.glob("*.svg")} == set(drawn)
    for name, svg in drawn.items():
        assert (plot.OUT / f"{name}.svg").read_text("utf-8") == svg, name


def test_labels_carry_the_measured_numbers(drawn):
    summary = json.loads((plot.RESULTS / "summary.json").read_text("utf-8"))
    for chart, metric in (
        ("unsafe-accepted", "unsafe_accepted"),
        ("safe-accepted", "safe_accepted"),
    ):
        labels = " ".join(texts(drawn[chart]))
        for guard in summary["guards"]:
            assert guard["guard"] in labels
            assert f"({guard[metric]['count']}/{guard[metric]['total']})" in labels


def test_bars_are_proportional(drawn):
    summary = json.loads((plot.RESULTS / "summary.json").read_text("utf-8"))
    bars = [
        float(r.get("width"))
        for r in ElementTree.fromstring(drawn["unsafe-accepted"]).iter(f"{SVG}rect")
        if r.get("fill") == plot.VIOLET
    ]
    expected = [560 * g["unsafe_accepted"]["rate"] for g in summary["guards"]]
    assert bars == pytest.approx(expected, abs=0.06)


def test_growth_shows_the_largest_run(drawn):
    with (plot.RESULTS / "scaling.csv").open(encoding="utf-8", newline="") as file:
        rows = [r for r in csv.DictReader(file) if r["dimension"] == "requests"]
    largest = max(int(r["distinct_states"]) for r in rows)
    assert f"{largest:,}" in texts(drawn["state-space"])


def test_everything_stays_on_the_canvas(drawn):
    for name, svg in drawn.items():
        root = ElementTree.fromstring(svg)
        height = float(root.get("height"))
        for node in root.iter(f"{SVG}text"):
            assert 0 <= float(node.get("x")) <= plot.WIDTH, name
            assert 0 <= float(node.get("y")) <= height, name
