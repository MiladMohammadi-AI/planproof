----------------------------- MODULE Operations -----------------------------
(***************************************************************************)
(* Maintenance work orders on one SYNTHETIC test rig.                      *)
(*                                                                         *)
(* Work needs a supervisor's authorization and an isolated (locked-out,    *)
(* de-energized) rig.  The rig returns to service only after an            *)
(* independent inspection, and it operates only when it is ready.          *)
(* This is an illustration, not certified safety software.                 *)
(***************************************************************************)
EXTENDS Integers, FiniteSets

CONSTANTS
    WorkOrders,   \* finite set of work-order identifiers
    Crew,         \* people and agents that can attempt an action
    Role,         \* Role[a] is the role of crew member a
    AuthTTL       \* lifetime of a request or an authorization, in ticks

VARIABLES
    (* one value per work order *)
    status,       \* status[w]    : lifecycle position
    tech,         \* tech[w]      : technician who requested the work
    auth,         \* auth[w]      : supervisor who authorized it
    ttl,          \* ttl[w]       : ticks left before the authorization lapses
    inspector,    \* inspector[w] : who inspected the finished work
    start,        \* start[w]     : evidence captured when work started
    (* one value for the rig *)
    energized,    \* is the rig powered?
    lock,         \* work order that holds the lockout, or "none"
    ready,        \* is the rig fit for operation?
    operating     \* is a simulated operation running?

orderVars == <<status, tech, auth, ttl, inspector, start>>
rigVars   == <<energized, lock, ready, operating>>
vars      == <<orderVars, rigVars>>

-----------------------------------------------------------------------------
NoStart == [count |-> 0, auth |-> "none", ttl |-> 0,
            energized |-> FALSE, lock |-> "none"]

Terminal == {"closed", "rejected", "expired", "aborted"}
Statuses == {"none", "requested", "authorized", "isolated", "in_progress",
             "work_done", "inspected"} \cup Terminal

(* Guards that the counterexample laboratory can replace one at a time. *)
RigIsolatedFor(w)      == lock = w /\ ~energized
RigFree                == lock = "none" /\ ~operating
MayInspect(a, w)       == Role[a] = "inspector" /\ a # tech[w]
ReturnableStates       == {"inspected"}
AuthorizationFresh(w)  == ttl[w] > 0
ReadyToOperate         == ready /\ energized /\ lock = "none"

-----------------------------------------------------------------------------
Init ==
    /\ status    = [w \in WorkOrders |-> "none"]
    /\ tech      = [w \in WorkOrders |-> "none"]
    /\ auth      = [w \in WorkOrders |-> "none"]
    /\ ttl       = [w \in WorkOrders |-> 0]
    /\ inspector = [w \in WorkOrders |-> "none"]
    /\ start     = [w \in WorkOrders |-> NoStart]
    /\ energized = TRUE
    /\ lock      = "none"
    /\ ready     = TRUE
    /\ operating = FALSE

RequestWork(w, a) ==
    /\ status[w] = "none"
    /\ Role[a] \in {"technician", "inspector"}
    /\ status' = [status EXCEPT ![w] = "requested"]
    /\ tech'   = [tech EXCEPT ![w] = a]
    /\ ttl'    = [ttl EXCEPT ![w] = AuthTTL]
    /\ UNCHANGED <<auth, inspector, start, rigVars>>

Authorize(w, a) ==
    /\ status[w] = "requested"
    /\ ttl[w] > 0
    /\ Role[a] = "supervisor"
    /\ status' = [status EXCEPT ![w] = "authorized"]
    /\ auth'   = [auth EXCEPT ![w] = a]
    /\ ttl'    = [ttl EXCEPT ![w] = AuthTTL]
    /\ UNCHANGED <<tech, inspector, start, rigVars>>

Refuse(w, a) ==
    /\ status[w] \in {"requested", "authorized"}
    /\ Role[a] = "supervisor"
    /\ status' = [status EXCEPT ![w] = "rejected"]
    /\ ttl'    = [ttl EXCEPT ![w] = 0]
    /\ UNCHANGED <<tech, auth, inspector, start, rigVars>>

