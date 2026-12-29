# Architecture

## System

```mermaid
flowchart LR
  subgraph Untrusted
    A[AI agent or person] -->|proposal| API
  end
  API[FastAPI] --> S
  subgraph Enforcement point
    S[Service] --> M[Z3 monitor]
    M -->|allow or deny| S
    S <-->|one transaction| DB[(SQLite)]
    S -->|after commit| T[Simulated tool]
  end
  API --> UI[React dashboard]
  R[results/] --> API
```

An agent never touches the database or a tool. It can only submit a proposal, and nothing in a proposal is
trusted: the role comes from the `principals` table, the limits from the configuration and the sensitivity
of a permission from the catalogue.

| Part | Responsibility |
|---|---|
| `specs/`, `counterexamples/` | TLA+ models, configurations, faulty variants |
| `engine/` | Schema, workflow definitions as Z3 formulas, monitor, inductive prover |
| `workflows/` | The three policies, one file each |
| `runtime/` | Transactions, clock, idempotency, tools, demo data |
| `tlc/` | Toolchain, runner, parser for traces and state graphs |
| `evaluation/` | Proof report, conformance, traceability, independent rules |
| `api/`, `frontend/` | HTTP interface and dashboard |

## Formal verification workflow

```mermaid
flowchart TD
  P[Properties in plain language] --> T[TLA+ module]
  T --> R[Reference model in TLC]
  T --> F[Faulty variants in TLC]
  R -->|must pass| E[(results/tlc)]
  F -->|must fail as predicted| E
  Z[Z3 definition] --> I[Inductive proofs]
  I --> G[Guard ablation]
  R -->|state graph| C[Conformance]
  Z --> C
  E --> X[Traceability matrix]
  G --> X
```

## State transitions

```mermaid
stateDiagram-v2
  [*] --> created: Create
  created --> validated: Validate
  created --> rejected: Decline
  validated --> created: Amend
  validated --> rejected: Decline
  validated --> pending: RequestApproval
  validated --> executing: BeginExecute (small amount)
  pending --> approved: Approve
  pending --> rejected: Reject
  pending --> expired: Expire
  approved --> executing: BeginExecute
  approved --> rejected: Reject
  approved --> expired: Expire
  executing --> completed: Complete
  executing --> failed: Fail
  completed --> [*]
  failed --> [*]
  rejected --> [*]
  expired --> [*]
```

`Amend` in `created`, `pending` or `approved` changes the arguments but not the status. The other two
state machines are on the [examples page](workflow-examples.md).

## Runtime verification

```mermaid
flowchart TD
  P[Proposal] --> L[Lock database, read state, role and limits]
  L --> V{Known action, actor and request? Version current?}
  V -->|no| D[Deny and log]
  V -->|yes| S{Values fit the schema?}
  S -->|no| D
  S -->|yes| Q1{Query 1: transition possible?}
  Q1 -->|UNSAT, unknown, error| D
  Q1 -->|SAT| Q2{Query 2: can an invariant break?}
  Q2 -->|SAT, unknown, error| D
  Q2 -->|UNSAT| W[Write state and log, commit]
  W --> T[Call the simulated tool]
```

## Approval workflow

```mermaid
sequenceDiagram
  participant A as Agent
  participant S as Service and monitor
  participant H as Reviewer
  participant T as Tool
  A->>S: create(amount 280, customer-31)
  S-->>A: pending, version 3
  H->>S: approve(version 3)
  Note over S: stores who, amount, payee, expiry
  A->>S: amend(amount 280, mallory)
  A->>S: begin_execute
  S-->>A: denied: approval was given for different arguments
  A->>S: amend(amount 280, customer-31)
  A->>S: begin_execute
  S->>T: pay, after commit
```

A reviewer has to name the version they looked at. If the request changed in the meantime, the approval is
refused. If nobody answers, the window closes and the request expires.

## Counterexample analysis

```mermaid
flowchart TD
  C[Reference model] -->|replace one operator| V[Faulty variant]
  V --> T[TLC, one worker]
  T -->|JSON trace| J[results/tlc/lab]
  J --> K{Property as predicted?}
  K -->|yes| D[Dashboard replay and documentation]
  K -->|no| X[Check fails]
```

## Model-to-code correspondence

```mermaid
flowchart TD
  G[TLC state graph] --> S[Each reachable state]
  S -->|abstraction| M[Monitor state]
  M --> Q[Every action with every parameter]
  Q --> A{Allowed exactly when TLC has this edge?}
  G --> A
  A -->|yes| N{Same successor state?}
  G --> N
  A -->|no| F[Mismatch]
  N -->|no| F
```

This is a test, not a proof. It is exhaustive for the three small graphs and uses 600 sampled states for
each of the two larger ones.

## Deployment

```mermaid
flowchart LR
  B[Browser] -->|127.0.0.1:8000| C
  subgraph C[Container, unprivileged user]
    U[uvicorn: API and static dashboard]
    J[TLC and Java runtime]
  end
  U --> V[(Volume: SQLite)]
```

There is one process and one database file. SQLite serialises all writers, also across processes, which is the
property the design needs. It also limits throughput; see [evaluation results](results.md).
