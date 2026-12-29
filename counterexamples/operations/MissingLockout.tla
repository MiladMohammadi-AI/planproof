--------------------------- MODULE MissingLockout ---------------------------
(* Defect: a work order may isolate the rig although an operation is running *)
(* on it.                                                                  *)
EXTENDS MCOperations

FaultyRigFree == lock = "none"
============================================================================
