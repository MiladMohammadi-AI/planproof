# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com) and versions follow
[Semantic Versioning](https://semver.org).

## [1.0.0] - unreleased

### Added

- TLA+ models of three synthetic workflows: refunds, access requests and rig maintenance.
- A laboratory of 17 deliberately faulty models with the counterexamples that TLC finds.
- A runtime monitor that decides proposals with Z3 and applies them in one SQLite transaction.
- Inductive proofs that the runtime rules preserve their invariants, and a guard ablation.
- A comparison of the monitor with the state graphs that TLC explored.
- A reproducible experiment with four kinds of guardrails, including two local language models.
- A dashboard, a command line interface, three runnable examples and documentation.
