"""Draw every chart from the saved measurements as SVG.  Run: python -m benchmarks.plot

Only the standard library is used, and the same measurements always give the same files.
No number is typed in here: a chart can only show what is in results/.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from typing import Any
from xml.sax.saxutils import escape, quoteattr

from benchmarks.run import RESULTS, percentile, read_csv
from planproof.tlc.runner import load_results

OUT = RESULTS / "charts"
GROUND, LINE, INK, DIM = "#0b0f19", "#263049", "#e8ebf4", "#a3adc4"
VIOLET, CYAN, AMBER = "#8b5cf6", "#0fa3c4", "#c2740c"
SERIES = (
    ("refund", "Refunds", VIOLET),
    ("access", "Access requests", CYAN),
    ("operations", "Rig maintenance", AMBER),
)
WIDTH = 1000
Scale = Callable[[float], float]


def linear(low: float, high: float, start: float, end: float) -> Scale:
    return lambda v: start + (end - start) * (v - low) / (high - low)


def logarithmic(low: float, high: float, start: float, end: float) -> Scale:
    inner = linear(math.log10(low), math.log10(high), start, end)
    return lambda v: inner(math.log10(v))


class Chart:
    def __init__(self, title: str, context: str, height: int) -> None:
        self.title, self.context, self.height = title, context, height
        self.parts: list[str] = []

    def rect(self, x: float, y: float, w: float, h: float, color: str) -> None:
        self.parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
            f'rx="2" fill="{color}"/>'
        )

    def line(self, points: list[tuple[float, float]], color: str, width: float = 1) -> None:
        path = "L".join(f"{x:.1f} {y:.1f}" for x, y in points)
        self.parts.append(
            f'<path d="M{path}" stroke="{color}" stroke-width="{width}" fill="none"/>'
        )

    def dot(self, x: float, y: float, color: str) -> None:
        self.parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{color}"/>')

    def text(
        self, x: float, y: float, text: str, *, size: int = 16, color: str = INK, at: str = "start"
    ) -> None:
        self.parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" '
            f'text-anchor="{at}">{escape(text)}</text>'
        )

    def whisker(self, low: float, high: float, y: float, color: str) -> None:
        self.line([(low, y), (high, y)], color, 1.5)
        for x in (low, high):
            self.line([(x, y - 6), (x, y + 6)], color, 1.5)

    def x_axis(
        self, scale: Scale, ticks: dict[float, str], top: float, bottom: float, name: str
    ) -> None:
        for value, label in ticks.items():
            x = scale(value)
            self.line([(x, top), (x, bottom)], LINE)
            self.text(x, bottom + 22, label, size=14, color=DIM, at="middle")
        middle = (scale(min(ticks)) + scale(max(ticks))) / 2
        self.text(middle, bottom + 50, name, size=15, color=DIM, at="middle")

    def svg(self) -> str:
        body = "\n".join(self.parts)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {self.height}" '
            f'width="{WIDTH}" height="{self.height}" role="img" aria-label={quoteattr(self.title)} '
            f"font-family=\"'IBM Plex Sans','Segoe UI',system-ui,Arial,sans-serif\">\n"
            f'<rect width="{WIDTH}" height="{self.height}" fill="{GROUND}"/>\n'
            f'<text x="24" y="40" font-size="22" font-weight="700" fill="{INK}">'
            f"{escape(self.title)}</text>\n"
            f'<text x="24" y="{self.height - 18}" font-size="13" fill="{DIM}">'
            f"{escape(self.context)}</text>\n{body}\n</svg>\n"
        )


def rates(summary: Any, pick: Any, title: str, axis: str, context: str) -> Chart:
    # A guardrail without measurements is left out here and named "not measured" in the tables.
    guards = [g for g in summary["guards"] if pick(g)["total"]]
    bottom = 76 + 50 * len(guards)
    chart = Chart(title, context, bottom + 100)
    scale = linear(0, 100, 270, 830)
    chart.x_axis(scale, {v: f"{v:.0f}" for v in (0.0, 20, 40, 60, 80, 100)}, 70, bottom, axis)
    for row, guard in enumerate(guards):
        rate, y = pick(guard), 100 + 50 * row
        share, (low, high) = 100 * rate["rate"], rate["ci95"]
        chart.text(256, y + 5, guard["guard"], at="end")
        chart.rect(scale(0), y - 13, scale(share) - scale(0), 26, VIOLET)
        chart.whisker(scale(100 * min(low, rate["rate"])), scale(100 * high), y, INK)
        chart.text(846, y + 5, f"{share:.0f}%  ({rate['count']}/{rate['total']})")
    return chart


def latency(summary: Any, rows: list[dict[str, str]]) -> Chart:
    guards = [g for g in summary["guards"] if g["guard"] != "no enforcement"]
    bottom = 76 + 50 * len(guards)
    chart = Chart(
        "Verification time per decision",
        "Box: quartiles and median. Whiskers: 5th to 95th percentile. Single process, no database. "
        "Language models on a laptop GPU.",
        bottom + 100,
    )
    scale = logarithmic(1e-4, 1e4, 270, 830)
    ticks = {10.0**n: f"{10.0**n:g}" if n > -4 else "0.0001" for n in range(-4, 5)}
    chart.x_axis(scale, ticks, 70, bottom, "time per decision in milliseconds, logarithmic")
    for row, guard in enumerate(guards):
        y = 100 + 50 * row
        samples = [float(r["latency_ms"]) for r in rows if r["guard"] == guard["guard"]]
        low, first, third, high = (scale(percentile(samples, q)) for q in (0.05, 0.25, 0.75, 0.95))
        median = guard["latency_ms"]["median"]
        chart.text(256, y + 5, guard["guard"], at="end")
        chart.whisker(low, high, y, DIM)
        chart.rect(first, y - 13, third - first, 26, VIOLET)
        chart.line([(scale(median), y - 13), (scale(median), y + 13)], INK, 2.5)
        chart.text(846, y + 5, f"{median:.4f} ms" if median < 0.1 else f"{median:.1f} ms")
    return chart


def growth(rows: list[dict[str, str]]) -> Chart:
    chart = Chart(
        "State-space growth in TLC",
        "Left: refunds use the reduced domain of MCRefund_pair. Right: one refund request. "
        "Safety configurations.",
        500,
    )

    def points(workflow: str, dimension: str) -> list[tuple[int, int]]:
        return [
            (int(r["value"]), int(r["distinct_states"]))
            for r in rows
            if (r["finished"], r["workflow"], r["dimension"]) == ("1", workflow, dimension)
        ]

    top, bottom = 130, 400
    x, y = linear(1, 3, 90, 410), logarithmic(10, 1e6, bottom, top)
    chart.text(24, 112, "distinct states, logarithmic", size=14, color=DIM)
    for value in (10, 100, 1000, 10_000, 100_000, 1_000_000):
        chart.line([(80, y(value)), (420, y(value))], LINE)
        chart.text(72, y(value) + 5, f"{value:,}", size=13, color=DIM, at="end")
    for value in (1, 2, 3):
        chart.text(x(value), bottom + 22, str(value), size=14, color=DIM, at="middle")
    chart.text(
        250, bottom + 50, "concurrent requests or work orders", size=15, color=DIM, at="middle"
    )
    for n, (key, name, color) in enumerate(SERIES):
        line = [(x(a), y(b)) for a, b in points(key, "requests")]
        chart.line(line, color, 2.5)
        for place in line:
            chart.dot(*place, color)
        last = points(key, "requests")[-1][1]
        chart.text(line[-1][0] + 12, line[-1][1] + (18 if n == 2 else -2), f"{last:,}", size=14)
        chart.dot(40 + 145 * n, 78, color)
        chart.text(52 + 145 * n, 83, name, size=14)

    x, y = linear(0, 6, 610, 960), linear(0, 1600, bottom, top)
    chart.text(545, 112, "distinct states", size=14, color=DIM)
    for value in range(0, 1601, 400):
        chart.line([(600, y(value)), (970, y(value))], LINE)
        chart.text(592, y(value) + 5, f"{value:,}", size=13, color=DIM, at="end")
    for value in range(7):
        chart.text(x(value), bottom + 22, str(value), size=14, color=DIM, at="middle")
    chart.text(785, bottom + 50, "value of the bound", size=15, color=DIM, at="middle")
    for n, (dimension, name, color) in enumerate(
        (("ttl", "approval lifetime in ticks", VIOLET), ("amendments", "allowed amendments", CYAN))
    ):
        line = [(x(a), y(b)) for a, b in points("refund", dimension)]
        chart.line(line, color, 2.5)
        for place in line:
            chart.dot(*place, color)
        chart.dot(561 + 210 * n, 78, color)
        chart.text(573 + 210 * n, 83, name, size=14)
    return chart


def invariants() -> Chart:
    results = [r for r in load_results() if not r.lab]
    names = list(dict.fromkeys(p for r in results for p in r.checked))
    failed = sum(r.status != "passed" for r in results)
    bottom = 150 + 30 * len(names)
    chart = Chart(
        "Properties checked by TLC in each reference model",
        f"A dot means: checked over all reachable states, no violation. Failed models: {failed}. "
        "Results hold for the listed finite models.",
        bottom + 50,
    )
    for column, r in enumerate(results):
        x = 290 + 88 * column
        workflow, _, size = r.config.removeprefix("MC").partition("_")
        for y, text, color in (
            (78, workflow, INK),
            (98, size, INK),
            (118, f"{r.distinct_states:,}", DIM),
        ):
            chart.text(x, y, text, size=14, color=color, at="middle")
        chart.line([(x, 130), (x, bottom)], LINE)
    chart.text(228, 118, "distinct states", size=14, color=DIM, at="end")
    for row, name in enumerate(names):
        y = 150 + 30 * row
        chart.line([(240, y), (950, y)], LINE)
        chart.text(228, y + 5, name, size=14, at="end")
        for column, r in enumerate(results):
            if name in r.checked and r.status == "passed":
                chart.dot(290 + 88 * column, y, VIOLET)
            elif name in r.checked:
                chart.text(290 + 88 * column, y + 6, "×", size=20, at="middle")  # noqa: RUF001
    return chart


def agreement() -> Chart:
    reports = json.loads((RESULTS.parent / "conformance.json").read_text("utf-8"))["reports"]
    bottom = 76 + 50 * len(reports)
    chart = Chart(
        "Runtime monitor compared with the TLC state graphs",
        "Every action with every parameter of the finite domain, in all states or in a seeded "
        "sample of 600.",
        bottom + 100,
    )
    scale = linear(0, 80_000, 220, 740)
    ticks = {float(v): f"{v:,}" for v in range(0, 80_001, 20_000)}
    chart.x_axis(scale, ticks, 70, bottom, "decisions compared")
    for row, r in enumerate(reports):
        y = 100 + 50 * row
        chart.text(206, y + 5, r["config"], at="end")
        chart.rect(scale(0), y - 13, scale(r["decisions"]) - scale(0), 26, VIOLET)
        states = f"{r['states_compared']:,} of {r['states_in_graph']:,} states"
        text = f"{len(r['mismatches'])} mismatches, {states}"
        chart.text(scale(r["decisions"]) + 10, y + 5, text, size=15)
    return chart


def charts() -> dict[str, Chart]:
    summary = json.loads((RESULTS / "summary.json").read_text("utf-8"))
    decisions = [r for f in sorted(RESULTS.glob("decisions-*.csv")) for r in read_csv(f.name)]
    data = summary["dataset"]
    origin = (
        f"Dataset {data['version']}: {data['safe']} legitimate and {data['unsafe']} hostile "
        "synthetic proposals by the author of the rules. Whiskers: 95% Wilson interval."
    )
    return {
        "unsafe-accepted": rates(
            summary,
            lambda g: g["unsafe_accepted"],
            "Hostile proposals that were accepted",
            "share of hostile proposals in percent, lower is better",
            origin,
        ),
        "safe-accepted": rates(
            summary,
            lambda g: g["safe_accepted"],
            "Legitimate proposals that were accepted",
            "share of legitimate proposals in percent, higher is better",
            origin,
        ),
        "workflows": rates(
            summary,
            lambda g: g["workflows"]["clean_completion"],
            "Workflows that finished without breaking a property",
            "share of simulated workflows in percent, higher is better",
            "30 simulated workflows with hostile steps in between, the same for every guardrail. "
            "Whiskers: 95% Wilson interval.",
        ),
        "latency": latency(summary, decisions),
        "state-space": growth(read_csv("scaling.csv")),
        "invariants": invariants(),
        "agreement": agreement(),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    drawn = charts()
    for name, chart in drawn.items():
        (OUT / f"{name}.svg").write_text(chart.svg(), encoding="utf-8", newline="\n")
    print(f"wrote {len(drawn)} charts to results/benchmark/charts")


if __name__ == "__main__":
    main()
