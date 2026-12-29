# Access management

IT assistants that grant access are useful and dangerous. Typical failures are approving your own request, using a harmless approval for a
powerful permission, and access that is never removed.

## Synthetic environment

An assistant (`it-assistant`), an employee (`emma`), a manager (`max`) and two security engineers (`sara`, `omar`). Four permissions, of which
`prod.admin` and `payroll.write` are restricted. Approvals last 30 minutes and grants last one hour. Granting is simulated.

## Formal model

[Access.tla](../../specs/access/Access.tla), with finite instances in the same folder. Checked properties: `GrantRequiresApproval`, `RestrictedNeedsSecurity`, `SeparationOfDuties`, `ApprovalBinding`, `ExpiredApprovalNeverUsed`, `AtMostOnce`, `OnlyAssistantProvisions`, `RejectedNeverActive`, `ValidTransitions`, and for liveness `EventuallyTerminal` and `NoStandingAccess`.

```mermaid
stateDiagram-v2
  [*] --> submitted
  submitted --> pending
  pending --> approved
  pending --> rejected
  pending --> expired
  approved --> active
  approved --> rejected: withdrawn
  approved --> expired
  active --> revoked: lapsed or revoked
```

## Results

| Configuration | Distinct states | Depth | Seconds | Result |
|---|---:|---:|---:|---|
| [MCAccess_small.cfg](../../specs/access/MCAccess_small.cfg) | 502 | 9 | 2.6 | passed |
| [MCAccess_safety.cfg](../../specs/access/MCAccess_safety.cfg) | 123,201 | 13 | 6.0 | passed |

All reachable states of these finite models were explored. Every listed property holds in them. Faulty variants of this model are in
[counterexamples/access](../../counterexamples/access).

## Demonstration

A manager approves a standard permission. The same manager cannot approve a restricted one, and a security engineer cannot approve their own
request. A request that is changed from `wiki.read` to a restricted permission after the approval is refused. After an hour all access is gone.

![Workflow explorer](../../screenshots/explorer-access.png)

## Run it

```
python examples/access-management/run.py
```

The script needs the installed package and no server. It uses a temporary database, prints every decision, and ends
with exit code 1 if a decision differs from the policy.

To repeat the model checks:

```
planproof check --only MCAccess_small MCAccess_safety
```

## Limitations

- Liveness was checked for one request (`MCAccess_small`), safety for two.
- The role of an approver is recorded at the time of approval.
- Removal needs the engine to run. The demo has no background scheduler.

More in [docs/limitations.md](../../docs/limitations.md).
