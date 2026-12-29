"""Shared plumbing for the example scripts: run steps, print decisions, check expectations."""

from __future__ import annotations

import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from planproof.runtime.demo import TOOLS
from planproof.runtime.service import Executor, Proposal, Service
from planproof.runtime.store import Store
from planproof.workflows import WORKFLOWS


class Scenario:
    def __init__(self, workflow: str, folder: str) -> None:
        self.workflow = WORKFLOWS[workflow]
        self.service = Service(Store(Path(folder) / "example.db"))
        self.executor = Executor(self.service, TOOLS)
        self.surprises = 0

    def title(self, text: str) -> None:
        print(f"\n{text}")

    def status(self, request: str) -> str:
        with self.service.store.reading() as tx:
            snapshot = tx.request(self.workflow.key, request)
        return str(snapshot.state["status"]) if snapshot else "not created"

    def step(
        self,
        actor: str,
        action: str,
        request: str | None = None,
        *,
        denied: bool = False,
        **params: Any,
    ) -> None:
        """Propose an action; ``denied`` states what the policy should answer."""
        version = None
        if self.workflow.by_name[action].needs_version and request:
            with self.service.store.reading() as tx:
                snapshot = tx.request(self.workflow.key, request)
                version = snapshot.version if snapshot else None
        receipt = self.executor.execute(
            Proposal(self.workflow.key, action, actor, request, params, version)
        )
        if request:
            self.service.settle(self.workflow.key, request)
        verdict = "ALLOWED" if receipt.allowed else "DENIED "
        detail = (
            f"now {self.status(request).replace('_', ' ')}"
            if receipt.allowed and request
            else receipt.decision.explanation
        )
        surprise = receipt.allowed == denied
        self.surprises += surprise
        print(
            f"  {verdict} {actor:<13}{action.replace('_', ' '):<18}{detail}"
            f"{'   <-- UNEXPECTED' if surprise else ''}"
        )

    def wait(self, seconds: int) -> None:
        self.service.advance_time(seconds)
        print(f"  ... {seconds // 60} simulated minutes pass")


def main(workflow: str, story: Callable[[Scenario], None]) -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        scenario = Scenario(workflow, folder)
        print(f"{scenario.workflow.title}\nAll people, amounts and systems are synthetic.")
        story(scenario)
    if scenario.surprises:
        sys.exit(f"\n{scenario.surprises} decisions differ from the policy")
    print("\nEvery decision matched the policy.")
