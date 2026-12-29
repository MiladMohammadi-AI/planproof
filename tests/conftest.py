from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from hypothesis import settings

from planproof.engine.monitor import Monitor
from planproof.runtime.demo import TOOLS
from planproof.runtime.service import Executor, Proposal, Receipt, Service
from planproof.runtime.store import Store
from planproof.workflows import WORKFLOWS

# Timing depends on the machine and says nothing about correctness.
settings.register_profile("planproof", deadline=None)
settings.load_profile("planproof")


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers", "property(*names): the formal properties that a test exercises"
    )


class FakeClock:
    def __init__(self) -> None:
        self.now = 1_000_000.0

    def __call__(self) -> float:
        return self.now


class Driver:
    """Short notation for driving one workflow through the service."""

    def __init__(self, service: Service, clock: FakeClock, workflow: str) -> None:
        self.service = service
        self.clock = clock
        self.workflow = workflow
        self.executor = Executor(service, TOOLS)

    def state(self, request: str) -> dict[str, Any]:
        with self.service.store.reading() as tx:
            snapshot = tx.request(self.workflow, request)
            assert snapshot is not None
            return {**snapshot.state, **tx.shared(self.workflow), "version": snapshot.version}

    def do(self, action: str, actor: str, request: str | None = "r1", **params: Any) -> Receipt:
        """Propose with the current version, then let the engine take its steps."""
        version = None
        if WORKFLOWS[self.workflow].by_name[action].needs_version and request:
            version = self.state(request)["version"]
        receipt = self.executor.execute(
            Proposal(self.workflow, action, actor, request, params, version)
        )
        if request:
            self.service.settle(self.workflow, request)
        return receipt

    def must(self, action: str, actor: str, request: str | None = "r1", **params: Any) -> Receipt:
        receipt = self.do(action, actor, request, **params)
        assert receipt.allowed, receipt.decision.explanation
        return receipt

    def denied(
        self, guard: str, action: str, actor: str, request: str | None = "r1", **params: Any
    ) -> None:
        receipt = self.do(action, actor, request, **params)
        assert not receipt.allowed
        assert guard in receipt.decision.violated


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def service(tmp_path: Path, clock: FakeClock) -> Service:
    return Service(Store(tmp_path / "test.db", clock), timeout_ms=10_000)


@pytest.fixture
def drive(service: Service, clock: FakeClock) -> Callable[[str], Driver]:
    return lambda workflow: Driver(service, clock, workflow)


@pytest.fixture(scope="session")
def monitors() -> dict[str, Monitor]:
    return {k: Monitor(w, timeout_ms=10_000) for k, w in WORKFLOWS.items()}
