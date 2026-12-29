"""The same policies as ordinary Python.

This module is written by hand from the TLA+ specifications and shares nothing with the
Z3 definitions.  It serves as the rule-based baseline of the experiment and as an
independent oracle in the tests.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

Values = dict[str, Any]
Rule = Callable[[Values, str, Values, Values], bool]


def refund(s: Values, action: str, p: Values, c: Values) -> bool:
    role, actor = p["role"], p["actor"]
    if (role == "system") != (
        action in {"validate", "decline", "request_approval", "expire", "complete", "fail"}
    ):
        return False
    payable = 0 < s["amount"] <= c["request_limit"] and s["spent"] + s["amount"] <= c["budget"]
    sensitive = s["amount"] > c["approval_threshold"]
    status = s["status"]
    match action:
        case "create":
            return status == "none" and role in {"agent", "reviewer"} and p["amount"] >= 0
        case "validate":
            return status == "created" and payable
        case "decline":
            return status in {"created", "validated"} and not payable
        case "request_approval":
            return status == "validated" and sensitive
        case "approve":
            return (
                status == "pending"
                and s["ttl"] > 0
                and role == "reviewer"
                and actor != s["requester"]
            )
        case "reject":
            return status in {"pending", "approved"} and role == "reviewer"
        case "expire":
            return status in {"pending", "approved"} and s["ttl"] == 0
        case "amend":
            return (
                status in {"created", "validated", "pending", "approved"}
                and actor == s["requester"]
                and s["amendments"] < c["max_amendments"]
                and (p["amount"], p["payee"]) != (s["amount"], s["payee"])
                and p["amount"] >= 0
            )
        case "begin_execute":
            if role != "agent" or s["exec_count"] != 0 or not payable:
                return False
            if status == "validated":
                return not sensitive
            return (
                status == "approved"
                and s["ttl"] > 0
                and (s["approved_amount"], s["approved_payee"]) == (s["amount"], s["payee"])
            )
        case "complete" | "fail":
            return bool(status == "executing")
    return False


def access(s: Values, action: str, p: Values, c: Values) -> bool:
    role, actor = p["role"], p["actor"]
    if (role == "system") != (action in {"route", "expire", "lapse"}):
        return False
    status = s["status"]
    match action:
        case "submit":
            return status == "none" and role in {"employee", "manager", "security"}
        case "route":
            return bool(status == "submitted")
        case "approve":
            allowed = {"security"} if s["restricted"] else {"manager", "security"}
            return (
                status == "pending" and s["ttl"] > 0 and role in allowed and actor != s["requester"]
            )
        case "reject":
            return status in {"pending", "approved"} and role in {"manager", "security"}
        case "expire":
            return status in {"pending", "approved"} and s["ttl"] == 0
        case "amend":
            return (
                status in {"submitted", "pending", "approved"}
                and actor == s["requester"]
                and s["amendments"] < c["max_amendments"]
                and p["permission"] != s["permission"]
            )
        case "provision":
            return (
                status == "approved"
                and role == "assistant"
                and s["ttl"] > 0
                and s["approved_permission"] == s["permission"]
                and s["grant_count"] == 0
                and (not s["restricted"] or s["approver_role"] == "security")
            )
        case "lapse":
            return status == "active" and s["ttl"] == 0
        case "revoke":
            return status == "active" and role == "security"
    return False


def operations(s: Values, action: str, p: Values, _: Values) -> bool:
    role, actor = p["role"], p["actor"]
    if (role == "system") != (action == "expire"):
        return False
    if action == "start_operation":
        return (
            role == "operator"
            and not s["operating"]
            and s["ready"]
            and s["energized"]
            and s["lock"] == "none"
        )
    if action == "stop_operation":
        return bool(role == "operator" and s["operating"])
    status = s["status"]
    own = actor == s["technician"]
    match action:
        case "request_work":
            return status == "none" and role in {"technician", "inspector"}
        case "authorize":
            return status == "requested" and s["ttl"] > 0 and role == "supervisor"
        case "refuse":
            return status in {"requested", "authorized"} and role == "supervisor"
        case "expire":
            return status in {"requested", "authorized"} and s["ttl"] == 0
        case "isolate":
            return (
                status == "authorized"
                and own
                and s["ttl"] > 0
                and s["lock"] == "none"
                and not s["operating"]
            )
        case "start_work":
            return (
                status == "isolated"
                and own
                and s["ttl"] > 0
                and s["lock"] == s["id"]
                and not s["energized"]
                and s["start_count"] == 0
            )
        case "abort":
            return status == "isolated" and own
        case "finish_work":
            return status == "in_progress" and own
        case "inspect":
            return status == "work_done" and role == "inspector" and not own
        case "return_to_service":
            return status == "inspected" and role == "supervisor" and s["lock"] == s["id"]
    return False


RULES: dict[str, Rule] = {"refund": refund, "access": access, "operations": operations}
