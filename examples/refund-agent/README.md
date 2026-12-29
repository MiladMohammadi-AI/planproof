# Refund agent

Support agents that can issue refunds are attractive targets. A message from a customer can talk a language model into paying too
much, paying twice or paying somebody else. A reviewer helps only if the thing that is executed is the thing that was approved.

## Synthetic environment

One agent (`refund-agent`), two reviewers (`alice`, `bob`) and a viewer without rights. One refund may not exceed 500, amounts above
100 need an approval, the total budget is 2000, and approvals last 15 minutes. Paying is simulated: the tool returns a record and moves
nothing. All customers are invented.

## Formal model

[Refund.tla](../../specs/refund/Refund.tla), with finite instances in the same folder. Checked properties: `ApprovalRequired`, `SpendingLimit`, `RejectedNeverExecutes`, `ExpiredApprovalNeverUsed`, `AtMostOnce`, `RolesRespected`, `ApprovalBinding`, `ValidTransitions`, and for liveness `EventuallyTerminal` and `ApprovedResolves`.

```mermaid
stateDiagram-v2
  [*] --> created
  created --> validated
  created --> rejected
  validated --> created: amended
  validated --> pending: sensitive
  validated --> executing: small amount
  validated --> rejected
  pending --> approved
  pending --> rejected
  pending --> expired
  approved --> executing
  approved --> rejected: withdrawn
  approved --> expired
  executing --> completed
  executing --> failed
```

## Results

| Configuration | Distinct states | Depth | Seconds | Result |
|---|---:|---:|---:|---|
| [MCRefund_small.cfg](../../specs/refund/MCRefund_small.cfg) | 514 | 9 | 3.3 | passed |
| [MCRefund_pair.cfg](../../specs/refund/MCRefund_pair.cfg) | 5,892 | 15 | 5.9 | passed |
| [MCRefund_safety.cfg](../../specs/refund/MCRefund_safety.cfg) | 254,980 | 16 | 9.0 | passed |
| [MCRefund_liveness.cfg](../../specs/refund/MCRefund_liveness.cfg) | 148,240 | 15 | 26.1 | passed |

All reachable states of these finite models were explored. Every listed property holds in them. Faulty variants of this model are in
[counterexamples/refund](../../counterexamples/refund).

## Demonstration

A small refund is paid once and only once. A large one waits for a reviewer. The agent then changes the payee of an approved refund and is
refused. Refunds that are too large, rejected or expired go nowhere.

![Workflow explorer](../../screenshots/explorer.png)

## Run it

```
python examples/refund-agent/run.py
```

The script needs the installed package and no server. It uses a temporary database, prints every decision, and ends
with exit code 1 if a decision differs from the policy.

To repeat the model checks:

```
planproof check --only MCRefund_small MCRefund_pair MCRefund_safety MCRefund_liveness
```

## Limitations

- A failed payment keeps its budget reserved.
- Several small refunds to the same customer are allowed until the budget is spent. The policy has no rule about splitting.
- The agent can propose refunds that make no sense. The workflow limits the damage, not the judgement.

More in [docs/limitations.md](../../docs/limitations.md).
