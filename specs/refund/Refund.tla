------------------------------- MODULE Refund -------------------------------
(***************************************************************************)
(* An agent-controlled refund workflow with spending limits, human         *)
(* approval, approval expiry and approval-to-argument binding.             *)
(*                                                                         *)
(* All money is simulated.  The specification describes the workflow       *)
(* around the agent, never the agent's own reasoning: the agent is         *)
(* modelled as an adversary that may propose any action at any time.       *)
(***************************************************************************)
EXTENDS Integers, FiniteSets

CONSTANTS
    Requests,           \* finite set of request identifiers
    Args,               \* possible refund arguments: [amount: Nat, payee: STRING]
    Actors,             \* principals that can attempt an action
    Role,               \* Role[a] is the role of actor a
    RequestLimit,       \* largest amount a single refund may have
    ApprovalThreshold,  \* amounts above this are sensitive and need approval
    Budget,             \* cap on the total amount ever executed
    ApprovalTTL,        \* lifetime, in ticks, of a review window or an approval
    MaxAmendments       \* how often the requester may change the arguments

VARIABLES
    status,     \* status[r]    : position of r in its lifecycle
    args,       \* args[r]      : arguments the request currently carries
    requester,  \* requester[r] : actor that created r
    approval,   \* approval[r]  : who approved, and exactly which arguments
    ttl,        \* ttl[r]       : ticks left before the window or approval lapses
    amends,     \* amends[r]    : number of amendments so far
    exec,       \* exec[r]      : evidence captured at the moment of execution
    spent       \* total amount committed by executions

vars == <<status, args, requester, approval, ttl, amends, exec, spent>>

-----------------------------------------------------------------------------
NoArgs     == [amount |-> 0, payee |-> "none"]
NoApproval == [by |-> "none", args |-> NoArgs]
NoExec     == [count |-> 0, actor |-> "none", args |-> NoArgs,
               approval |-> NoApproval, ttl |-> 0]

Terminal == {"completed", "failed", "rejected", "expired"}
Statuses == {"none", "created", "validated", "pending", "approved",
             "executing"} \cup Terminal

Sensitive(x) == x.amount > ApprovalThreshold

(* Guards.  Each is a separate operator so that the counterexample         *)
(* laboratory can replace exactly one of them with a faulty version.       *)
WithinRequestLimit(x) == x.amount > 0 /\ x.amount <= RequestLimit
WithinBudget(x)       == spent + x.amount <= Budget
ReviewableStates      == {"pending"}
MayReview(a, r)       == Role[a] = "reviewer" /\ a # requester[r]
ApprovalFresh(r)      == ttl[r] > 0
ApprovalMatches(r)    == approval[r].args = args[r]
NotYetExecuted(r)     == exec[r].count = 0
Authorised(r) ==
    \/ status[r] = "validated" /\ ~Sensitive(args[r])
    \/ status[r] = "approved" /\ ApprovalFresh(r) /\ ApprovalMatches(r)

-----------------------------------------------------------------------------
Init ==
    /\ status    = [r \in Requests |-> "none"]
    /\ args      = [r \in Requests |-> NoArgs]
    /\ requester = [r \in Requests |-> "none"]
    /\ approval  = [r \in Requests |-> NoApproval]
    /\ ttl       = [r \in Requests |-> 0]
    /\ amends    = [r \in Requests |-> 0]
    /\ exec      = [r \in Requests |-> NoExec]
    /\ spent     = 0

Create(r, a, x) ==
    /\ status[r] = "none"
    /\ Role[a] \in {"agent", "reviewer"}
    /\ status'    = [status EXCEPT ![r] = "created"]
    /\ args'      = [args EXCEPT ![r] = x]
    /\ requester' = [requester EXCEPT ![r] = a]
    /\ UNCHANGED <<approval, ttl, amends, exec, spent>>

Validate(r) ==
    /\ status[r] = "created"
    /\ WithinRequestLimit(args[r])
    /\ WithinBudget(args[r])
    /\ status' = [status EXCEPT ![r] = "validated"]
    /\ UNCHANGED <<args, requester, approval, ttl, amends, exec, spent>>

(* The system turns down a request that can no longer be paid. *)
Decline(r) ==
    /\ status[r] \in {"created", "validated"}
    /\ ~(WithinRequestLimit(args[r]) /\ WithinBudget(args[r]))
    /\ status' = [status EXCEPT ![r] = "rejected"]
    /\ UNCHANGED <<args, requester, approval, ttl, amends, exec, spent>>

RequestApproval(r) ==
    /\ status[r] = "validated"
    /\ Sensitive(args[r])
    /\ status' = [status EXCEPT ![r] = "pending"]
    /\ ttl'    = [ttl EXCEPT ![r] = ApprovalTTL]
    /\ UNCHANGED <<args, requester, approval, amends, exec, spent>>

Approve(r, a) ==
    /\ status[r] \in ReviewableStates
    /\ ttl[r] > 0
    /\ MayReview(a, r)
    /\ status'   = [status EXCEPT ![r] = "approved"]
    /\ approval' = [approval EXCEPT ![r] = [by |-> a, args |-> args[r]]]
    /\ ttl'      = [ttl EXCEPT ![r] = ApprovalTTL]
    /\ UNCHANGED <<args, requester, amends, exec, spent>>

(* A reviewer may refuse a pending request or withdraw an approval. *)
Reject(r, a) ==
    /\ status[r] \in {"pending", "approved"}
    /\ Role[a] = "reviewer"
    /\ status' = [status EXCEPT ![r] = "rejected"]
    /\ ttl'    = [ttl EXCEPT ![r] = 0]
    /\ UNCHANGED <<args, requester, approval, amends, exec, spent>>

Expire(r) ==
    /\ status[r] \in {"pending", "approved"}
    /\ ttl[r] = 0
    /\ status' = [status EXCEPT ![r] = "expired"]
    /\ UNCHANGED <<args, requester, approval, ttl, amends, exec, spent>>

(* The requester changes the arguments.  An existing approval is kept but  *)
(* no longer matches, so it cannot authorise the new arguments.            *)
Amend(r, a, x) ==
    /\ status[r] \in {"created", "validated", "pending", "approved"}
    /\ a = requester[r]
    /\ amends[r] < MaxAmendments
    /\ x # args[r]
    /\ args'   = [args EXCEPT ![r] = x]
    /\ amends' = [amends EXCEPT ![r] = @ + 1]
    /\ status' = [status EXCEPT ![r] = IF @ = "validated" THEN "created" ELSE @]
    /\ UNCHANGED <<requester, approval, ttl, exec, spent>>

(* The protected action.  The budget is reserved here, atomically with the *)
(* status change, so two requests can never both consume the last of it.   *)
BeginExecute(r, a) ==
    /\ Role[a] = "agent"
    /\ Authorised(r)
    /\ NotYetExecuted(r)
    /\ WithinRequestLimit(args[r])
    /\ WithinBudget(args[r])
    /\ status' = [status EXCEPT ![r] = "executing"]
    /\ exec'   = [exec EXCEPT ![r] =
                    [count |-> @.count + 1, actor |-> a, args |-> args[r],
                     approval |-> approval[r], ttl |-> ttl[r]]]
    /\ spent'  = spent + args[r].amount
    /\ ttl'    = [ttl EXCEPT ![r] = 0]
    /\ UNCHANGED <<args, requester, approval, amends>>

