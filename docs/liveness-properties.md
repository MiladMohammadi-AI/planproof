# Liveness properties

A liveness property says that something good eventually happens. It can only be judged on infinite behaviours, and it
always depends on fairness assumptions.

| Workflow | Property | Meaning | Assumptions |
|---|---|---|---|
| Refund | `EventuallyTerminal` | Every created refund reaches a terminal state | Time passes; the engine and the agent take their enabled steps |
| Refund | `ApprovedResolves` | Every approved refund completes, fails, is withdrawn or expires | The same |
| Access | `EventuallyTerminal` | Every request reaches a terminal state | Time passes; the engine and the assistant act |
| Access | `NoStandingAccess` | Active access is always removed again | The same |
| Rig | `EventuallyTerminal` | Every work order reaches a terminal state | Time passes; **the crew does not walk away** |
| Rig | `LockAlwaysReleased` | Every lockout is released | The same |

## Nothing is assumed about reviewers

A human may never answer. The refund and access models therefore make no fairness assumption about `Approve` and
`Reject`. Requests still terminate, because the review window closes. This is why "every request is eventually
*completed*" is not claimed. It is false, and the variant
[UnconditionalCompletion](counterexamples.md#unconditionalcompletion) shows it.

## Two failures worth studying

- [NoClockFairness](counterexamples.md#noclockfairness): without the assumption that time passes, a request waits forever.
- [ForgottenLapse](counterexamples.md#forgottenlapse): access is never removed. Every single state looks fine, so all
  invariants pass. Only a liveness property notices.

## Not enforced at runtime

The monitor can refuse a step, but it cannot make anybody act. At runtime, progress depends on the engine calling
`settle`. In the demo this happens after proposals and when the simulated clock moves. There is no background scheduler, so an idle
server does not expire requests on its own. An expired approval is still refused, because the remaining lifetime is
computed from the clock at decision time.
