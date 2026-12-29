# TLA+ tutorial: how to model agent behaviour

This page walks through [Refund.tla](../specs/refund/Refund.tla) from the first line to the last. Open
the file next to it. The other two modules follow the same plan and are covered at the end.

## The syntax you need

| TLA+ | Meaning |
|---|---|
| `==` | is defined as |
| `/\`, `\/`, `~` | and, or, not |
| `=>` | implies |
| `#` | is not equal to |
| `\in`, `\cup`, `\subseteq` | element of, union, subset |
| `\A x \in S : P` | P holds for all x in S |
| `\E x \in S : P` | P holds for at least one x in S |
| `[r \in S \|-> e]` | the function that maps each r in S to e |
| `[a \|-> 1, b \|-> 2]` | a record with the fields a and b |
| `[f EXCEPT ![r] = e]` | f, but with the value e at r; `@` is the old value |
| `<<a, b>>` | a tuple |
| `x'` | the value of x after the step |
| `UNCHANGED x` | `x' = x` |
| `[][A]_v` | every step is an A step or leaves v unchanged |
| `WF_v(A)` | weak fairness: if A stays possible, it happens |
| `P ~> Q` | P leads to Q |

An indented list of `/\` lines is one conjunction. No semicolons, no order of execution: an action is a
formula that is true or false for a pair of states.

## Header and constants

`MODULE Refund` names the module. The comment states the most important modelling decision: the agent
is an adversary. `EXTENDS Integers, FiniteSets` imports arithmetic and operations on sets.

`CONSTANTS` are the parameters of the model. The module does not fix them; a configuration file does.

- `Requests`: identifiers of the refunds that can exist.
- `Args`: the possible arguments, records with an amount and a payee.
- `Actors` and `Role`: who can act, and which role each one has.
- `RequestLimit`, `ApprovalThreshold`, `Budget`: the three money rules.
- `ApprovalTTL`: how many clock ticks a review window or an approval lasts.
- `MaxAmendments`: how often the arguments may change. It also keeps the state space finite.

## Variables

- `status[r]`: position in the lifecycle.
- `args[r]`: the arguments the request carries *now*.
- `requester[r]`: who created it.
- `approval[r]`: who approved it, and for *which* arguments.
- `ttl[r]`: remaining lifetime. The model counts down instead of storing timestamps, because absolute
  time would make the state space infinite.
- `amends[r]`: number of changes so far.
- `exec[r]`: evidence copied at the moment of execution.
- `spent`: total amount committed.

`vars` collects all of them, for use in `[Next]_vars` and `UNCHANGED vars`.

## Constants of the module

`NoArgs`, `NoApproval` and `NoExec` are the empty values. `Terminal` lists the states without a way
out: completed, failed, rejected, expired. `Statuses` adds the others. `Sensitive(x)` says when an
amount needs approval: strictly above the threshold.

## Guards as separate operators

Each guard has its own name so that the laboratory can replace exactly one.

- `WithinRequestLimit(x)`: the amount is positive and within the limit for one refund.
- `WithinBudget(x)`: what is already spent plus this amount fits the budget. This guard reads a
  variable that all requests share, so it is where races would show.
- `ReviewableStates`: only pending refunds can be approved.
- `MayReview(a, r)`: a reviewer, and not the requester.
- `ApprovalFresh(r)`: there is lifetime left.
- `ApprovalMatches(r)`: the approved arguments equal the current ones. This is the *binding*.
- `NotYetExecuted(r)`: the evidence counter is zero.
- `Authorised(r)`: either a validated refund that is not sensitive, or an approved one that is fresh
  and matches.

## Init and the actions

`Init` gives every variable its empty value. There is exactly one initial state.

Every action lists its guards first and then the new value of **every** variable. A variable that is
not mentioned could take any value, so `UNCHANGED` is not decoration.

| Action | Guards | Effect |
|---|---|---|
| `Create(r, a, x)` | r does not exist; a is an agent or a reviewer | stores arguments and requester |
| `Validate(r)` | created; both limits hold | `validated` |
| `Decline(r)` | created or validated; a limit is broken | `rejected` |
| `RequestApproval(r)` | validated and sensitive | `pending`, review window opens |
| `Approve(r, a)` | reviewable; window open; `MayReview` | `approved`, stores approver **and arguments**, lifetime restarts |
| `Reject(r, a)` | pending or approved; a reviewer | `rejected`; this also withdraws an approval |
| `Expire(r)` | pending or approved; no lifetime left | `expired` |
| `Amend(r, a, x)` | not finished; a is the requester; amendments left; x is different | new arguments; a validated refund goes back to `created` |
| `BeginExecute(r, a)` | agent; `Authorised`; not executed; both limits | `executing`, evidence, budget reserved, lifetime cleared |
| `Complete(r)`, `Fail(r)` | executing | `completed` or `failed` |

Three details deserve attention.

- `Amend` keeps the approval. The old approval stays in the state but no longer matches. Amending back
  makes it match again, which is correct: a human approved exactly those arguments.
- `BeginExecute` changes the status and the budget in **one** step. Two steps would allow two refunds to
  pass the same budget check.
- `Fail` does not give the budget back. After a failed payment call nobody knows whether money moved.

`Tick` lets one unit of time pass for every request at once. Its guard stops the clock when nothing is
waiting, which avoids useless states.

`Terminated` allows a step that changes nothing once all requests are finished. TLC reports a state
without successors as a deadlock, and this action marks the intended end. Any *other* dead end is still
reported.

## Next and Spec

`Next` is the disjunction of all actions over all requests, actors and arguments. This is where the agent
becomes an adversary: whatever the guards allow can happen, in any order.

`Spec == Init /\ [][Next]_vars` reads: start in `Init`, and every step is a `Next` step or changes
nothing.

## Fairness

`SystemStep(r)` collects the steps the engine and the agent take on their own. `Approve` and `Reject`
are missing on purpose: nothing is assumed about people. `Fairness` says that time passes and that each
request's system steps are not postponed forever. `FairSpec` adds this to `Spec`. Only liveness needs it.

## Properties

`Executed(r)` and `NeededApproval(r)` read only the evidence. The invariants never use the guard
operators. If they did, a faulty guard would make its own invariant agree with it.

- `TypeOK`: every variable stays in its domain.
- `ApprovalRequired`: a sensitive execution has an approver in its evidence.
- `SumExecuted(S)`: recursive sum of all executed amounts. `SpendingLimit` compares it with `spent`, then
  with the budget, and checks the limit for each refund.
- `RejectedNeverExecutes`: rejected and expired refunds have no evidence of execution.
- `ExpiredApprovalNeverUsed`: the lifetime at execution was positive.
- `AtMostOnce`: the counter never exceeds one.
- `RolesRespected`: an agent executed; an independent reviewer approved.
- `ApprovalBinding`: approved arguments equal executed arguments.
- `AllowedEdges` and `ValidTransitions`: a safety property about steps. The status only moves along listed
  edges, and evidence appears only on the way into `executing`.
- `EventuallyTerminal`: what was created reaches a terminal state.
- `ApprovedResolves`: what was approved completes, fails, is withdrawn or expires.
- `UnconditionalCompletion`: **not a theorem**. Approved does not imply completed, and the laboratory
  lets TLC refute it.

## The finite instance

[MCRefund.tla](../specs/refund/MCRefund.tla) extends the module with concrete values: one agent, two
reviewers and four arguments. The arguments were chosen to separate the rules: a small amount, a
sensitive one, the same amount for a different payee, and one above the limit. `MCPairArgs` and
`MCPairActors` are a smaller domain in which two requests still compete for one budget.

A configuration such as `MCRefund_safety.cfg` names the specification, assigns the constants
(`<-` substitutes a definition) and lists what to check. `CHECK_DEADLOCK TRUE` is explicit in each file.

## Access.tla

The same pattern with three differences.

- `Permissions` and `Restricted`; `ASSUME` states that restricted permissions are permissions.
  `RoleMayApprove` depends on the permission, so an approval for the wrong permission is dangerous.
- Two lifetimes, `ApprovalTTL` and `GrantTTL`. `MaxTTL` is the larger one, for `TypeOK`.
- Success is not final. `active` leads to `revoked` through `Lapse` (time) or `Revoke` (security).
  `NoStandingAccess` states that access always ends.

`Submit`, `Route`, `Approve`, `Reject`, `Expire`, `Amend` and `Provision` play the roles of the refund
actions. `Provision` stores the evidence in `grant`. `Amend` does not reset the status, because there is
no validation step that would have to run again.

## Operations.tla

Work orders share one physical thing, the rig. Four variables have a single value for the whole system:
`energized`, `lock`, `ready` and `operating`. `orderVars` and `rigVars` group the variables.

- `RequestWork`, `Authorize`, `Refuse` and `Expire` mirror the approval part.
- `Isolate` takes the lock and removes power in one step; `RigFree` demands that nothing runs.
- `StartWork` needs a fresh authorization and an isolated rig, stores evidence and marks the rig not ready.
- `Abort` leaves before any work happened and restores power.
- `FinishWork`, `Inspect` and `ReturnToService` close the order. `MayInspect` excludes the technician.
- `StartOperation` and `StopOperation` belong to the agent and touch only `operating`.

Two things are different on purpose. There is no `Terminated` action, because the operator can always start
or stop, so the deadlock check says little and liveness carries the weight. And `CrewFairness` assumes
that the crew does not walk away from an isolated rig. `NoCrewSpec` drops that assumption, and TLC
answers with a lockout that is never released.

## Try it

1. Change `ApprovalThreshold` in a copy of `MCRefund_small.cfg` and predict the number of states.
2. Remove the `ApprovalMatches` line and predict the trace before running TLC.
3. Write an invariant that says "a completed refund has a positive amount", add it to the configuration
   and check it.

The [learning guide](LEARNING_GUIDE.md) continues from here.
