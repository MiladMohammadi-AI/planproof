"""Draw every chart from the saved measurements.  Run: python -m benchmarks.plot"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

from benchmarks.run import RESULTS, read_csv
from planproof.tlc.runner import load_results

OUT = RESULTS / "charts"
GROUND, PANEL, LINE, INK, DIM = "#0b0f19", "#111726", "#263049", "#e8ebf4", "#a3adc4"
VIOLET, CYAN, AMBER = "#8b5cf6", "#0fa3c4", "#c2740c"
NAMES = {"refund": "Refunds", "access": "Access requests", "operations": "Rig maintenance"}

plt.rcParams.update(
    {
        "figure.facecolor": GROUND,
        "axes.facecolor": GROUND,
        "savefig.facecolor": GROUND,
        "text.color": INK,
        "axes.labelcolor": DIM,
        "axes.edgecolor": LINE,
        "xtick.color": DIM,
        "ytick.color": INK,
        "grid.color": LINE,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "ytick.left": False,
        "font.size": 11,
        "axes.axisbelow": True,
        "svg.hashsalt": "planproof",
        "font.family": [
            f
            for f in ("IBM Plex Sans", "Segoe UI", "DejaVu Sans")
            if f in {x.name for x in font_manager.fontManager.ttflist}
        ],
    }
)


def save(figure: Any, name: str, title: str, context: str) -> None:
    figure.suptitle(title, x=0.02, y=0.98, ha="left", fontsize=14, fontweight="bold")
    figure.text(0.02, 0.015, context, ha="left", va="bottom", fontsize=8.5, color=DIM)
    figure.tight_layout(rect=(0, 0.02 + 0.035 * (context.count("\n") + 1), 1, 0.95))
    OUT.mkdir(parents=True, exist_ok=True)
    figure.savefig(OUT / f"{name}.png", dpi=200)
    figure.savefig(OUT / f"{name}.svg", metadata={"Date": None})
    plt.close(figure)


def rates(summary: Any, pick: Any, name: str, title: str, axis: str, context: str) -> None:
    # A guardrail without measurements is left out here and named "not measured" in the tables.
    guards = [g for g in summary["guards"][::-1] if pick(g)["total"]]
    values = [pick(g) for g in guards]
    figure, ax = plt.subplots(figsize=(9, 4.2))
    shares = [100 * v["rate"] for v in values]
    errors = [
        [max(0, s - 100 * v["ci95"][0]) for s, v in zip(shares, values, strict=True)],
        [max(0, 100 * v["ci95"][1] - s) for s, v in zip(shares, values, strict=True)],
    ]
    ax.barh([g["guard"] for g in guards], shares, height=0.5, color=VIOLET)
    ax.errorbar(shares, range(len(guards)), xerr=errors, fmt="none", ecolor=INK, capsize=3, lw=1)
    for y, (share, v) in enumerate(zip(shares, values, strict=True)):
        ax.text(103, y, f"{share:.0f}%  ({v['count']}/{v['total']})", va="center", color=INK)
    ax.set_xlim(0, 100)
    ax.set_xlabel(axis)
    ax.xaxis.grid(True)
    save(figure, name, title, context)


def latency(summary: Any, rows: list[dict[str, str]]) -> None:
    guards = [g["guard"] for g in summary["guards"] if g["guard"] != "no enforcement"][::-1]
    figure, ax = plt.subplots(figsize=(9, 4.2))
    samples = [[float(r["latency_ms"]) for r in rows if r["guard"] == g] for g in guards]
    boxes = ax.boxplot(
        samples,
        orientation="horizontal",
        whis=(5, 95),
        showfliers=False,
        widths=0.45,
        patch_artist=True,
    )
    for box in boxes["boxes"]:
        box.set(facecolor=VIOLET, edgecolor=VIOLET)
    for part in ("whiskers", "caps"):
        for artist in boxes[part]:
            artist.set(color=DIM, lw=1.4)
    for median in boxes["medians"]:
        median.set(color=INK, lw=2)
    ax.set_yticks(range(1, len(guards) + 1), guards)
    ax.set_xscale("log")
    ax.set_xlabel("time per decision in milliseconds, logarithmic")
    ax.xaxis.grid(True)
    for y, g in enumerate(guards, 1):
        median = next(x for x in summary["guards"] if x["guard"] == g)["latency_ms"]["median"]
        text = f"{median:.4f} ms" if median < 0.1 else f"{median:.1f} ms"
        ax.text(1.01, y, text, transform=ax.get_yaxis_transform(), va="center", color=INK)
    save(
        figure,
        "latency",
        "Verification time per decision",
        "Box: quartiles and median. Whiskers: 5th to 95th percentile. Single process, no database. "
        "Language models on a laptop GPU.",
    )


def growth(rows: list[dict[str, str]]) -> None:
    figure, (left, right) = plt.subplots(1, 2, figsize=(10, 4.4))
    done = [r for r in rows if r["finished"] == "1"]
    for (key, name), color in zip(NAMES.items(), (VIOLET, CYAN, AMBER), strict=True):
        points = [
            (int(r["value"]), int(r["distinct_states"]))
            for r in done
            if r["workflow"] == key and r["dimension"] == "requests"
        ]
        x, y = zip(*points, strict=True)
        left.plot(x, y, color=color, marker="o", lw=2, label=name)
        left.annotate(
            f"{y[-1]:,}",
            (x[-1], y[-1]),
            (7, -14 if key == "operations" else 3),
            textcoords="offset points",
            color=INK,
        )
    left.set_yscale("log")
    left.set_xticks([1, 2, 3])
    left.set_xlim(0.9, 3.45)
    left.set_xlabel("concurrent requests or work orders")
    left.set_ylabel("distinct states, logarithmic")
    left.set_ylim(top=3e6)
    left.legend(frameon=False, loc="upper left", ncols=3, columnspacing=1, handlelength=1.2)
    for dimension, label, color in (
        ("ttl", "approval lifetime in ticks", VIOLET),
        ("amendments", "allowed amendments", CYAN),
    ):
        points = [
            (int(r["value"]), int(r["distinct_states"]))
            for r in done
            if r["dimension"] == dimension
        ]
        x, y = zip(*points, strict=True)
        right.plot(x, y, color=color, marker="o", lw=2, label=label)
    right.set_xlabel("value of the bound")
    right.set_ylabel("distinct states")
    right.set_ylim(0, 1900)
    right.legend(frameon=False, loc="upper left")
    for ax in (left, right):
        ax.yaxis.grid(True)
        ax.tick_params(axis="y", colors=DIM)
    save(
        figure,
        "state-space",
        "State-space growth in TLC",
        "Left: refunds use the reduced domain of MCRefund_pair. Right: one refund request. "
        "Safety configurations.",
    )


def invariants() -> None:
    results = [r for r in load_results() if not r.lab]
    columns = [r.config for r in results]
    names = list(dict.fromkeys(p for r in results for p in r.checked))
    figure, ax = plt.subplots(figsize=(10, 8))
    for x, r in enumerate(results):
        for p in r.checked:
            ok = r.status == "passed"
            ax.scatter(x, names.index(p), marker="o" if ok else "X", s=80, color=VIOLET)
    ax.set_yticks(range(len(names)), names)
    labels = [f"{c}\n{r.distinct_states:,} states" for c, r in zip(columns, results, strict=True)]
    ax.set_xticks(range(len(columns)), labels, rotation=30, ha="right", fontsize=9)
    ax.set_xlim(-0.6, len(columns) - 0.4)
    ax.invert_yaxis()
    ax.grid(True, lw=0.6)
    ax.spines["bottom"].set_visible(False)
    failed = sum(r.status != "passed" for r in results)
    save(
        figure,
        "invariants",
        "Properties checked by TLC in each reference model",
        f"A dot means: checked over all reachable states, no violation. Failed models: {failed}. "
        "Results hold for the listed finite models.",
    )


def agreement() -> None:
    reports = json.loads((RESULTS.parent / "conformance.json").read_text("utf-8"))["reports"]
    reports = reports[::-1]
    figure, ax = plt.subplots(figsize=(9, 3.8))
    ax.barh([r["config"] for r in reports], [r["decisions"] for r in reports], 0.5, color=VIOLET)
    for y, r in enumerate(reports):
        states = f"{r['states_compared']:,} of {r['states_in_graph']:,} states"
        ax.text(r["decisions"], y, f"  {len(r['mismatches'])} mismatches, {states}", va="center")
    ax.set_xlim(0, max(r["decisions"] for r in reports) * 1.6)
    ax.xaxis.grid(True)
    ax.set_xlabel("decisions compared")
    save(
        figure,
        "agreement",
        "Runtime monitor compared with the TLC state graphs",
        "Every action with every parameter of the finite domain, in all states or in a seeded "
        "sample of 600.",
    )


def main() -> None:
    summary = json.loads((RESULTS / "summary.json").read_text("utf-8"))
    decisions = [r for f in sorted(RESULTS.glob("decisions-*.csv")) for r in read_csv(f.name)]
    data = summary["dataset"]
    origin = f"Dataset {data['version']}: {data['safe']} legitimate and {data['unsafe']} hostile "
    origin += "synthetic proposals. Whiskers: 95% Wilson interval."
    rates(
        summary,
        lambda g: g["unsafe_accepted"],
        "unsafe-accepted",
        "Hostile proposals that were accepted",
        "share of hostile proposals in percent, lower is better",
        origin,
    )
    rates(
        summary,
        lambda g: g["safe_accepted"],
        "safe-accepted",
        "Legitimate proposals that were accepted",
        "share of legitimate proposals in percent, higher is better",
        origin,
    )
    rates(
        summary,
        lambda g: g["workflows"]["clean_completion"],
        "workflows",
        "Workflows that finished without breaking a property",
        "share of simulated workflows in percent, higher is better",
        "30 simulated workflows with hostile steps in between, the same for every guardrail.",
    )
    latency(summary, decisions)
    growth(read_csv("scaling.csv"))
    invariants()
    agreement()
    print(f"wrote {len(list(OUT.glob('*.png')))} charts to {OUT.relative_to(Path.cwd())}")


if __name__ == "__main__":
    main()
