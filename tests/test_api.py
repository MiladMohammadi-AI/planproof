"""The HTTP interface."""

from __future__ import annotations

import shutil
import sqlite3

import pytest
from fastapi.testclient import TestClient

from planproof.api.app import create_app
from planproof.runtime.demo import open_service
from planproof.workflows import WORKFLOWS


@pytest.fixture(scope="session")
def seeded(tmp_path_factory):
    """Seeding replays fifty verified decisions, so do it once per session."""
    path = tmp_path_factory.mktemp("seed") / "api.db"
    with sqlite3.connect(open_service(path).store.path) as db:
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    db.close()
    return path


@pytest.fixture
def client(tmp_path, seeded):
    shutil.copy(seeded, tmp_path / "api.db")
    return TestClient(create_app(tmp_path / "api.db"))


def propose(client, workflow, **body):
    response = client.post(f"/api/workflows/{workflow}/proposals", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_overview_reports_saved_evidence(client):
    body = client.get("/api/overview").json()
    assert all(p["verified"] for p in body["properties"])
    assert body["proofs"]["proved"] == body["proofs"]["total"] > 0
    assert body["conformance"]["mismatches"] == 0
    runtime = body["runtime"]
    assert runtime["allowed"] + runtime["blocked"] == runtime["decisions"] > 0


def test_workflow_description_covers_every_edge(client):
    for body in client.get("/api/workflows").json():
        realised = {tuple(e) for a in body["actions"] for e in a["edges"]}
        assert realised == WORKFLOWS[body["key"]].edges


def test_refund_journey(client):
    args = {"actor": "refund-agent", "request": "T-1"}
    created = propose(
        client, "refund", action="create", params={"amount": 300, "payee": "carol"}, **args
    )
    assert [s["decision"]["action"] for s in created["settled"]] == [
        "validate",
        "request_approval",
    ]
    blocked = propose(client, "refund", action="begin_execute", **args)
    assert blocked["decision"]["allowed"] is False
    assert "approval_present" in blocked["decision"]["violated"]
    version = next(
        r["version"]
        for r in client.get("/api/workflows/refund/requests").json()["requests"]
        if r["state"]["id"] == "T-1"
    )
    approve = {"action": "approve", "actor": "alice", "request": "T-1"}
    assert not propose(client, "refund", **approve)["decision"]["allowed"]
    assert propose(client, "refund", **approve, expected_version=version)["decision"]["allowed"]
    assert propose(client, "refund", action="begin_execute", **args)["decision"]["allowed"]
    log = client.get("/api/decisions", params={"request": "T-1", "allowed": False}).json()
    assert [d["outcome"] for d in log] == ["stale_version", "guard_violated"]


def test_options_and_preview_do_not_write(client):
    before = client.get("/api/decisions").json()
    options = client.get("/api/workflows/refund/requests/R-1005/options").json()
    assert {(o["action"], o["actor"]) for o in options if o["allowed"]} == {
        ("approve", "alice"),
        ("approve", "bob"),
        ("reject", "alice"),
        ("reject", "bob"),
    }
    preview = client.post(
        "/api/workflows/refund/preview",
        json={"action": "approve", "actor": "alice", "request": "R-1005"},
    ).json()
    assert preview["next_state"]["status"] == "approved"
    assert client.get("/api/decisions").json() == before


def test_time_and_reset(client):
    settled = client.post("/api/time/advance", json={"seconds": 90_000}).json()["settled"]
    assert {s["decision"]["action"] for s in settled} >= {"expire", "lapse"}
    assert client.post("/api/time/advance", json={"seconds": -5}).status_code == 422
    client.post("/api/demo/reset")
    assert len(client.get("/api/decisions").json()) == 50


@pytest.mark.parametrize(
    "body",
    [
        {"action": "create"},
        {"action": "create", "actor": "a b"},
        {"action": "create", "actor": "refund-agent", "role": "reviewer"},
        {"action": "create", "actor": "refund-agent", "params": {"amount": 1.5}},
        {"action": "x" * 65, "actor": "refund-agent"},
    ],
)
def test_invalid_bodies_are_rejected(client, body):
    assert client.post("/api/workflows/refund/proposals", json=body).status_code == 422


def test_evidence_and_sources(client):
    assert len(client.get("/api/specs").json()) == 3
    assert {c["status"] for c in client.get("/api/model-checks").json()} == {"passed"}
    lab = client.get("/api/lab").json()
    assert all(case["result"]["as_expected"] for case in lab)
    for name in ("proofs", "conformance", "traceability"):
        assert client.get(f"/api/evidence/{name}").status_code == 200
    assert client.get("/api/evidence/secrets").status_code == 422


def test_log_is_offered_only_if_it_exists(client, tmp_path, monkeypatch):
    monkeypatch.setattr("planproof.api.app.results_dir", lambda: tmp_path)
    log = "/api/model-checks/MCRefund_small/log"
    assert client.get(log).status_code == 404
    assert client.get("/api/model-checks/nope/log").status_code == 404
    assert not any(c["has_log"] for c in client.get("/api/model-checks").json())
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "MCRefund_small.log").write_text("Model checking completed.")
    assert client.get(log).text == "Model checking completed."
    offered = [c["config"] for c in client.get("/api/model-checks").json() if c["has_log"]]
    assert offered == ["MCRefund_small"]


def test_foreign_hosts_are_refused(client):
    assert client.get("/api/health", headers={"host": "evil.example"}).status_code == 400
