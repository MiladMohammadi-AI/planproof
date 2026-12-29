-------------------------- MODULE WrongBudgetCheck --------------------------
(* Defect: the budget check looks at one refund and forgets what was already *)
(* spent.  Two requests are needed to notice it.                           *)
EXTENDS MCRefund

FaultyWithinBudget(x) == x.amount <= Budget
============================================================================
