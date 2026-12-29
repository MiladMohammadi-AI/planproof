"""The three modelled workflows."""

from planproof.engine.definition import Workflow
from planproof.workflows.access import ACCESS
from planproof.workflows.operations import OPERATIONS
from planproof.workflows.refund import REFUND

WORKFLOWS: dict[str, Workflow] = {w.key: w for w in (REFUND, ACCESS, OPERATIONS)}

__all__ = ["ACCESS", "OPERATIONS", "REFUND", "WORKFLOWS"]
