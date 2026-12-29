# PlanProof 1.0.0

Released on 2026-12-29. The first public version: TLA+ models of the workflow around an AI agent, a Z3 runtime monitor for the same rules, and the evidence that connects them.

> **Scope.** The formal results hold for selected properties of finite, synthetic workflow models and for the Z3 rules. They do not establish formal verification of the Python implementation, of the AI agent and its language model, or of the policy itself.

## Verification results

| Check | Result |
|---|---|
| TLC model checking | 33 of 33 selected properties hold in 8 finite models; 539,406 distinct states, all explored |
| Deliberately faulty models | 16 of 17 refuted with the predicted property. The last one passes, as predicted, because a second guard hides the defect |
| Z3 proofs | 123 of 123 obligations: the runtime rules preserve the safety invariants for any values and any number of requests, given the schema |
| Monitor against model | 133,160 decisions, 0 mismatches. Three state graphs compared completely, two through a sample of 600 states |
| Automated tests | 181 Python tests (94% coverage) and 7 dashboard tests |
| Docker | Image built, health check passed, API answered, and two models checked inside the container, in CI on Linux |
| Dependency audits | No known vulnerability on the release date |

Liveness holds in the models under stated fairness assumptions and is not enforced at runtime.

## Experiment

252 synthetic proposals, 156 hostile and 96 legitimate:

| Guardrail | Hostile accepted | Legitimate accepted | Median time |
|---|---:|---:|---:|
| PlanProof (Z3) | 0 | 96 | 2.8 ms |
| Hand-written stateful rules | 0 | 96 | 0.0012 ms |
| Stateless rules | 132 | 96 | 0.0006 ms |
| `qwen2.5-coder:3b`, prompt only | 26 | 35 | 470 ms |
| `phi4-mini:3.8b`, prompt only | 15 | 14 | 1172 ms |

Hand-written stateful rules were as accurate and much faster. PlanProof adds evidence about its rules, not accuracy. The rules, the attacks and the labels share one author, so the perfect score does not establish security against independent attackers.

## Included

- TLA+ models of refunds, access requests and rig maintenance, and 17 faulty variants with readable counterexamples
- A Z3 runtime monitor that fails closed, with transactional enforcement, inductive proofs and guard ablation
- A dashboard, a command line interface, three runnable examples, a reproducible benchmark and a research report

## Known limitations

- Three small synthetic workflows. The maintenance example is not certified safety software.
- The demo API does not authenticate its callers. Keep it on the loopback address. This is not a production system.
- A crash between commit and tool call leaves a request that needs a person. Failed refunds keep their budget.
- Eight of the 33 properties hold, but neither a faulty variant nor guard ablation shows that they could fail.
- Latency was measured on one laptop that ran other jobs during part of the experiment.

The complete list is in [the limitations](https://github.com/MiladMohammadi-AI/planproof/blob/v1.0.0/docs/limitations.md).

## Try it

```bash
git clone --branch v1.0.0 https://github.com/MiladMohammadi-AI/planproof
cd planproof
docker compose up --build
```

Without Docker, follow [Getting started](https://miladmohammadi-ai.github.io/planproof/getting-started/).
