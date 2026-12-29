# TLC model checking

TLC is an explicit-state model checker. It starts from the initial states, applies every enabled action,
stores a fingerprint of each new state, and checks the invariants on each one. When no new states
appear, the model has been explored completely.

## Run it

```
planproof check models
planproof check --only MCRefund_pair
```

The command calls the pinned `tla2tools.jar` and stores a log and a JSON summary per configuration in
`results/tlc/`.

## The configurations

| Configuration | Requests | Purpose |
|---|---:|---|
| `MCRefund_small` | 1 | Safety and liveness; its graph is compared with the monitor |
| `MCRefund_pair` | 2 | Reduced domain; two requests compete for one budget; compared with the monitor |
| `MCRefund_safety` | 2 | Full domain, approval lifetime 2, safety |
| `MCRefund_liveness` | 2 | Full domain, approval lifetime 1, safety and liveness |
| `MCAccess_small` | 1 | Safety and liveness; compared with the monitor |
| `MCAccess_safety` | 2 | Safety |
| `MCOperations_small` | 1 | Safety and liveness; compared with the monitor |
| `MCOperations_pair` | 2 | Two work orders compete for one rig; safety and liveness; compared with the monitor |

Liveness costs more than safety, because TLC has to search the graph for bad cycles. That is why the
larger refund model checks liveness with a shorter lifetime.

## Read the output

- **Distinct states** counts states, **states generated** counts steps including repetitions.
- **Depth** is the length of the longest shortest path from an initial state.
- **0 states left on queue** means the exploration is complete. Without it, nothing was verified.
- **Fingerprint collision probability.** TLC stores hashes. The log contains its estimate of the chance
  that a state was missed; for these models it is negligible but not zero.

## Read a failure

A violation prints the property and a trace. The [counterexample analysis](counterexamples.md) contains 17
worked examples.

## How far to trust it

"Passed" means: in this finite model, with these constants, under these fairness assumptions. Three
requests or a longer lifetime are different models. The [inductive proofs](z3-runtime-verification.md#inductive-proofs)
close part of that gap for safety, but not for liveness.
