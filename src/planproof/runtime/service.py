"""The enforcement point: the only code that changes workflow state."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any

from planproof.engine.definition import Action, Scope, Workflow
from planproof.engine.monitor import Decision, Monitor, Outcome, denied
from planproof.engine.schema import NOBODY, State
from planproof.runtime.store import Snapshot, Store, Transaction
from planproof.workflows import WORKFLOWS
from planproof.workflows.access import PERMISSIONS

ENGINE = "engine"  #: the actor name of system steps; no principal can have it


@dataclass(frozen=True)
class Proposal:
    """What an agent or a person asks for.  Nothing in here is trusted."""

    workflow: str
    action: str
    actor: str
    request: str | None = None
    params: dict[str, Any] | None = None
    expected_version: int | None = None
    idempotency_key: str | None = None

    def fingerprint(self) -> str:
        body = {k: v for k, v in asdict(self).items() if k != "idempotency_key"}
        return hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()


@dataclass(frozen=True)
class Receipt:
    """The recorded answer to a proposal."""

    seq: int
    decision: Decision
    before: State | None
    after: State | None
    version: int | None
    replayed: bool = False

    @property
    def allowed(self) -> bool:
        return self.decision.allowed


def encode(decision: Decision) -> dict[str, Any]:
    body = asdict(decision)
    body["outcome"] = decision.outcome.value
    body["violated"] = list(decision.violated)
    del body["next_state"]
    return body


def _derive(workflow: Workflow, action: Action, params: dict[str, Any]) -> dict[str, Any]:
    """Add facts that callers must not supply themselves."""
    if workflow.key == "access" and "restricted" in {f.name for f in action.params}:
        permission = params.get("permission")
        if "restricted" in params or permission not in PERMISSIONS:
            return {**params, "restricted": None}  # malformed: the schema rejects it
        return {**params, "restricted": PERMISSIONS[permission]}
    return params


class Service:
    def __init__(self, store: Store, timeout_ms: int = 1000) -> None:
        self.store = store
        self.monitors = {k: Monitor(w, timeout_ms) for k, w in WORKFLOWS.items()}
        for workflow in WORKFLOWS.values():
            store.register(workflow)

    # --- Proposals from outside -----------------------------------------------------

    def propose(self, proposal: Proposal) -> Receipt:
        """Verify one proposal and, only if it is allowed, apply it.

        Reading, deciding, writing and logging share one transaction.  If anything
        raises, the transaction rolls back and nothing has happened.
        """
        workflow = WORKFLOWS[proposal.workflow]
        with self.store.transaction() as tx:
            if proposal.idempotency_key is not None:
                earlier = self._replay(tx, proposal)
                if earlier is not None:
                    return earlier
            receipt = self._handle(tx, workflow, proposal, system=False)
            if proposal.idempotency_key is not None and receipt.allowed:
                # Denials are not stored: the same proposal may be valid later.
                self._remember(tx, proposal, receipt)
            return receipt

    def _replay(self, tx: Transaction, proposal: Proposal) -> Receipt | None:
        row = tx.db.execute(
            "SELECT * FROM idempotency WHERE workflow = ? AND key = ?",
            (proposal.workflow, proposal.idempotency_key),
        ).fetchone()
        if row is None:
            return None
        if row["fingerprint"] != proposal.fingerprint():
            decision = denied(
                proposal.action,
                Outcome.KEY_REUSED,
                "This idempotency key was already used for a different proposal.",
            )
            return self._record(tx, proposal, decision, None, None, None)
        saved = json.loads(row["result"])
        decision = Decision(
            True, Outcome.ALLOWED, proposal.action, "Already done; the first result is returned."
        )
        return Receipt(
            saved["seq"], decision, saved["before"], saved["after"], saved["version"], True
        )

    def _remember(self, tx: Transaction, proposal: Proposal, receipt: Receipt) -> None:
        body = {
            "seq": receipt.seq,
            "before": receipt.before,
            "after": receipt.after,
            "version": receipt.version,
        }
        tx.db.execute(
            "INSERT INTO idempotency VALUES (?, ?, ?, ?)",
            (
                proposal.workflow,
                proposal.idempotency_key,
                proposal.fingerprint(),
                json.dumps(body),
            ),
        )

    # --- One decision inside a transaction --------------------------------------------

    def _load(
        self, tx: Transaction, workflow: Workflow, action: Action | None, request: str | None
    ) -> tuple[Snapshot | None, State | None, str]:
        """Return the stored request, the state to verify, and an error text."""
        shared = tx.shared(workflow.key)
        if action is not None and action.scope is Scope.SHARED:
            return None, shared, ""
        if not request or request == NOBODY:
            return None, None, "The proposal names no request."
        snapshot = tx.request(workflow.key, request)
        if snapshot is not None:
            return snapshot, {**snapshot.state, **shared}, ""
        if action is not None and action.name == workflow.create:
            return None, {**workflow.instance.defaults(), "id": request, **shared}, ""
        return None, None, f"There is no request {request!r}."

    def _handle(
        self, tx: Transaction, workflow: Workflow, proposal: Proposal, *, system: bool
    ) -> Receipt:
        action = workflow.by_name.get(proposal.action)
        role = "system" if system else tx.role(workflow.key, proposal.actor)
        snapshot, state, problem = self._load(tx, workflow, action, proposal.request)

        def refuse(outcome: Outcome, text: str) -> Receipt:
            decision = denied(proposal.action, outcome, text)
            return self._record(tx, proposal, decision, state, None, None)

        if action is None:
            return refuse(Outcome.UNKNOWN_ACTION, "This action is not in the model.")
        if role is None:
            return refuse(Outcome.UNKNOWN_PRINCIPAL, f"{proposal.actor!r} is not registered.")
        if state is None:
            return refuse(Outcome.UNKNOWN_REQUEST, problem)
        if snapshot is not None:
            if action.needs_version and proposal.expected_version is None:
                return refuse(
                    Outcome.STALE_VERSION, "Name the version of the request that was reviewed."
                )
            if proposal.expected_version not in (None, snapshot.version):
                return refuse(
                    Outcome.STALE_VERSION,
                    f"The request changed: reviewed version {proposal.expected_version}, "
                    f"current version {snapshot.version}.",
                )
        params = {
            **_derive(workflow, action, dict(proposal.params or {})),
            "actor": proposal.actor,
            "role": role,
        }
        monitor = self.monitors[workflow.key]
        decision = monitor.decide(state, action.name, params, tx.config(workflow.key))
        version = snapshot.version if snapshot else None
        if decision.allowed:
            assert decision.next_state is not None
            if action.scope is Scope.SHARED:
                tx.write_shared(workflow, decision.next_state)
            else:
                version = tx.write(workflow, snapshot, decision.next_state)
        return self._record(tx, proposal, decision, state, decision.next_state, version)

    def _record(
        self,
        tx: Transaction,
        proposal: Proposal,
        decision: Decision,
        before: State | None,
        after: State | None,
        version: int | None,
    ) -> Receipt:
        seq = tx.log(
            {
                "workflow": proposal.workflow,
                "request": proposal.request,
                "action": proposal.action,
                "actor": proposal.actor,
                "params": proposal.params or {},
                "before": before,
                "after": after,
                "version": version,
                **encode(decision),
            }
        )
        return Receipt(seq, decision, before, after, version)

    # --- System steps -------------------------------------------------------------------

    def settle(self, workflow_key: str, request: str) -> list[Receipt]:
        """Let the engine take every step that needs no person: validate, expire, ..."""
        workflow = WORKFLOWS[workflow_key]
        automatic = [a for a in workflow.actions if a.system and a.name not in OUTCOMES]
        done: list[Receipt] = []
        with self.store.transaction() as tx:
            while True:
                snapshot, state, _ = self._load(tx, workflow, None, request)
                if snapshot is None or state is None:
                    return done
                params = {"actor": ENGINE, "role": "system"}
                config = tx.config(workflow_key)
                monitor = self.monitors[workflow_key]
                for action in automatic:
                    if monitor.decide(state, action.name, params, config).allowed:
                        proposal = Proposal(workflow_key, action.name, ENGINE, request)
                        done.append(self._handle(tx, workflow, proposal, system=True))
                        break
                else:
                    return done

    def settle_all(self) -> list[Receipt]:
        with self.store.reading() as tx:
            open_requests = [
                (key, str(s.state["id"]))
                for key, w in WORKFLOWS.items()
                for s in tx.requests(key)
                if s.state["status"] not in w.terminal
            ]
        return [r for key, request in open_requests for r in self.settle(key, request)]

    def report_outcome(self, workflow: str, request: str, action: str) -> Receipt:
        """Record what a simulated tool reported.  Only the executor calls this."""
        if action not in OUTCOMES:
            raise ValueError(f"{action!r} is not an outcome")
        with self.store.transaction() as tx:
            proposal = Proposal(workflow, action, ENGINE, request)
            return self._handle(tx, WORKFLOWS[workflow], proposal, system=True)

    def advance_time(self, seconds: float) -> list[Receipt]:
        with self.store.transaction() as tx:
            tx.advance_clock(seconds)
        return self.settle_all()

    # --- Questions without side effects -------------------------------------------------

    def preview(self, proposal: Proposal) -> Decision:
        """Answer "what would happen" without changing or logging anything."""
        workflow = WORKFLOWS[proposal.workflow]
        with self.store.reading() as tx:
            action = workflow.by_name.get(proposal.action)
            if action is None:
                return denied(proposal.action, Outcome.UNKNOWN_ACTION, "Not in the model.")
            role = "system" if action.system else tx.role(workflow.key, proposal.actor)
            if role is None:
                return denied(action.name, Outcome.UNKNOWN_PRINCIPAL, "Not registered.")
            _, state, problem = self._load(tx, workflow, action, proposal.request)
            if state is None:
                return denied(action.name, Outcome.UNKNOWN_REQUEST, problem)
            params = {
                **_derive(workflow, action, dict(proposal.params or {})),
                "actor": ENGINE if action.system else proposal.actor,
                "role": role,
            }
            config = tx.config(workflow.key)
        return self.monitors[workflow.key].decide(state, action.name, params, config)


#: System steps that depend on an external tool and are never taken automatically.
OUTCOMES = frozenset({"complete", "fail"})

Tool = Callable[[State], dict[str, Any]]


class Executor:
    """Connects allowed protected actions to simulated tools.

    A tool runs only after the transition that authorises it has been committed.  If the
    process dies between commit and tool, the request stays in its executing state: the
    effect happens at most once, never twice.
    """

    def __init__(self, service: Service, tools: dict[tuple[str, str], Tool]) -> None:
        self.service = service
        self.tools = tools

    def execute(self, proposal: Proposal) -> Receipt:
        receipt = self.service.propose(proposal)
        tool = self.tools.get((proposal.workflow, proposal.action))
        if not receipt.allowed or receipt.replayed or tool is None:
            return receipt
        assert receipt.after is not None
        try:
            effect = tool(receipt.after)
        except Exception as error:
            effect, succeeded = {"error": type(error).__name__}, False
        else:
            succeeded = True
        with self.service.store.transaction() as tx:
            tx.db.execute(
                "INSERT INTO effects VALUES (?, ?, ?, ?, ?)",
                (
                    proposal.workflow,
                    proposal.request or "",
                    proposal.action,
                    tx.now,
                    json.dumps({"succeeded": succeeded, **effect}),
                ),
            )
        if proposal.workflow == "refund" and proposal.request:
            self.service.report_outcome(
                "refund", proposal.request, "complete" if succeeded else "fail"
            )
        return receipt
