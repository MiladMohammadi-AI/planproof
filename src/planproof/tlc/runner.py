"""Run TLC on a configuration and turn its output into a structured record."""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from planproof.paths import project_root
from planproof.registry import ModelConfig, load_registry
from planproof.tlc.toolchain import find_java, find_tla

PASSED = "passed"  #: TLC explored everything and found no error
VIOLATED = "violated"  #: TLC found a counterexample
ERROR = "error"  #: TLC did not finish; nothing was established


@dataclass
class TlcResult:
    workflow: str
    config: str
    lab: bool
    status: str
    expected_violation: str | None
    violated_property: str | None
    as_expected: bool
    checked: list[str]
    constants: list[str]
    specification: str
    deadlock_checked: bool
    states_generated: int | None
    distinct_states: int | None
    states_left: int | None
    depth: int | None
    duration_seconds: float
    tlc_version: str
    workers: int
    trace: list[dict[str, Any]] = field(default_factory=list)
    loop: str | None = None  #: how a liveness counterexample continues forever
    message: str = ""


def _number(pattern: str, text: str) -> int | None:
    found = re.findall(pattern, text)
    return int(found[-1].replace(",", "")) if found else None


def read_trace(path: Path) -> list[dict[str, Any]]:
    """Flatten TLC's JSON counterexample into steps: action, parameters, state."""
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))["counterexample"]
    steps: list[dict[str, Any]] = []
    for before, action, after in data["action"]:
        if not steps:
            steps.append({"action": "Init", "parameters": {}, "state": before[1]})
        # TLC repeats the previous action for the final step of a behaviour that stands still.
        moved = before[1] != after[1]
        steps.append(
            {
                "action": action["name"] if moved else "Stuttering",
                "parameters": action.get("context", {}) if moved else {},
                "state": after[1],
            }
        )
    if not steps and data.get("state"):
        steps.append({"action": "Init", "parameters": {}, "state": data["state"][0][1]})
    return steps


def run(
    config: ModelConfig, *, workers: int = 4, graph: Path | None = None, timeout: int = 600
) -> tuple[TlcResult, str]:
    """Return the structured result and the raw log.

    Laboratory runs use one worker, so breadth-first search yields a shortest trace
    and the same trace every time.
    """
    if config.is_lab or graph is not None:
        workers = 1
    sections = config.sections()
    with tempfile.TemporaryDirectory(prefix="planproof-tlc-") as scratch:
        trace_file = Path(scratch) / "trace.json"
        library = project_root() / "specs" / config.workflow
        command = [
            str(find_java()),
            "-Xmx1g",
            "-XX:+UseParallelGC",
            f"-DTLA-Library={library}",
            "-cp",
            str(find_tla()),
            "tlc2.TLC",
            *("-workers", str(workers)),
            *("-metadir", str(Path(scratch) / "states")),
            "-noGenerateSpecTE",
            *("-fp", "0"),  # a fixed fingerprint function, so state identifiers are stable
            *("-dumpTrace", "json", str(trace_file)),
            *("-config", config.file.name),
        ]
        if graph is not None:
            command += ["-dump", "dot,actionlabels", str(graph.resolve())]
        command.append(config.module.name)
        started = time.perf_counter()
        try:
            process = subprocess.run(  # noqa: S603 - fixed command, no shell
                command,
                cwd=config.file.parent,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
            log, code = process.stdout + process.stderr, process.returncode
        except subprocess.TimeoutExpired:
            log, code = f"TLC did not finish within {timeout} s.", -1
        elapsed = time.perf_counter() - started
        steps = read_trace(trace_file)
    violated = re.search(
        r"(?:Invariant|Temporal property|Action property|property) (\w+) (?:is|was) violated", log
    )
    if code == 0 and "No error has been found" in log:
        status = PASSED
    elif violated or "Deadlock reached" in log:
        status = VIOLATED
    else:
        status = ERROR
    name = violated[1] if violated else ("Deadlock" if status == VIOLATED else None)
    version = re.search(r"TLC2 Version ([^\n]+)", log)
    back = re.search(r"Back to state (\d+)", log)
    loop = "stuttering" if re.search(r"State \d+: Stuttering", log) else None
    if back:
        loop = f"back to state {back[1]}"
    expected = config.expected_violation
    result = TlcResult(
        workflow=config.workflow,
        config=config.name,
        lab=config.is_lab,
        status=status,
        expected_violation=expected,
        violated_property=name,
        as_expected=status != ERROR and name == expected,
        checked=config.checked_properties(),
        constants=sections.get("CONSTANTS", []),
        specification=" ".join(sections.get("SPECIFICATION", [])),
        deadlock_checked=sections.get("CHECK_DEADLOCK") == ["TRUE"],
        states_generated=_number(r"\n([\d,]+) states generated", log),
        distinct_states=_number(r"\n[\d,]+ states generated, ([\d,]+) distinct", log),
        states_left=_number(
            r"\n[^\n]*distinct states found, ([\d,]+) states left on queue\.\n", log
        ),
        depth=_number(r"depth of the complete state graph search is ([\d,]+)", log),
        duration_seconds=round(elapsed, 3),
        tlc_version=version[1].strip() if version else "unknown",
        workers=workers,
        trace=steps,
        loop=loop,
        message="" if status != ERROR else log[-2000:],
    )
    return result, log


def results_dir() -> Path:
    return project_root() / "results" / "tlc"


def _portable(log: str) -> str:
    """Keep local paths and process details out of the saved logs."""
    root = str(project_root())
    for spelling in (root, root.replace("\\", "/")):
        log = log.replace(spelling, ".")
    scratch = re.escape(tempfile.gettempdir()).replace(r"\\", r"[\\/]+")
    log = re.sub(rf"(?:file:/*)?{scratch}[\\/]+", "<tmp>/", log, flags=re.IGNORECASE)
    log = re.sub(r" \[pid: \d+\]", "", log)
    return re.sub(r"jar:file:[^\s)]*tla2tools\.jar", "tla2tools.jar", log)


def save(result: TlcResult, log: str) -> Path:
    folder = results_dir() / ("lab" if result.lab else "models")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{result.config}.json"
    target.write_text(json.dumps(asdict(result), indent=1) + "\n", encoding="utf-8", newline="\n")
    (folder / f"{result.config}.log").write_text(_portable(log), encoding="utf-8", newline="\n")
    return target


def run_many(configs: list[ModelConfig], *, parallel: int = 3) -> list[TlcResult]:
    """Run configurations side by side and save every result, good or bad."""

    def one(config: ModelConfig) -> TlcResult:
        result, log = run(config)
        save(result, log)
        return result

    with ThreadPoolExecutor(max_workers=parallel) as pool:
        return list(pool.map(one, configs))


def load_results() -> list[TlcResult]:
    """Read saved results, in registry order."""
    registry = load_registry()
    found = []
    for config in registry.configs() + registry.lab_configs():
        folder = results_dir() / ("lab" if config.is_lab else "models")
        file = folder / f"{config.name}.json"
        if file.is_file():
            found.append(TlcResult(**json.loads(file.read_text(encoding="utf-8"))))
    return found
