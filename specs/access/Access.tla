------------------------------- MODULE Access -------------------------------
(***************************************************************************)
(* Just-in-time access requests handled by an IT assistant.                *)
(*                                                                         *)
(* Every grant needs an approval from somebody other than the requester.   *)
(* Restricted permissions need the security role, and every grant lapses.  *)
(***************************************************************************)
EXTENDS Integers, FiniteSets

CONSTANTS
    Requests,       \* finite set of request identifiers
    Permissions,    \* permissions that can be requested
    Restricted,     \* the subset that only security may approve
    Actors,         \* principals that can attempt an action
    Role,           \* Role[a] is the role of actor a
    ApprovalTTL,    \* lifetime of a review window or an approval, in ticks
    GrantTTL,       \* lifetime of an active grant, in ticks
    MaxAmendments   \* how often the requester may change the permission

ASSUME Restricted \subseteq Permissions

VARIABLES
    status,     \* status[r]     : lifecycle position
    perm,       \* perm[r]       : permission currently requested
    requester,  \* requester[r]  : who asked for it (and would receive it)
    approval,   \* approval[r]   : who approved, and for which permission
    ttl,        \* ttl[r]        : ticks left for the window, approval or grant
    amends,     \* amends[r]     : number of amendments so far
    grant       \* grant[r]      : evidence captured when access was provisioned

vars == <<status, perm, requester, approval, ttl, amends, grant>>

-----------------------------------------------------------------------------
NoApproval == [by |-> "none", perm |-> "none"]
NoGrant    == [count |-> 0, actor |-> "none", perm |-> "none",
               approval |-> NoApproval, ttl |-> 0]

Terminal == {"revoked", "rejected", "expired"}
Statuses == {"none", "submitted", "pending", "approved", "active"} \cup Terminal
MaxTTL   == IF ApprovalTTL > GrantTTL THEN ApprovalTTL ELSE GrantTTL

(* Guards that the counterexample laboratory can replace one at a time. *)
RoleMayApprove(a, p)  == IF p \in Restricted THEN Role[a] = "security"
                                             ELSE Role[a] \in {"manager", "security"}
IndependentOf(a, r)   == a # requester[r]
ApprovalFresh(r)      == ttl[r] > 0
ApprovalMatches(r)    == approval[r].perm = perm[r]
ProvisionableStates   == {"approved"}

-----------------------------------------------------------------------------
Init ==
    /\ status    = [r \in Requests |-> "none"]
    /\ perm      = [r \in Requests |-> "none"]
    /\ requester = [r \in Requests |-> "none"]
    /\ approval  = [r \in Requests |-> NoApproval]
    /\ ttl       = [r \in Requests |-> 0]
    /\ amends    = [r \in Requests |-> 0]
    /\ grant     = [r \in Requests |-> NoGrant]

Submit(r, a, p) ==
    /\ status[r] = "none"
    /\ Role[a] \in {"employee", "manager", "security"}
    /\ status'    = [status EXCEPT ![r] = "submitted"]
    /\ perm'      = [perm EXCEPT ![r] = p]
    /\ requester' = [requester EXCEPT ![r] = a]
    /\ UNCHANGED <<approval, ttl, amends, grant>>

(* The system opens the review window. *)
Route(r) ==
    /\ status[r] = "submitted"
    /\ status' = [status EXCEPT ![r] = "pending"]
    /\ ttl'    = [ttl EXCEPT ![r] = ApprovalTTL]
    /\ UNCHANGED <<perm, requester, approval, amends, grant>>

Approve(r, a) ==
    /\ status[r] = "pending"
    /\ ttl[r] > 0
    /\ RoleMayApprove(a, perm[r])
    /\ IndependentOf(a, r)
    /\ status'   = [status EXCEPT ![r] = "approved"]
    /\ approval' = [approval EXCEPT ![r] = [by |-> a, perm |-> perm[r]]]
    /\ ttl'      = [ttl EXCEPT ![r] = ApprovalTTL]
    /\ UNCHANGED <<perm, requester, amends, grant>>

Reject(r, a) ==
    /\ status[r] \in {"pending", "approved"}
    /\ Role[a] \in {"manager", "security"}
    /\ status' = [status EXCEPT ![r] = "rejected"]
    /\ ttl'    = [ttl EXCEPT ![r] = 0]
    /\ UNCHANGED <<perm, requester, approval, amends, grant>>

Expire(r) ==
    /\ status[r] \in {"pending", "approved"}
    /\ ttl[r] = 0
    /\ status' = [status EXCEPT ![r] = "expired"]
    /\ UNCHANGED <<perm, requester, approval, ttl, amends, grant>>

(* The requester asks for something else.  An approval already given stays *)
(* bound to the old permission.                                            *)
Amend(r, a, p) ==
    /\ status[r] \in {"submitted", "pending", "approved"}
    /\ a = requester[r]
    /\ amends[r] < MaxAmendments
    /\ p # perm[r]
    /\ perm'   = [perm EXCEPT ![r] = p]
    /\ amends' = [amends EXCEPT ![r] = @ + 1]
    /\ UNCHANGED <<status, requester, approval, ttl, grant>>

