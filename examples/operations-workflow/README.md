# Operations workflow

An agent that starts equipment must never do so while somebody is working on it. The pattern behind this, lockout and tagout, is easy to
describe and easy to get wrong when several work orders share one machine.

## Synthetic environment

One invented test rig, an agent with the operator role (`ops-agent`), a technician (`tom`), two inspectors (`ines`, `ivan`) and a supervisor
(`sue`). There is no connection to any device. **This is an illustration and not certified safety software.**

## Formal model

[Operations.tla](../../specs/operations/Operations.tla), with finite instances in the same folder. Checked properties: `WorkOnlyWhenIsolated`, `WorkRequiresAuthorization`, `OperateOnlyWhenReady`, `IndependentInspection`, `AtMostOnce`, `RefusedNeverStarts`, `ValidTransitions`, and for liveness `EventuallyTerminal` and `LockAlwaysReleased`.

```mermaid
stateDiagram-v2
  [*] --> requested
  requested --> authorized
  requested --> rejected
  requested --> expired
  authorized --> isolated: lock and power off
  authorized --> rejected
  authorized --> expired
  isolated --> in_progress
  isolated --> aborted: unlock and power on
  in_progress --> work_done
  work_done --> inspected
  inspected --> closed: unlock and power on
```

## Results

| Configuration | Distinct states | Depth | Seconds | Result |
|---|---:|---:|---:|---|
| [MCOperations_small.cfg](../../specs/operations/MCOperations_small.cfg) | 113 | 12 | 3.3 | passed |
| [MCOperations_pair.cfg](../../specs/operations/MCOperations_pair.cfg) | 5,964 | 17 | 6.3 | passed |

All reachable states of these finite models were explored. Every listed property holds in them. Faulty variants of this model are in
[counterexamples/operations](../../counterexamples/operations).

## Demonstration

The rig is running, so it cannot be locked out. After the agent stops it, the work begins, and the agent can no longer start the rig. The person who did
the work cannot inspect it. After an independent inspection the rig returns to service.

![Workflow explorer](../../screenshots/explorer-operations.png)

## Run it

```
python examples/operations-workflow/run.py
```

The script needs the installed package and no server. It uses a temporary database, prints every decision, and ends
with exit code 1 if a decision differs from the policy.

To repeat the model checks:

```
planproof check --only MCOperations_small MCOperations_pair
```

## Limitations

- An inspection can only succeed. There is no way back to rework.
- Liveness assumes that the crew does not walk away from an isolated rig.
- Real lockout procedures involve physical locks and several people. None of that is modelled.

More in [docs/limitations.md](../../docs/limitations.md).
