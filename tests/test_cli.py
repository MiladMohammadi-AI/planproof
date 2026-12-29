"""The commands, run against a copy of the project so that no versioned file changes."""

from __future__ import annotations

import json
import shutil

import pytest

from planproof import cli
from planproof.paths import project_root
from planproof.registry import load_registry
from planproof.tlc import toolchain

needs_tlc = pytest.mark.skipif(not toolchain.available(), reason="Java or TLC is not installed")


@pytest.fixture
def copy(tmp_path, monkeypatch):
    root = project_root()
    for name in ("specs", "counterexamples", "results", "tests"):
        shutil.copytree(root / name, tmp_path / name)
    (tmp_path / "docs").mkdir()
    if toolchain.available():
        monkeypatch.setenv("PLANPROOF_JAVA", str(toolchain.find_java()))
        monkeypatch.setenv("PLANPROOF_TLA_JAR", str(toolchain.find_tla()))
    monkeypatch.setenv("PLANPROOF_ROOT", str(tmp_path))
    monkeypatch.setenv("PLANPROOF_DB", str(tmp_path / "demo.db"))
    load_registry.cache_clear()
    yield tmp_path
    load_registry.cache_clear()


def test_prove_then_trace(copy, capsys):
    (copy / "results" / "proofs.json").unlink()
    assert cli.main(["prove"]) == 0
    assert cli.main(["trace-matrix"]) == 0
    assert "without a test: none" in capsys.readouterr().out
    rows = json.loads((copy / "results" / "traceability.json").read_text("utf-8"))
    assert all(r["model_checks"] and r["tla"] for r in rows)
    assert all(r["invariants"] for r in rows if r["kind"] == "safety" and not r["notes"])


@needs_tlc
@pytest.mark.tlc
def test_check_saves_results_and_reports_surprises(copy, capsys):
    assert cli.main(["check", "--only", "MCOperations_small", "SelfInspection"]) == 0
    log = (copy / "results/tlc/lab/SelfInspection.log").read_text("utf-8")
    assert "IndependentInspection is violated" in log
    # A reference model that starts to fail must fail the command.
    model = copy / "specs/operations/Operations.tla"
    text = model.read_text("utf-8")
    model.write_text(text.replace('Role[a] = "inspector" /\\ a # tech[w]', 'Role[a] = "inspector"'))
    assert cli.main(["check", "--only", "MCOperations_small"]) == 1
    assert "NO" in capsys.readouterr().out


def test_reset(copy, capsys):
    assert cli.main(["reset"]) == 0
    assert (copy / "demo.db").is_file()


def test_setup_is_idempotent(copy, monkeypatch, capsys):
    if not toolchain.available():
        pytest.skip("would download")
    (copy / ".tools").mkdir()
    (copy / ".tools" / "tla2tools.jar").touch()
    assert cli.main(["setup-tools"]) == 0
    assert "already installed" in capsys.readouterr().out


def test_download_with_wrong_checksum_is_discarded(tmp_path):
    source = tmp_path / "source.jar"
    source.write_bytes(b"tampered")
    target = tmp_path / "out" / "tool.jar"
    with pytest.raises(toolchain.ToolchainError, match="Checksum"):
        toolchain._download(source.as_uri(), "0" * 64, target)
    assert list(target.parent.iterdir()) == []


def test_missing_tools_are_reported(tmp_path, monkeypatch):
    monkeypatch.setenv("PLANPROOF_TLA_JAR", str(tmp_path / "missing.jar"))
    assert not toolchain.available()
