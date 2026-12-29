# Acceptance criteria

The status of each criterion, with evidence, is in the [final report](https://github.com/MiladMohammadi-AI/planproof/blob/main/docs/FINAL_REPORT.md).

| # | Criterion | How it is checked |
|---|---|---|
| 1 | Three workflows are modelled in TLA+ with safety and liveness properties | `specs/`, `planproof check models` |
| 2 | TLC explores each configuration completely and reports no violation | Zero states left on the queue, `results/tlc/models/` |
| 3 | Faulty variants fail with the predicted property | `planproof check lab` |
| 4 | Z3 decides every protected action and fails closed | `tests/test_monitor.py` |
| 5 | The runtime rules preserve the safety invariants | `planproof prove` |
| 6 | The monitor agrees with the TLC graphs | `planproof conform` |
| 7 | Every property is traceable to code and tests | `docs/TRACEABILITY.md` |
| 8 | Changed arguments, expiry, replay and concurrency are handled | `tests/test_refund.py`, `tests/test_runtime.py` |
| 9 | Three examples run and match the policy | `examples/*/run.py`, exit code 0 |
| 10 | The experiment is reproducible, with raw data | `benchmarks/`, `results/benchmark/` |
| 11 | The dashboard shows real data | `scripts/capture.py`, frontend tests |
| 12 | Tests, linting and types pass | `pytest`, `ruff`, `mypy`, `npm test`, `npm run lint` |
| 13 | Continuous integration passes | GitHub Actions |
| 14 | The Docker image builds and serves | `docker compose up --build` |
| 15 | The documentation builds without warnings | `mkdocs build --strict` |
| 16 | Research report with verified references, also as PDF | `docs/RESEARCH_REPORT.md` |
| 17 | Marketing assets are made from real results | `scripts/brand.py`, `assets/marketing/` |
| 18 | No secrets, no unlicensed material | Secret scan, `LICENSE`, dependency licences |
| 19 | Limits are stated where claims are made | `docs/limitations.md`, README |
| 20 | Nothing is published without approval | No tag, release or site exists without approval |
