# PlanProof 1.0.0 (release candidate)

The first version of PlanProof: formal verification and runtime safety for AI agent workflows.

**Included**

- TLA+ models of refunds, access requests and rig maintenance with 33 properties, checked by TLC
- 17 faulty variants with readable counterexamples
- A Z3 runtime monitor that fails closed, with inductive proofs and guard ablation
- A comparison of the monitor with TLC's state graphs
- A reproducible experiment with five kinds of guardrails
- A dashboard, a command line interface, three examples and documentation

**Please note**

- The agent and the language model are not verified. Read `docs/limitations.md`.
- The API has no authentication and is meant for local use.
- All workflows are synthetic. The maintenance example is not certified safety software.
