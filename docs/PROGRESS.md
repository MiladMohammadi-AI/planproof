# Progress

State on 2026-12-29: [version 1.0.0](https://github.com/MiladMohammadi-AI/planproof/releases/tag/v1.0.0) is released.

| Phase | State | Evidence |
|---|---|---|
| Plan, criteria, architecture | done | [Roadmap](ROADMAP.md), [criteria](ACCEPTANCE_CRITERIA.md), [architecture](architecture.md) |
| TLA+ models and faulty variants | done | `specs/`, `counterexamples/`, `results/tlc/` |
| Z3 monitor and inductive proofs | done | `src/planproof/engine/`, `results/proofs.json` |
| Transactional runtime and API | done | `src/planproof/runtime/`, `src/planproof/api/` |
| Correspondence and traceability | done | `results/conformance.json`, [matrix](TRACEABILITY.md) |
| Examples | done | `examples/` |
| Experiment | done | `benchmarks/`, `results/benchmark/` |
| Dashboard | done | `frontend/`, `screenshots/` |
| Documentation, report, career material | done | `docs/` |
| Docker | done, built and tested in CI | [Run](https://github.com/MiladMohammadi-AI/planproof/actions/runs/52565382197) |
| Continuous integration | done, all jobs pass | [Run](https://github.com/MiladMohammadi-AI/planproof/actions/runs/52565382197) |
| Tag, release, documentation site | done | [Release](https://github.com/MiladMohammadi-AI/planproof/releases/tag/v1.0.0), [site](https://miladmohammadi-ai.github.io/planproof/) |
| LinkedIn post | draft, waiting for approval | [Draft](LINKEDIN_POST.md) |

## Problems found on the way

| Problem | Resolution |
|---|---|
| Parallel requests could crash the process, because Z3 expressions were created outside the lock | One lock around every use of Z3, with a regression test that fails on the old code |
| A parallel test timed out once in CI. The timeout was not reproduced, so its cause is not certain. An audit found that dropping a monitor freed Z3 expressions outside the lock | Monitors and provers now free them under the lock, and a test checks that every Z3 call holds it. On Linux runners a stress test took 37 to 204 s per job before the fix and 22 to 33 s after it |
| Liveness traces labelled the final standstill as a clock tick | Named `Stuttering`, with a test |
| TLC logs contained local paths | Raw logs are no longer versioned; the JSON results are, and CI keeps the logs as artifacts |
| Pillow, needed by matplotlib, had an advisory without a fix | Charts are now drawn as SVG with the standard library; both packages are gone |
| A checkpoint in the learning guide predicted the wrong number of mismatches | Measured and corrected |
| Several properties had no faulty variant | Guard ablation covers twelve of them; the other eight are listed in the [limitations](limitations.md) |
