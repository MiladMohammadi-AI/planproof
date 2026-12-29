"""SQLite persistence.  One write transaction covers reading, deciding and writing.

``BEGIN IMMEDIATE`` takes SQLite's single write lock before the state is read, so the
state that was verified is the state that is replaced.  Every process that uses the same
database file is serialised by that lock.
"""

from __future__ import annotations

import json
import sqlite3
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from planproof.engine.definition import Workflow
from planproof.engine.schema import State
from planproof.runtime.clock import remaining

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value REAL NOT NULL);
CREATE TABLE IF NOT EXISTS config (workflow TEXT PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS principals (
    workflow TEXT NOT NULL, name TEXT NOT NULL, role TEXT NOT NULL,
    PRIMARY KEY (workflow, name)
);
CREATE TABLE IF NOT EXISTS shared (
    workflow TEXT PRIMARY KEY, version INTEGER NOT NULL, body TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS requests (
    workflow TEXT NOT NULL, id TEXT NOT NULL, version INTEGER NOT NULL,
    body TEXT NOT NULL, expires_at REAL NOT NULL, created_at REAL NOT NULL,
    PRIMARY KEY (workflow, id)
);
CREATE TABLE IF NOT EXISTS decisions (
    seq INTEGER PRIMARY KEY AUTOINCREMENT, workflow TEXT NOT NULL, request TEXT,
    action TEXT NOT NULL, actor TEXT NOT NULL, allowed INTEGER NOT NULL,
    outcome TEXT NOT NULL, at REAL NOT NULL, latency_ms REAL NOT NULL, body TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS decisions_by_request ON decisions (workflow, request);
CREATE TABLE IF NOT EXISTS idempotency (
    workflow TEXT NOT NULL, key TEXT NOT NULL, fingerprint TEXT NOT NULL,
    result TEXT NOT NULL, PRIMARY KEY (workflow, key)
);
CREATE TABLE IF NOT EXISTS effects (
    workflow TEXT NOT NULL, request TEXT NOT NULL, action TEXT NOT NULL,
    at REAL NOT NULL, body TEXT NOT NULL
);
"""


@dataclass(frozen=True)
class Snapshot:
    """One request as stored, with the time left already computed."""

    version: int
    state: State
    expires_at: float


class Store:
    def __init__(self, path: Path | str, clock: Callable[[], float] = time.time) -> None:
        self.path = str(path)
        self._clock = clock
        with self._connect() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
        finally:
            connection.close()

    @contextmanager
    def transaction(self) -> Iterator[Transaction]:
        """Commit everything or nothing."""
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                yield Transaction(connection, self._clock)
            except BaseException:
                connection.execute("ROLLBACK")
                raise
            connection.execute("COMMIT")

    @contextmanager
    def reading(self) -> Iterator[Transaction]:
        """A consistent read-only view."""
        with self._connect() as connection:
            connection.execute("BEGIN")
            try:
                yield Transaction(connection, self._clock, readonly=True)
            finally:
                connection.execute("ROLLBACK")

    def register(self, workflow: Workflow) -> None:
        """Create the shared state, limits and principals of a workflow if they are missing."""
        with self.transaction() as tx:
            db = tx.db
            db.execute(
                "INSERT OR IGNORE INTO config VALUES (?, ?)",
                (workflow.key, json.dumps(workflow.config_defaults)),
            )
            db.execute(
                "INSERT OR IGNORE INTO shared VALUES (?, 0, ?)",
                (workflow.key, json.dumps(workflow.shared.defaults())),
            )
            db.executemany(
                "INSERT OR IGNORE INTO principals VALUES (?, ?, ?)",
                [(workflow.key, n, r) for n, r in workflow.principals.items()],
            )


class Transaction:
    def __init__(
        self, db: sqlite3.Connection, clock: Callable[[], float], *, readonly: bool = False
    ) -> None:
        self.db = db
        self.now = self._read_clock(clock, readonly)

    def _meta(self, key: str) -> float:
        row = self.db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return float(row["value"]) if row else 0.0

    def _set_meta(self, key: str, value: float) -> None:
        self.db.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (key, value))

    def _read_clock(self, clock: Callable[[], float], readonly: bool) -> float:
        """Never let time run backwards: that would revive expired approvals."""
        now = max(clock() + self._meta("clock_offset"), self._meta("latest_time"))
        if not readonly:
            self._set_meta("latest_time", now)
        return now

    def advance_clock(self, seconds: float) -> None:
        """Move the simulated clock forward (demo and tests)."""
        if seconds < 0:
            raise ValueError("time cannot run backwards")
        self._set_meta("clock_offset", self._meta("clock_offset") + seconds)
        self.now += seconds
        self._set_meta("latest_time", self.now)

    def config(self, workflow: str) -> dict[str, int]:
        row = self.db.execute("SELECT body FROM config WHERE workflow = ?", (workflow,)).fetchone()
        result: dict[str, int] = json.loads(row["body"])
        return result

    def role(self, workflow: str, name: str) -> str | None:
        row = self.db.execute(
            "SELECT role FROM principals WHERE workflow = ? AND name = ?", (workflow, name)
        ).fetchone()
        return row["role"] if row else None

    def shared(self, workflow: str) -> State:
        row = self.db.execute("SELECT body FROM shared WHERE workflow = ?", (workflow,)).fetchone()
        result: State = json.loads(row["body"])
        return result

    def request(self, workflow: str, request: str) -> Snapshot | None:
        row = self.db.execute(
            "SELECT * FROM requests WHERE workflow = ? AND id = ?", (workflow, request)
        ).fetchone()
        return self._snapshot(row) if row else None

    def requests(self, workflow: str) -> list[Snapshot]:
        rows = self.db.execute(
            "SELECT * FROM requests WHERE workflow = ? ORDER BY created_at DESC, id", (workflow,)
        )
        return [self._snapshot(row) for row in rows]

    def _snapshot(self, row: sqlite3.Row) -> Snapshot:
        state: State = json.loads(row["body"])
        state["ttl"] = remaining(row["expires_at"], self.now)
        return Snapshot(row["version"], state, row["expires_at"])

    def write(self, workflow: Workflow, before: Snapshot | None, after: State) -> int:
        """Store the successor state that the monitor computed.  Returns the new version."""
        shared = {f.name: after[f.name] for f in workflow.shared.fields}
        self.write_shared(workflow, shared)
        body = {f.name: after[f.name] for f in workflow.instance.fields}
        ttl = int(after["ttl"])
        if before is not None and ttl == before.state["ttl"]:
            expires_at = before.expires_at  # unchanged by this action
        else:
            expires_at = self.now + ttl
        version = 1 if before is None else before.version + 1
        self.db.execute(
            "INSERT INTO requests VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (workflow, id) DO UPDATE "
            "SET version = excluded.version, body = excluded.body, "
            "expires_at = excluded.expires_at",
            (workflow.key, after["id"], version, json.dumps(body), expires_at, self.now),
        )
        return version

    def write_shared(self, workflow: Workflow, shared: State) -> None:
        self.db.execute(
            "UPDATE shared SET version = version + 1, body = ? WHERE workflow = ?",
            (json.dumps(shared), workflow.key),
        )

    def log(self, record: dict[str, Any]) -> int:
        cursor = self.db.execute(
            "INSERT INTO decisions (workflow, request, action, actor, allowed, outcome, at, "
            "latency_ms, body) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                record["workflow"],
                record["request"],
                record["action"],
                record["actor"],
                int(record["allowed"]),
                record["outcome"],
                self.now,
                record["latency_ms"],
                json.dumps(record),
            ),
        )
        assert cursor.lastrowid is not None
        return cursor.lastrowid
