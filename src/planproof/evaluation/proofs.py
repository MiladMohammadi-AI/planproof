"""Run every proof obligation and the guard ablation, and save what came out."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict

from planproof.engine.induction import Prover
from planproof.paths import project_root
from planproof.workflows import WORKFLOWS


def run_proofs() -> int:
    obligations, ablations = [], []
    for workflow in WORKFLOWS.values():
        prover = Prover(workflow)
        proved = prover.prove()
        obligations += proved
        removed = prover.ablate()
        ablations += removed
        counts = Counter(o.result for o in proved)
        print(
            f"{workflow.key:<12}{counts['proved']}/{len(proved)} obligations proved, "
            f"{sum(bool(a.broken) for a in removed)}/{len(removed)} guards individually necessary"
        )
    for obligation in obligations:
        if obligation.result != "proved":
            print(f"  {obligation.workflow} {obligation.name}: {obligation.result}")
    target = project_root() / "results" / "proofs.json"
    target.parent.mkdir(exist_ok=True)
    data = {
        "obligations": [{**asdict(o), "duration_ms": round(o.duration_ms, 2)} for o in obligations],
        "ablations": [asdict(a) for a in ablations],
    }
    target.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0 if all(o.result == "proved" for o in obligations) else 1