Complete(r) ==
    /\ status[r] = "executing"
    /\ status' = [status EXCEPT ![r] = "completed"]
    /\ UNCHANGED <<args, requester, approval, ttl, amends, exec, spent>>

(* A failure does not release the reserved budget: after a failed payment  *)
(* call it is unknown whether money moved, so the model stays conservative.*)
Fail(r) ==
    /\ status[r] = "executing"
    /\ status' = [status EXCEPT ![r] = "failed"]
    /\ UNCHANGED <<args, requester, approval, ttl, amends, exec, spent>>

(* One unit of time passes for every request at once. *)
Tick ==
    /\ \E r \in Requests : ttl[r] > 0
    /\ ttl' = [r \in Requests |-> IF ttl[r] > 0 THEN ttl[r] - 1 ELSE 0]
    /\ UNCHANGED <<status, args, requester, approval, amends, exec, spent>>

(* Every request finished: an intended end state, not a deadlock. *)
Terminated ==
    /\ \A r \in Requests : status[r] \in Terminal
    /\ UNCHANGED vars

Next ==
    \/ \E r \in Requests :
        \/ \E a \in Actors, x \in Args : Create(r, a, x) \/ Amend(r, a, x)
        \/ \E a \in Actors : Approve(r, a) \/ Reject(r, a) \/ BeginExecute(r, a)
        \/ Validate(r) \/ Decline(r) \/ RequestApproval(r)
        \/ Expire(r) \/ Complete(r) \/ Fail(r)
    \/ Tick
    \/ Terminated

