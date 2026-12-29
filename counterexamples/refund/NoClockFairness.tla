-------------------------- MODULE NoClockFairness --------------------------
(* Missing assumption: nothing forces time to pass.  Without it a request  *)
(* may wait for a reviewer forever.                                        *)
EXTENDS MCRefund

NoClockSpec == Spec /\ \A r \in Requests : WF_vars(SystemStep(r))
============================================================================
