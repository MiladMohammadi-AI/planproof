# PlanProof

**Formal verification and runtime safety for AI agent workflows.**

A language model can propose anything. PlanProof decides which proposals may become actions.
It models the *workflow around the agent*, checks that model exhaustively with TLA+ and TLC, proves
that the runtime rules preserve their invariants with Z3, and then refuses every proposal that the
rules do not allow.

!!! note "What is verified, and what is not"
    Verified are three synthetic workflows with selected properties. The agent itself, its
    reasoning and the language model behind it are **not** verified, and neither is the Python
    interpreter. See [what formal verification can and cannot guarantee](limitations.md).

| Question | Evidence | Scope |
|---|---|---|
| Is the design right? | TLC explores every state of the TLA+ models | The listed finite configurations, including liveness |
| Do the runtime rules keep the invariants? | Z3 proves inductive steps | Any amounts, limits and number of requests; safety only |
| Does the monitor behave like the model? | Its decisions are compared with TLC's state graph | Three complete graphs and samples of two larger ones |
| Does the program behave? | Unit, property-based, concurrency and API tests | The tested cases |

## Where to start

- New to formal methods: [Fundamentals](fundamentals.md), then the [TLA+ tutorial](tla-tutorial.md).
- Want to run it: [Getting started](getting-started.md).
- Reviewing the design: [Architecture](architecture.md) and [Traceability](TRACEABILITY.md).
- Looking for numbers: [Evaluation results](results.md) and the [research report](RESEARCH_REPORT.md).

## Common questions

- [How do I formally verify an AI agent workflow?](fundamentals.md#how-to-formally-verify-an-ai-agent-workflow)
- [How do I model agent behaviour in TLA+?](tla-tutorial.md)
- [How do I detect invalid state transitions?](z3-runtime-verification.md#detecting-invalid-state-transitions)
- [How do I enforce safety invariants with Z3?](z3-runtime-verification.md)
- [How do I interpret TLC counterexamples?](counterexamples.md)
- [What can formal verification guarantee about AI agents?](limitations.md)
