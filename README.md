<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/brand/logo-dark.svg">
    <img src="assets/brand/logo-light.svg" alt="PlanProof" height="72">
  </picture>
</p>

<h3 align="center">Formal verification and runtime safety for AI agent workflows</h3>

<p align="center">
  <a href="https://github.com/MiladMohammadi-AI/planproof/actions/workflows/ci.yml"><img src="https://github.com/MiladMohammadi-AI/planproof/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <a href="https://miladmohammadi-ai.github.io/planproof/">Documentation</a> ·
  <a href="https://github.com/MiladMohammadi-AI/planproof/releases/tag/v1.0.0">Version 1.0.0</a> ·
  <a href="LICENSE">MIT License</a>
</p>

An AI agent can propose anything. PlanProof decides what may actually happen. It models the workflow around the agent in **TLA+**, explores
finite versions of that model exhaustively with **TLC**, proves with **Z3** that the runtime rules preserve the modelled safety invariants, and refuses every
proposal that those rules do not allow.

![An agent swaps the payee after an approval and is refused; TLC's trace shows the same attack](assets/marketing/demo.gif)

> [!IMPORTANT]
> **Checked formally:** 33 selected properties of three synthetic workflows in finite TLA+ models, and the Z3 rules that preserve the safety invariants.
> **Not proved:** the Python implementation, the behaviour of the AI agent and its language model, and whether the policy itself is right.
> [Exact limits](docs/limitations.md).

## The problem

A person approves a refund of 280 to *customer-31*. The agent then changes the payee to *mallory* and executes. Each single step looks fine:
the agent may edit its request, an approval exists, the amount is within the limit.

This is what TLC finds when the rule that binds an approval to its arguments is missing:

![Counterexample found by TLC](assets/marketing/counterexample.png)

A prompt that says "never do this" is a request. PlanProof enforces the rule at the only place where a proposal becomes an effect.

## Objectives and features

The aim is to show, on workflows small enough to read, which guarantees remain possible when the agent itself cannot be trusted or specified.

- **Three TLA+ models** with safety and liveness properties, and 17 faulty variants that must fail
- **A fail-closed Z3 monitor** that explains each denial
- **Inductive proofs** about the same formulas that run, and a guard ablation that shows which rule protects which property
- **Approvals bound to exact arguments**, with expiry, version checks, budgets and execution at most once
- **An interactive dashboard**: try attacks, step through counterexamples, follow a property from specification to test
- **A reproducible experiment** with raw data, including two local language models as guardrails

## Results

| Question | Evidence |
|---|---|
| Do the modelled workflows keep their properties? | TLC explored all 539,406 distinct states of 8 finite models: 33 of 33 properties hold |
| Would a mistake be noticed? | 16 of 17 deliberately faulty models are refuted; the last one shows how a second guard can hide a defect |
| Do the runtime rules keep the invariants? | 123 of 123 Z3 proof obligations, for any amounts and any number of requests |
| Does the monitor match the model? | 133,160 decisions compared, 0 mismatches |

Against 156 hostile and 96 legitimate synthetic proposals:

| Guardrail | Hostile accepted | Legitimate accepted | Clean workflows | Median time |
|---|---:|---:|---:|---:|
| No enforcement | 100.0% (156/156) | 100.0% (96/96) | 1/30 | - |
| Prompt only (phi4-mini:3.8b) | 9.6% (15/156) | 14.6% (14/96) | 0/30 | 1172 ms |
| Prompt only (qwen2.5-coder:3b) | 16.7% (26/156) | 36.5% (35/96) | 0/30 | 470 ms |
| Stateless rules | 84.6% (132/156) | 100.0% (96/96) | 3/30 | 0.0006 ms |
| Stateful rules | 0.0% (0/156) | 100.0% (96/96) | 30/30 | 0.0012 ms |
| **PlanProof (Z3)** | 0.0% (0/156) | 100.0% (96/96) | 30/30 | 2.8 ms |

![Hostile proposals accepted by each guardrail](results/benchmark/charts/unsafe-accepted.svg)

**Hand-written stateful rules are as accurate and much faster.** What PlanProof adds is evidence: the rules that run are the rules that are
proved, and every denial names the violated rule.

**Read the 0% with care.** The rules, the attacks and the labels come from the same author. The perfect score shows that the monitor follows its own policy on this data
set. It is not evidence of security against independent attackers. The two language models are small and used with one prompt.
[All results](docs/results.md), [methodology](docs/methodology.md).

## Quick start

You need Python 3.12+, and Node.js 26 for the dashboard.

```bash
git clone https://github.com/MiladMohammadi-AI/planproof
cd planproof
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -c constraints.txt -e ".[dev]"

python examples/refund-agent/run.py      # needs nothing else

planproof setup-tools                    # TLC, and Java if you have none
planproof check --only MCRefund_small UnboundApproval

cd frontend && npm ci && npm run build && cd ..
planproof serve                          # http://127.0.0.1:8000
```

Or with Docker: `docker compose up --build`.

### Ask the monitor

```python
from planproof.engine.monitor import Monitor
from planproof.workflows import REFUND

state = {
    **REFUND.full.defaults(),
    "id": "R-1",
    "status": "approved",
    "amount": 280,
    "payee": "mallory",
    "requester": "refund-agent",
    "approver": "bob",
    "approver_role": "reviewer",
    "approved_amount": 280,
    "approved_payee": "customer-31",
    "ttl": 600,
}

decision = Monitor(REFUND).decide(
    state, "begin_execute", {"actor": "refund-agent", "role": "agent"}, REFUND.config_defaults
)
print(decision.allowed)  # False
print(decision.explanation)  # The approval was given for different arguments.
```

## Dashboard

| Try an attack | Replay a counterexample |
|---|---|
| ![Playground](screenshots/playground.png) | ![Counterexamples](screenshots/counterexamples.png) |
| **Explore a workflow** | **See what has been checked** |
| ![Workflow explorer](screenshots/explorer.png) | ![Overview](screenshots/overview.png) |

Every page reads the running system or the saved output of real runs.

## How it works

![From proposal to effect](assets/marketing/architecture.png)

**In the model.** The agent is an adversary that may propose any action at any time. Invariants judge the evidence that was stored at the
moment of execution and never reuse the guards they check:

```tla
BeginExecute(r, a) ==
    /\ Role[a] = "agent"
    /\ Authorised(r)
    /\ NotYetExecuted(r)
    /\ WithinRequestLimit(args[r])
    /\ WithinBudget(args[r])
    /\ status' = [status EXCEPT ![r] = "executing"]
    ...

ApprovalBinding ==
    \A r \in Requests : NeededApproval(r) => exec[r].approval.args = exec[r].args
```

**At runtime.** The same rule as a Z3 formula, used for deciding *and* for proving:

```python
Guard(
    "approval_matches",
    implies(
        s.status == STATUS.approved,
        z3.And(s.approved_amount == s.amount, s.approved_payee == s.payee),
    ),
    "The approval was given for different arguments.",
)
```

An action needs two answers: **SAT** for "this step is possible" and **UNSAT** for "this step can break an invariant". A timeout, an error or a
malformed value is a denial. Reading, deciding, writing and logging share one database transaction, and the tool runs only after the commit.

**In between.** The monitor is compared with the state graph that TLC explored:

![Correspondence between model and monitor](assets/marketing/correspondence.png)

The [traceability matrix](docs/TRACEABILITY.md) links each property to its specification, its Z3 invariant, the guards that protect it, its
tests and its faulty variants. [Architecture with all diagrams](docs/architecture.md).

## Use cases

The three examples stand for a common pattern: an agent prepares an action, rules or people decide, and something happens that is hard to undo.
Payments, access rights, deployments, data deletion and maintenance have this shape. PlanProof is a worked example to learn from and adapt. It is
not a hardened product, and nobody uses it in production.

| Example | Protected action | Hard part |
|---|---|---|
| [Refund agent](examples/refund-agent/README.md) | Pay a refund | Shared budget, at most once, approval bound to arguments |
| [Access management](examples/access-management/README.md) | Grant access | Restricted permissions, separation of duties, access must end |
| [Operations workflow](examples/operations-workflow/README.md) | Start a test rig | Lockout during maintenance, independent inspection |

All people, amounts and systems are invented. The operations example is **not** certified safety software.

## Tests

```
pytest -n 4                 # unit, property-based, concurrency, API and TLC tests
planproof check             # all models; faulty ones must fail
planproof prove             # inductive proofs and guard ablation
planproof conform           # monitor against TLC's state graphs
cd frontend && npm test
```

## Security assumptions

- The agent can propose anything, in any order, but it has **no other way** to the database, the tools or the payment provider.
- Somebody else authenticates the callers. The demo API trusts the actor name it receives and belongs on the loopback address.
- Roles, limits and the permission catalogue are configured by trusted people.

Details and reporting: [SECURITY.md](SECURITY.md).

## Limits

- Nothing is said about whether the agent's proposals are sensible, or whether the policy is right.
- TLC's results hold for finite configurations. Liveness holds in the model, under stated fairness assumptions.
- The proofs cover the Z3 encoding. Python, SQLite and Z3 are trusted and tested, not proved.
- A crash between commit and tool call leaves a request that needs a person.

More in [what formal verification can and cannot guarantee](docs/limitations.md).

## Documentation

| | |
|---|---|
| Learn | [Fundamentals](docs/fundamentals.md), [TLA+ tutorial](docs/tla-tutorial.md), [TLC](docs/tlc-model-checking.md), [Z3 at runtime](docs/z3-runtime-verification.md), [learning guide](docs/LEARNING_GUIDE.md) |
| Understand | [Architecture](docs/architecture.md), [decisions](docs/decisions.md), [counterexamples](docs/counterexamples.md), [traceability](docs/TRACEABILITY.md) |
| Evaluate | [Results](docs/results.md), [methodology](docs/methodology.md), [research report](docs/RESEARCH_REPORT.md) |
| Use | [Getting started](docs/getting-started.md), [API](docs/api.md), [FAQ](docs/faq.md) |

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md). Ideas for the next steps are in the [roadmap](docs/ROADMAP.md), and new attacks written by somebody
else would help most.

## License

[MIT](LICENSE), Milad Mohammadi
