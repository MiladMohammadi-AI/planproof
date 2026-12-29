# CV description

**PlanProof: Formal Verification and Runtime Safety for AI Agent Workflows**
Python, TLA+, TLC, Z3, FastAPI, React, TypeScript, SQLite

An open-source system that model-checks selected properties of the workflow around an AI agent and enforces the corresponding rules at runtime with an SMT solver.

- Modelled three approval workflows in TLA+ and checked 33 safety, liveness and typing properties with TLC over 539,406 distinct states; built 17 faulty
  variants to test the specifications, of which 16 were refuted and one was documented as masked.
- Built a fail-closed Z3 runtime monitor with transactional enforcement, discharged 123 inductive proof obligations for its rules, and compared 133,160
  decisions with the model's state graphs without a mismatch.
- Designed a reproducible benchmark with 252 synthetic proposals that compares five kinds of guardrails, and reported openly that hand-written
  rules reach the same accuracy at lower latency.

## Short version

Model-checked selected properties of three synthetic agent workflows in TLA+ and enforced the corresponding rules at runtime with Z3, including inductive proofs, a comparison of code and model, and a reproducible benchmark.