Expire(w) ==
    /\ status[w] \in {"requested", "authorized"}
    /\ ttl[w] = 0
    /\ status' = [status EXCEPT ![w] = "expired"]
    /\ UNCHANGED <<tech, auth, ttl, inspector, start, rigVars>>

(* Lock out and de-energize the rig on behalf of w. *)
Isolate(w, a) ==
    /\ status[w] = "authorized"
    /\ a = tech[w]
    /\ AuthorizationFresh(w)
    /\ RigFree
    /\ status'    = [status EXCEPT ![w] = "isolated"]
    /\ lock'      = w
    /\ energized' = FALSE
    /\ UNCHANGED <<tech, auth, ttl, inspector, start, ready, operating>>

StartWork(w, a) ==
    /\ status[w] = "isolated"
    /\ a = tech[w]
    /\ AuthorizationFresh(w)
    /\ RigIsolatedFor(w)
    /\ start[w].count = 0
    /\ status' = [status EXCEPT ![w] = "in_progress"]
    /\ start'  = [start EXCEPT ![w] =
                    [count |-> @.count + 1, auth |-> auth[w], ttl |-> ttl[w],
                     energized |-> energized, lock |-> lock]]
    /\ ttl'    = [ttl EXCEPT ![w] = 0]
    /\ ready'  = FALSE
    /\ UNCHANGED <<tech, auth, inspector, energized, lock, operating>>

(* Leave without touching the rig: release the lockout, restore power. *)
Abort(w, a) ==
    /\ status[w] = "isolated"
    /\ a = tech[w]
    /\ status'    = [status EXCEPT ![w] = "aborted"]
    /\ ttl'       = [ttl EXCEPT ![w] = 0]
    /\ lock'      = "none"
    /\ energized' = TRUE
    /\ UNCHANGED <<tech, auth, inspector, start, ready, operating>>

FinishWork(w, a) ==
    /\ status[w] = "in_progress"
    /\ a = tech[w]
    /\ status' = [status EXCEPT ![w] = "work_done"]
    /\ UNCHANGED <<tech, auth, ttl, inspector, start, rigVars>>

Inspect(w, a) ==
    /\ status[w] = "work_done"
    /\ MayInspect(a, w)
    /\ status'    = [status EXCEPT ![w] = "inspected"]
    /\ inspector' = [inspector EXCEPT ![w] = a]
    /\ UNCHANGED <<tech, auth, ttl, start, rigVars>>

ReturnToService(w, a) ==
    /\ status[w] \in ReturnableStates
    /\ Role[a] = "supervisor"
    /\ lock = w
    /\ status'    = [status EXCEPT ![w] = "closed"]
    /\ lock'      = "none"
    /\ energized' = TRUE
    /\ ready'     = TRUE
    /\ UNCHANGED <<tech, auth, ttl, inspector, start, operating>>

(* The protected action proposed by the operations agent. *)
StartOperation(a) ==
    /\ Role[a] = "operator"
    /\ ~operating
    /\ ReadyToOperate
    /\ operating' = TRUE
    /\ UNCHANGED <<orderVars, energized, lock, ready>>

StopOperation(a) ==
    /\ Role[a] = "operator"
    /\ operating
    /\ operating' = FALSE
    /\ UNCHANGED <<orderVars, energized, lock, ready>>

Tick ==
    /\ \E w \in WorkOrders : ttl[w] > 0
    /\ ttl' = [w \in WorkOrders |-> IF ttl[w] > 0 THEN ttl[w] - 1 ELSE 0]
    /\ UNCHANGED <<status, tech, auth, inspector, start, rigVars>>

