# What formal verification can and cannot guarantee about AI agents

## What is guaranteed, and for what

| Statement | Holds for |
|---|---|
| The listed properties hold in every reachable state | The finite TLA+ configurations in `specs/`, as explored by TLC |
| Liveness properties hold | The same models, under the stated fairness assumptions |
| No allowed step breaks a safety invariant | The Z3 encoding, for any values and any number of requests, given the schema |
| The monitor agrees with the model | The compared states and parameters, nothing beyond them |

## What is not guaranteed

- **That the agent is safe, honest or useful.** It can still propose a pointless refund of 90, and the policy will allow it.
- **That the policy is right.** Verification compares a system with a specification. If the threshold is too high, the
  proofs still hold.
- **That the Python code is correct.** The proofs are about formulas. Parsing, SQLite, the operating system, the
  Z3 bindings and Z3 itself are trusted and only tested.
- **That the agent cannot go around the monitor.** An agent with direct access to the payment provider is not constrained.
- **Progress at runtime.** The monitor refuses; it does not act.

## Limits of this project

1. Three small synthetic workflows. Real processes have more states, and this approach needs somebody to write them down.
2. The API has no authentication. The caller names the actor. It is a local demo that binds to the loopback address.
3. A crash between commit and tool call leaves a request in `executing`. Nothing recovers it automatically.
4. Failed refunds keep their budget.
5. A maintenance order whose inspection fails has no way back to work. The model only knows a positive inspection.
6. The role of an approver is recorded when they approve. If they lose the role later, the approval stays valid.
7. The guard `provision.restricted_needs_security` exists only at runtime. In the model it is implied by `ApprovalMatches`.
8. In the maintenance model an operator can always act, so the deadlock check says little there.
9. The language model baseline uses two small local models, one prompt per workflow and no examples. It says nothing about
   larger models or better prompts.
10. The benchmark was written by the author of the rules. It is a regression test with a comparison, not an independent
    evaluation, and its perfect score does not establish security against independent attackers.
11. The maintenance example is **not** certified safety software and must not be used with real equipment.

12. Not every property has been shown to be able to fail. Thirteen of 33 are violated by a faulty variant, and guard ablation covers twelve more. Without
    either: `TypeOK` in all three models, `AtMostOnce` for access and maintenance, `ApprovedResolves`, and `EventuallyTerminal` for access and maintenance.
13. The latency numbers come from one laptop that was running other jobs during parts of the experiment.

## Common misunderstandings

**"The agent is formally verified."** No. Selected workflows around the agent are.

**"Model checking proves the code."** No. It verifies a model. The connection to the code is tested.

**"No counterexample means no bug."** Only within the model's bounds and assumptions, and only for the properties that somebody wrote down.
