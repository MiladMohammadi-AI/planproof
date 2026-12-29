--------------------------- MODULE MissingExpiry ---------------------------
(* Defect: execution ignores that the approval has run out.                *)
EXTENDS MCRefund

FaultyApprovalFresh(r) == TRUE
============================================================================