(* No Terminated action is needed: the operator can always start or stop,  *)
(* so the deadlock check says little here and liveness carries the weight. *)
Next ==
    \/ \E w \in WorkOrders, a \in Crew :
        \/ RequestWork(w, a) \/ Authorize(w, a) \/ Refuse(w, a)
        \/ Isolate(w, a) \/ StartWork(w, a) \/ Abort(w, a)
        \/ FinishWork(w, a) \/ Inspect(w, a) \/ ReturnToService(w, a)
    \/ \E w \in WorkOrders : Expire(w)
    \/ \E a \in Crew : StartOperation(a) \/ StopOperation(a)
    \/ Tick

Spec == Init /\ [][Next]_vars

(* Unlike the other workflows this one needs people to finish.  CrewStep   *)
(* fairness is an explicit assumption: once the rig is isolated, the crew  *)
(* does not walk away.  Nothing is assumed about supervisors granting work.*)
CrewStep(w) ==
    \E a \in Crew : \/ StartWork(w, a) \/ Abort(w, a) \/ FinishWork(w, a)
                    \/ Inspect(w, a) \/ ReturnToService(w, a)

SystemFairness == WF_vars(Tick) /\ \A w \in WorkOrders : WF_vars(Expire(w))
CrewFairness   == \A w \in WorkOrders : WF_vars(CrewStep(w))
FairSpec       == Spec /\ SystemFairness /\ CrewFairness
NoCrewSpec     == Spec /\ SystemFairness

-----------------------------------------------------------------------------
(* Safety. *)
WorkOpen(w) == status[w] \in {"in_progress", "work_done", "inspected"}
Started(w)  == start[w].count > 0

TypeOK ==
    /\ status \in [WorkOrders -> Statuses]
    /\ tech \in [WorkOrders -> Crew \cup {"none"}]
    /\ auth \in [WorkOrders -> Crew \cup {"none"}]
    /\ inspector \in [WorkOrders -> Crew \cup {"none"}]
    /\ ttl \in [WorkOrders -> 0..AuthTTL]
    /\ lock \in WorkOrders \cup {"none"}
    /\ {energized, ready, operating} \subseteq BOOLEAN

WorkOnlyWhenIsolated ==
    \A w \in WorkOrders :
        /\ WorkOpen(w) => ~energized /\ lock = w
        /\ Started(w) => ~start[w].energized /\ start[w].lock = w

WorkRequiresAuthorization ==
    \A w \in WorkOrders :
        Started(w) => /\ start[w].auth # "none"
                      /\ Role[start[w].auth] = "supervisor"
                      /\ start[w].ttl > 0

OperateOnlyWhenReady ==
    operating => ready /\ energized /\ lock = "none"
                 /\ \A w \in WorkOrders : ~WorkOpen(w)

IndependentInspection ==
    \A w \in WorkOrders :
        /\ status[w] = "closed" => inspector[w] # "none"
        /\ inspector[w] # "none" =>
               Role[inspector[w]] = "inspector" /\ inspector[w] # tech[w]

AtMostOnce == \A w \in WorkOrders : start[w].count <= 1

RefusedNeverStarts ==
    \A w \in WorkOrders :
        status[w] \in {"rejected", "expired", "aborted"} => ~Started(w)

AllowedEdges ==
    {<<"none", "requested">>,
     <<"requested", "authorized">>, <<"requested", "rejected">>, <<"requested", "expired">>,
     <<"authorized", "isolated">>, <<"authorized", "rejected">>, <<"authorized", "expired">>,
     <<"isolated", "in_progress">>, <<"isolated", "aborted">>,
     <<"in_progress", "work_done">>, <<"work_done", "inspected">>,
     <<"inspected", "closed">>}

ValidTransitions ==
    [][\A w \in WorkOrders :
        /\ status'[w] # status[w] => <<status[w], status'[w]>> \in AllowedEdges
        /\ start'[w] # start[w] =>
               status[w] = "isolated" /\ status'[w] = "in_progress"]_vars

(* Liveness: holds for FairSpec, and fails for NoCrewSpec. *)
EventuallyTerminal ==
    \A w \in WorkOrders : status[w] # "none" ~> status[w] \in Terminal

LockAlwaysReleased == lock # "none" ~> lock = "none"
=============================================================================
