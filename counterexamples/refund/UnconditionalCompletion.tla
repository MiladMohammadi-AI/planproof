---------------------- MODULE UnconditionalCompletion ----------------------
(* Not a defect in the model but an over-claim about it: "every approved   *)
(* refund completes".  TLC refutes it, because approvals can lapse.        *)
EXTENDS MCRefund

(* No operator is replaced: the reference model itself is checked. *)
============================================================================