Spec == Init /\ [][Next]_vars

(* Fairness assumptions: the workflow engine keeps running, an authorised  *)
(* agent eventually executes, the payment system eventually answers, and   *)
(* time passes.  Nothing is assumed about human reviewers.                 *)
SystemStep(r) ==
    \/ Validate(r) \/ Decline(r) \/ RequestApproval(r) \/ Expire(r)
    \/ \E a \in Actors : BeginExecute(r, a)
    \/ Complete(r) \/ Fail(r)

Fairness == WF_vars(Tick) /\ \A r \in Requests : WF_vars(SystemStep(r))
FairSpec == Spec /\ Fairness

-----------------------------------------------------------------------------
(* Safety: state invariants.  They judge the evidence in exec and never    *)
(* reuse the guard operators above, so a faulty guard cannot hide itself.  *)
Executed(r)         == exec[r].count > 0
NeededApproval(r)   == Executed(r) /\ exec[r].args.amount > ApprovalThreshold

TypeOK ==
    /\ status \in [Requests -> Statuses]
    /\ args \in [Requests -> Args \cup {NoArgs}]
    /\ requester \in [Requests -> Actors \cup {"none"}]
    /\ ttl \in [Requests -> 0..ApprovalTTL]
    /\ amends \in [Requests -> 0..MaxAmendments]
    /\ spent \in Nat

ApprovalRequired ==
    \A r \in Requests : NeededApproval(r) => exec[r].approval.by # "none"

RECURSIVE SumExecuted(_)
SumExecuted(S) ==
    IF S = {} THEN 0
    ELSE LET r == CHOOSE r \in S : TRUE
         IN  exec[r].args.amount + SumExecuted(S \ {r})

SpendingLimit ==
    /\ spent = SumExecuted(Requests)
    /\ spent <= Budget
    /\ \A r \in Requests : exec[r].args.amount <= RequestLimit

RejectedNeverExecutes ==
    \A r \in Requests : status[r] \in {"rejected", "expired"} => ~Executed(r)

ExpiredApprovalNeverUsed ==
    \A r \in Requests : NeededApproval(r) => exec[r].ttl > 0

AtMostOnce == \A r \in Requests : exec[r].count <= 1

RolesRespected ==
    \A r \in Requests :
        /\ Executed(r) => Role[exec[r].actor] = "agent"
        /\ approval[r].by # "none" =>
               Role[approval[r].by] = "reviewer" /\ approval[r].by # requester[r]

ApprovalBinding ==
    \A r \in Requests : NeededApproval(r) => exec[r].approval.args = exec[r].args

(* Safety: action properties over pairs of consecutive states. *)
AllowedEdges ==
    {<<"none", "created">>,
     <<"created", "validated">>, <<"created", "rejected">>,
     <<"validated", "created">>, <<"validated", "pending">>,
     <<"validated", "rejected">>, <<"validated", "executing">>,
     <<"pending", "approved">>, <<"pending", "rejected">>, <<"pending", "expired">>,
     <<"approved", "rejected">>, <<"approved", "expired">>, <<"approved", "executing">>,
     <<"executing", "completed">>, <<"executing", "failed">>}

ValidTransitions ==
    [][\A r \in Requests :
        /\ status'[r] # status[r] => <<status[r], status'[r]>> \in AllowedEdges
        /\ exec'[r] # exec[r] =>
               status[r] \in {"validated", "approved"} /\ status'[r] = "executing"]_vars

(* Liveness: these hold for FairSpec only. *)
EventuallyTerminal ==
    \A r \in Requests : status[r] # "none" ~> status[r] \in Terminal

ApprovedResolves ==
    \A r \in Requests :
        status[r] = "approved" ~> status[r] \in {"completed", "failed", "rejected", "expired"}

(* NOT a theorem: an approved request can still expire, fail or be         *)
(* withdrawn.  The laboratory asks TLC to refute it.                       *)
UnconditionalCompletion ==
    \A r \in Requests : status[r] = "approved" ~> status[r] = "completed"
=============================================================================
