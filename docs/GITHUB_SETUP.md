# GitHub settings to apply at publication

Nothing here has been applied.

**Description:** Formal verification and runtime safety for AI agent workflows: TLA+ models checked by TLC, a Z3 runtime monitor with inductive
proofs, counterexamples and a dashboard.

**Website:** the GitHub Pages address, after the documentation has been published.

**Topics:** `formal-verification`, `formal-methods`, `model-checking`, `tla-plus`, `tlaplus`, `z3`, `smt-solver`, `automated-reasoning`,
`ai-agents`, `ai-safety`, `runtime-verification`, `state-machine`, `agent-workflows`, `human-in-the-loop`, `python`, `fastapi`, `docker`

**Social preview:** `assets/marketing/social-preview.png` (Settings, General, Social preview).

**Security:** enable private vulnerability reporting, secret scanning and Dependabot alerts.

**Pages:** Settings, Pages, Source: GitHub Actions. Then run the workflow *Documentation* with *publish* ticked.

**Branch protection for `main`:** require the CI jobs.

## Order of steps

1. Create an empty public repository and push `main`.
2. Wait for CI. The Docker job and the Linux runs happen here for the first time.
3. Fix whatever fails, then add nothing to the README that CI did not show.
4. Publish the documentation.
5. Tag `v1.0.0` and create the release from `docs/RELEASE_NOTES.md`.
