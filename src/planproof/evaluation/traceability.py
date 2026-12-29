"""Build the model-to-code matrix from the sources instead of maintaining it by hand.

Every column is looked up: the TLA+ line from the module, the Z3 invariant from the
workflow definition, the protecting guards from the ablation, the tests from their
``property`` markers and the evidence from saved results.
"""

from __future__ import annotations

import ast
import inspect
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from planproof.engine.definition import Workflow
from planproof.paths import project_root
from planproof.registry import Specification, load_registry
from planproof.tlc.runner import PASSED, load_results
from planproof.workflows import WORKFLOWS


@dataclass
class Row:
    workflow: str
    property: str
    kind: str
    description: str
    tla: str
    model_checks: list[str]
    invariants: list[str]
    python: str
    guards: list[str]
    tests: list[str]
    lab: list[str]
    enforced_at_runtime: bool
    notes: str = field(default="")


def _tla_location(specification: Specification, name: str) -> str:
    text = specification.module.read_text(encoding="utf-8").splitlines()
    for number, line in enumerate(text, 1):
        if re.match(rf"{name}\s*==", line):
            return f"{specification.module.relative_to(project_root()).as_posix()}#L{number}"
    raise LookupError(f"{name} is not defined in {specification.module.name}")


def _tests() -> dict[str, list[str]]:
    """Map each ``@pytest.mark.property`` name to the tests that carry it."""
    found: dict[str, list[str]] = {}
    for file in sorted((project_root() / "tests").glob("test_*.py")):
        for node in ast.parse(file.read_text(encoding="utf-8")).body:
            if not isinstance(node, ast.FunctionDef):
                continue
            for mark in node.decorator_list:
                if isinstance(mark, ast.Call) and ast.unparse(mark.func) == "pytest.mark.property":
                    for name in mark.args:
                        key = str(ast.literal_eval(name))
                        found.setdefault(key, []).append(f"tests/{file.name}::{node.name}")
    return found


def _python_location(workflow: Workflow, tla: str) -> str:
    for invariant in workflow.invariants:
        if invariant.tla == tla:
            line = inspect.getsourcelines(invariant.formula)[1]
            return f"src/planproof/workflows/{workflow.key}.py#L{line}"
    return ""


def build_matrix() -> list[Row]:
    registry = load_registry()
    results = {r.config: r for r in load_results()}
    tests = _tests()
    proofs_file = project_root() / "results" / "proofs.json"
    ablations: list[dict[str, Any]] = json.loads(proofs_file.read_text("utf-8"))["ablations"]
    rows = []
    for key, specification in registry.specifications.items():
        workflow = WORKFLOWS[key]
        for prop in specification.properties:
            invariants = [i.name for i in workflow.invariants if i.tla == prop.name]
            targets = {"edges"} if prop.name == "ValidTransitions" else set(invariants)
            guards = sorted(
                f"{a['action']}.{a['guard']}"
                for a in ablations
                if a["workflow"] == key and targets & set(a["broken"])
            )
            notes = ""
            if prop.kind == "liveness":
                notes = "Model only. The runtime can block actions but cannot force progress."
            elif prop.kind == "typing":
                notes = "At runtime Schema.validate rejects values outside their domain."
            elif prop.name == "ValidTransitions":
                notes = "Proved per action as the obligation edges(action)."
            elif not guards:
                notes = "Several guards cover this; no single one is necessary."
            rows.append(
                Row(
                    workflow=key,
                    property=prop.name,
                    kind=prop.kind,
                    description=prop.description,
                    tla=_tla_location(specification, prop.name),
                    model_checks=[
                        c.name
                        for c in specification.configs
                        if prop.name in c.checked_properties()
                        and c.name in results
                        and results[c.name].status == PASSED
                    ],
                    invariants=invariants,
                    python=_python_location(workflow, prop.name),
                    guards=guards,
                    tests=tests.get(f"{key}.{prop.name}", []),
                    lab=[
                        case.config.name
                        for case in registry.lab
                        if case.config.workflow == key
                        and case.config.expected_violation == prop.name
                    ],
                    enforced_at_runtime=prop.kind != "liveness",
                    notes=notes,
                )
            )
    return rows


def _link(target: str) -> str:
    path, _, line = target.partition("#L")
    return f"[{Path(path).name}:{line}](../{target})" if target else "-"


def write_matrix() -> int:
    rows = build_matrix()
    root = project_root()
    (root / "results" / "traceability.json").write_text(
        json.dumps([asdict(r) for r in rows], indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    lines = [
        "# Model-to-code traceability",
        "",
        "Generated by `planproof trace-matrix` from the specifications, the workflow",
        "definitions, the guard ablation, the test markers and the saved TLC results.",
        "Do not edit by hand.",
        "",
        "**Protecting guards** are those whose removal makes the proof of the property fail",
        "(`planproof prove`). A guard that is missing from this table is redundant for these",
        "properties, or it serves a rule that no property expresses.",
        "",
    ]
    for key, workflow in WORKFLOWS.items():
        lines += [
            f"## {workflow.title}",
            "",
            "| Property | Kind | TLA+ | Passed in | Z3 invariant | Python | Protecting guards "
            "| Tests | Faulty models |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for r in (r for r in rows if r.workflow == key):
            cells = [
                f"`{r.property}`",
                r.kind,
                _link(r.tla),
                "<br>".join(r.model_checks) or "-",
                "<br>".join(f"`{i}`" for i in r.invariants) or "-",
                _link(r.python),
                "<br>".join(f"`{g}`" for g in r.guards) or r.notes,
                "<br>".join(f"[{t.split('::')[1]}](../{t.split('::')[0]})" for t in r.tests) or "-",
                "<br>".join(r.lab) or "-",
            ]
            lines.append("| " + " | ".join(cells) + " |")
        lines.append("")
    lines += [
        "## Notes",
        "",
        "- Liveness properties hold for the model under its fairness assumptions. The runtime",
        "  monitor can refuse an action, but it cannot force anybody to act.",
        "- `ValidTransitions` is proved per action as the obligation `edges(action)`.",
        "- `TypeOK` corresponds to `Schema.validate`, which rejects incomplete or ill-typed state.",
        "",
    ]
    (root / "docs" / "TRACEABILITY.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    untested = [f"{r.workflow}.{r.property}" for r in rows if r.kind != "liveness" and not r.tests]
    print(f"{len(rows)} properties traced, without a test: {untested or 'none'}")
    return 1 if untested else 0
