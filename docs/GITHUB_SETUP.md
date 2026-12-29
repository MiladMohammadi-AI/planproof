# GitHub settings

The repository is public and CI passes. The settings below need the web interface of the repository owner.

**Description:** Selected properties of AI agent workflows, model-checked with TLA+ and TLC and enforced at runtime with Z3. Includes counterexamples,
reproducible evaluations and an interactive dashboard.

**Website:** the GitHub Pages address, after the documentation has been published.

**Topics:** `formal-verification`, `formal-methods`, `model-checking`, `tla-plus`, `tlaplus`, `z3`, `smt-solver`, `automated-reasoning`,
`ai-agents`, `ai-safety`, `runtime-verification`, `state-machine`, `agent-workflows`, `human-in-the-loop`, `python`, `fastapi`, `docker`

**Social preview:** `assets/marketing/social-preview.png` (Settings, General, Social preview).

**Security:** enable private vulnerability reporting, secret scanning and Dependabot alerts.

**Pages:** Settings, Pages, Source: GitHub Actions. Then run the workflow *Documentation* with *publish* ticked.

**Branch protection for `main`:** require the CI jobs.

## Next steps, each after approval

1. Publish the documentation.
2. Tag `v1.0.0` and create the release from `docs/RELEASE_NOTES.md`.
