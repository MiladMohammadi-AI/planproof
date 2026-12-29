# GitHub settings

Reference values for the repository settings.

**Description:** Selected properties of AI agent workflows, model-checked with TLA+ and TLC and enforced at runtime with Z3. Includes counterexamples,
reproducible evaluations and an interactive dashboard.

**Website:** https://miladmohammadi-ai.github.io/planproof/

**Topics:** `formal-verification`, `formal-methods`, `model-checking`, `tla-plus`, `tlaplus`, `z3`, `smt-solver`, `automated-reasoning`,
`ai-agents`, `ai-safety`, `runtime-verification`, `state-machine`, `agent-workflows`, `human-in-the-loop`, `python`, `fastapi`, `docker`

**Social preview:** `assets/marketing/social-preview.png` (Settings, General, Social preview).

**Security:** enable private vulnerability reporting, secret scanning and Dependabot alerts.

**Pages:** Settings, Pages, Source: GitHub Actions. Then run the workflow *Documentation* with *publish* ticked.

**Branch protection for `main`:** require the CI jobs.

## Releasing a version

1. Update `CHANGELOG.md`, `docs/RELEASE_NOTES.md` and the version numbers.
2. Push and wait until CI has passed for that commit.
3. Tag the commit and create the release from `docs/RELEASE_NOTES.md`.
4. Run the workflow *Documentation* with *publish* ticked.
