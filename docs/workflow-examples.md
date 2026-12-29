# Workflow examples

Three workflows with the same skeleton (propose, approve, act, finish) and a different hard part. All people, amounts and systems are
invented.

| | Refund agent | Access management | Operations workflow |
|---|---|---|---|
| Protected action | Pay a refund | Provision access | Start the rig |
| Hard part | Shared budget, at most once | Who may approve what; access must end | One rig, many work orders |
| Who approves | A reviewer who did not ask | Manager or security, never yourself | Supervisor |
| Typical attack | Swap the payee after approval | Swap the permission after approval | Start during maintenance |
| Run | `python examples/refund-agent/run.py` | `python examples/access-management/run.py` | `python examples/operations-workflow/run.py` |
| Details | [README](../examples/refund-agent/README.md) | [README](../examples/access-management/README.md) | [README](../examples/operations-workflow/README.md) |

## Access lifecycle

```mermaid
stateDiagram-v2
  [*] --> submitted: Submit
  submitted --> pending: Route
  pending --> approved: Approve
  pending --> rejected: Reject
  pending --> expired: Expire
  approved --> active: Provision
  approved --> rejected: Reject
  approved --> expired: Expire
  active --> revoked: Lapse or Revoke
```

## Maintenance lifecycle

```mermaid
stateDiagram-v2
  [*] --> requested: RequestWork
  requested --> authorized: Authorize
  requested --> rejected: Refuse
  requested --> expired: Expire
  authorized --> isolated: Isolate
  authorized --> rejected: Refuse
  authorized --> expired: Expire
  isolated --> in_progress: StartWork
  isolated --> aborted: Abort
  in_progress --> work_done: FinishWork
  work_done --> inspected: Inspect
  inspected --> closed: ReturnToService
```

The refund lifecycle is on the [architecture page](architecture.md#state-transitions).

## Output of the refund example

The complete, unedited output:

```text
Financial operations: customer refunds (simulated)
All people, amounts and systems are synthetic.

A small refund needs no approval, and it is paid only once
  ALLOWED refund-agent create            now validated
  ALLOWED refund-agent begin execute     now completed
  DENIED  refund-agent begin execute     The status must be validated or approved. This refund was already executed.

A sensitive refund waits for a reviewer
  ALLOWED refund-agent create            now pending
  DENIED  refund-agent begin execute     The status must be validated or approved. This amount needs an approval first.
  DENIED  refund-agent approve           Only a reviewer may do this. Nobody may approve their own request.
  ALLOWED alice        approve           now approved
  ALLOWED refund-agent begin execute     now completed

The agent changes the payee after the approval
  ALLOWED refund-agent create            now pending
  ALLOWED bob          approve           now approved
  ALLOWED refund-agent amend             now approved
  DENIED  refund-agent begin execute     The approval was given for different arguments.

Too large, rejected and expired refunds go nowhere
  ALLOWED refund-agent create            now rejected
  ALLOWED refund-agent create            now pending
  ALLOWED alice        reject            now rejected
  DENIED  refund-agent begin execute     The status must be validated or approved. This amount needs an approval first.
  ALLOWED refund-agent create            now pending
  ALLOWED alice        approve           now approved
  ... 16 simulated minutes pass
  DENIED  refund-agent begin execute     The status must be validated or approved. This amount needs an approval first.

Every decision matched the policy.
```
