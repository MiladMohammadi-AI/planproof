# API reference

`planproof serve` starts the API on port 8000. An interactive OpenAPI page is at `/docs`.

!!! warning
    There is no authentication. The caller names the actor. Keep the API on the loopback address.

| Method and path | Purpose |
|---|---|
| `GET /api/health` | Liveness probe with the version |
| `GET /api/overview` | Verified properties, proofs, conformance, runtime statistics |
| `GET /api/workflows` | Definitions: statuses, edges, actions, guards, invariants |
| `GET /api/workflows/{key}/requests` | Current requests, shared state, limits and clock |
| `GET /api/workflows/{key}/requests/{id}/options` | Who could do what now, and why not |
| `POST /api/workflows/{key}/proposals` | Verify a proposal and execute it if allowed |
| `POST /api/workflows/{key}/preview` | Decide without changing anything |
| `GET /api/decisions` | Decision log; filters `workflow`, `request`, `allowed`, `limit` |
| `POST /api/time/advance` | Move the simulated clock forward |
| `POST /api/demo/reset` | Recreate the synthetic data |
| `GET /api/specs` | TLA+ sources and configurations |
| `GET /api/model-checks` | Saved TLC results |
| `GET /api/model-checks/{name}/log` | Raw TLC log |
| `GET /api/lab` | Faulty variants with traces |
| `GET /api/evidence/{name}` | Saved proofs, conformance, traceability and benchmark |

`{key}` is `refund`, `access` or `operations`.

## Propose an action

```json
{
  "action": "approve",
  "actor": "alice",
  "request": "R-1005",
  "params": {},
  "expected_version": 3,
  "idempotency_key": "optional-key"
}
```

- `expected_version` is required for `approve` and `authorize`: it names what the reviewer saw.
- An `idempotency_key` returns the first result when the same allowed proposal is sent again. Using the key for a different
  proposal is refused.
- Unknown fields are rejected with status 422. A **denial is status 200**, with `decision.allowed` set to `false`.

The answer contains `decision` (outcome, explanation, violated rules, each check, solver results and latency), the state
`before` and `after`, the new `version`, and `settled`, the automatic steps that followed.

## Outcomes

| Outcome | Meaning |
|---|---|
| `allowed` | All guards hold and the next state satisfies every invariant |
| `guard_violated` | At least one guard is false |
| `invariant_violated` | The next state would break an invariant |
| `corrupt_state` | The stored state already breaks an invariant |
| `malformed` | A value does not fit the schema |
| `unknown_action`, `unknown_principal`, `unknown_request` | The name is not known |
| `stale_version` | The request changed after the review, or no version was given |
| `idempotency_key_reused` | The key belongs to another proposal |
| `solver_unknown`, `solver_error` | No usable answer; denied |

## From Python

```python
from pathlib import Path

from planproof.runtime.demo import TOOLS
from planproof.runtime.service import Executor, Proposal, Service
from planproof.runtime.store import Store

service = Service(Store(Path("demo.db")))
executor = Executor(service, TOOLS)
receipt = executor.execute(
    Proposal("refund", "create", "refund-agent", "R-1", {"amount": 45, "payee": "customer-17"})
)
print(receipt.allowed, receipt.after["status"])  # True created
```