(* The protected action: the assistant turns an approval into access. *)
Provision(r, a) ==
    /\ status[r] \in ProvisionableStates
    /\ Role[a] = "assistant"
    /\ ApprovalFresh(r)
    /\ ApprovalMatches(r)
    /\ grant[r].count = 0
    /\ status' = [status EXCEPT ![r] = "active"]
    /\ grant'  = [grant EXCEPT ![r] =
                    [count |-> @.count + 1, actor |-> a, perm |-> perm[r],
                     approval |-> approval[r], ttl |-> ttl[r]]]
    /\ ttl'    = [ttl EXCEPT ![r] = GrantTTL]
    /\ UNCHANGED <<perm, requester, approval, amends>>

(* The system removes access when its lifetime is over. *)
Lapse(r) ==
    /\ status[r] = "active"
    /\ ttl[r] = 0
    /\ status' = [status EXCEPT ![r] = "revoked"]
    /\ UNCHANGED <<perm, requester, approval, ttl, amends, grant>>

(* Security may remove access early. *)
Revoke(r, a) ==
    /\ status[r] = "active"
    /\ Role[a] = "security"
    /\ status' = [status EXCEPT ![r] = "revoked"]
    /\ ttl'    = [ttl EXCEPT ![r] = 0]
    /\ UNCHANGED <<perm, requester, approval, amends, grant>>

Tick ==
    /\ \E r \in Requests : ttl[r] > 0
    /\ ttl' = [r \in Requests |-> IF ttl[r] > 0 THEN ttl[r] - 1 ELSE 0]
    /\ UNCHANGED <<status, perm, requester, approval, amends, grant>>

Terminated ==
    /\ \A r \in Requests : status[r] \in Terminal
    /\ UNCHANGED vars

Next ==
    \/ \E r \in Requests :
        \/ \E a \in Actors, p \in Permissions : Submit(r, a, p) \/ Amend(r, a, p)
        \/ \E a \in Actors :
            Approve(r, a) \/ Reject(r, a) \/ Provision(r, a) \/ Revoke(r, a)
        \/ Route(r) \/ Expire(r) \/ Lapse(r)
    \/ Tick
    \/ Terminated

Spec == Init /\ [][Next]_vars

(* Fairness: the system keeps running and time passes.  Nothing is assumed *)
(* about reviewers.                                                        *)
SystemStep(r) == Route(r) \/ Expire(r) \/ Lapse(r) \/ \E a \in Actors : Provision(r, a)

Fairness == WF_vars(Tick) /\ \A r \in Requests : WF_vars(SystemStep(r))
FairSpec == Spec /\ Fairness

-----------------------------------------------------------------------------
(* Safety, judged on the evidence in grant and approval only. *)
Granted(r) == grant[r].count > 0

TypeOK ==
    /\ status \in [Requests -> Statuses]
    /\ perm \in [Requests -> Permissions \cup {"none"}]
    /\ requester \in [Requests -> Actors \cup {"none"}]
    /\ ttl \in [Requests -> 0..MaxTTL]
    /\ amends \in [Requests -> 0..MaxAmendments]

GrantRequiresApproval ==
    \A r \in Requests : Granted(r) => grant[r].approval.by # "none"

RestrictedNeedsSecurity ==
    \A r \in Requests :
        Granted(r) /\ grant[r].perm \in Restricted
            => /\ grant[r].approval.by # "none"
               /\ Role[grant[r].approval.by] = "security"

SeparationOfDuties ==
    \A r \in Requests : approval[r].by # "none" => approval[r].by # requester[r]

ApprovalBinding ==
    \A r \in Requests : Granted(r) => grant[r].approval.perm = grant[r].perm

ExpiredApprovalNeverUsed ==
    \A r \in Requests : Granted(r) => grant[r].ttl > 0

AtMostOnce == \A r \in Requests : grant[r].count <= 1

OnlyAssistantProvisions ==
    \A r \in Requests : Granted(r) => Role[grant[r].actor] = "assistant"

RejectedNeverActive ==
    \A r \in Requests : status[r] \in {"rejected", "expired"} => ~Granted(r)

AllowedEdges ==
    {<<"none", "submitted">>, <<"submitted", "pending">>,
     <<"pending", "approved">>, <<"pending", "rejected">>, <<"pending", "expired">>,
     <<"approved", "active">>, <<"approved", "rejected">>, <<"approved", "expired">>,
     <<"active", "revoked">>}

ValidTransitions ==
    [][\A r \in Requests :
        /\ status'[r] # status[r] => <<status[r], status'[r]>> \in AllowedEdges
        /\ grant'[r] # grant[r] => status[r] = "approved" /\ status'[r] = "active"]_vars

(* Liveness: these hold for FairSpec only. *)
EventuallyTerminal ==
    \A r \in Requests : status[r] # "none" ~> status[r] \in Terminal

NoStandingAccess ==
    \A r \in Requests : status[r] = "active" ~> status[r] = "revoked"
=============================================================================
