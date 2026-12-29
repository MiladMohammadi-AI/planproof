# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com) and versions follow
[Semantic Versioning](https://semver.org).

## [1.0.0] - 2026-12-29

### Added

- TLA+ models of three synthetic workflows: refunds, access requests and rig maintenance.
- A laboratory of 17 deliberately faulty models with the counterexamples that TLC finds.
- A runtime monitor that decides proposals with Z3 and applies them in one SQLite transaction.
- Inductive proofs that the runtime rules preserve their invariants, and a guard ablation.
- A comparison of the monitor with the state graphs that TLC explored.
- A reproducible experiment with four kinds of guardrails, including two local language models.
- A dashboard, a command line interface, three runnable examples and documentation.

### Known limitations

- The formal results cover selected properties of finite synthetic models and the Z3 rules. The Python implementation, the agent and the policy are not proved.
- The demo API has no authentication and is meant for local use.

[1.0.0]: https://github.com/MiladMohammadi-AI/planproof/releases/tag/v1.0.0
