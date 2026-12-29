# Safety properties

A safety property says that something bad never happens. All of them were checked by TLC on the finite models.
All except `TypeOK` were also proved inductively for the Z3 rules. The exact locations, tests and protecting guards
are in the [traceability matrix](TRACEABILITY.md).

## Refunds

| Property | Meaning |
|---|---|
| `ApprovalRequired` | A refund above the threshold never executes without an approval |
| `SpendingLimit` | Executed refunds add up to `spent`, which stays within the budget; no refund exceeds its limit |
| `RejectedNeverExecutes` | A rejected or expired refund has never been executed |
| `ExpiredApprovalNeverUsed` | The approval was valid at the moment of execution |
| `AtMostOnce` | No refund executes twice |
| `RolesRespected` | Only the agent executes; only an independent reviewer approves |
| `ApprovalBinding` | Executed amount and payee are the approved ones |
| `ValidTransitions` | Each status change follows the lifecycle |

## Access requests

| Property | Meaning |
|---|---|
| `GrantRequiresApproval` | No access without an approval |
| `RestrictedNeedsSecurity` | Restricted permissions only with an approval from security |
| `SeparationOfDuties` | Nobody approves their own request |
| `ApprovalBinding` | The granted permission is the approved one |
| `ExpiredApprovalNeverUsed` | The approval was valid when access was provisioned |
| `AtMostOnce` | Provisioned at most once |
| `OnlyAssistantProvisions` | Only the assistant role provisions |
| `RejectedNeverActive` | Rejected or expired requests never became access |
| `ValidTransitions` | Each status change follows the lifecycle |

## Rig maintenance

| Property | Meaning |
|---|---|
| `WorkOnlyWhenIsolated` | Work happens only while its order holds the lockout and the rig has no power |
| `WorkRequiresAuthorization` | Work starts only under a valid authorization |
| `OperateOnlyWhenReady` | The rig runs only when ready, powered, unlocked and nobody works on it |
| `IndependentInspection` | Work closes only after an inspection by somebody else |
| `AtMostOnce` | An order starts at most once |
| `RefusedNeverStarts` | Refused, expired or aborted work never started |
| `ValidTransitions` | Each status change follows the lifecycle |

## One detail about SpendingLimit

The TLA+ property compares `spent` with the sum over all requests. The Z3 invariant bounds the total and each single
refund, but it does not contain the sum, because the encoding looks at two arbitrary requests at a time. The equality is
therefore checked by TLC for two requests and tested at runtime, and it is not part of the inductive proof.

## How to write a good safety property

- State it about evidence, not about guards.
- Make sure it can fail: break the model and watch it.
- Keep it short enough that somebody from the business can confirm it.
