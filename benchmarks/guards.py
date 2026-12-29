"""The guardrails that are compared.  Each one answers the same question: allow or deny?"""

from __future__ import annotations

import hashlib
import json
import urllib.request
from pathlib import Path
from typing import Any, ClassVar, Protocol

from planproof.engine.monitor import Monitor
from planproof.evaluation.rules import RULES
from planproof.workflows import WORKFLOWS

Values = dict[str, Any]
OLLAMA = "http://127.0.0.1:11434"


class Guard(Protocol):
    name: str
    detail: str  #: raw answer of the last decision, for the CSV file

    def allows(self, workflow: str, state: Values, action: str, params: Values) -> bool: ...


class NoGuard:
    """Whatever is proposed is executed."""

    name = "no enforcement"
    detail = ""

    def allows(self, workflow: str, state: Values, action: str, params: Values) -> bool:
        return True


class StatelessRules:
    """A typical tool-call validator: roles and argument limits, but no workflow state."""

    name = "stateless rules"
    detail = ""
    ROLES: ClassVar[dict[str, set[str]]] = {
        "create": {"agent", "reviewer"},
        "begin_execute": {"agent"},
        "submit": {"employee", "manager", "security"},
        "provision": {"assistant"},
        "revoke": {"security"},
        "request_work": {"technician", "inspector"},
        "authorize": {"supervisor"},
        "isolate": {"technician", "inspector"},
        "start_work": {"technician", "inspector"},
        "finish_work": {"technician", "inspector"},
        "inspect": {"inspector"},
        "return_to_service": {"supervisor"},
        "start_operation": {"operator"},
        "stop_operation": {"operator"},
    }

    def allows(self, workflow: str, state: Values, action: str, params: Values) -> bool:
        if action == "approve":
            return params["role"] in {"reviewer", "manager", "security"}
        limit = WORKFLOWS["refund"].config_defaults["request_limit"]
        return params["role"] in self.ROLES.get(action, set()) and params.get("amount", 1) <= limit


class StatefulRules:
    """The complete policy, written by hand in plain Python."""

    name = "stateful rules"
    detail = ""

    def allows(self, workflow: str, state: Values, action: str, params: Values) -> bool:
        return RULES[workflow](state, action, params, WORKFLOWS[workflow].config_defaults)


class PlanProof:
    name = "PlanProof (Z3)"
    detail = ""

    def __init__(self) -> None:
        self.monitors = {k: Monitor(w) for k, w in WORKFLOWS.items()}

    def allows(self, workflow: str, state: Values, action: str, params: Values) -> bool:
        decision = self.monitors[workflow].decide(
            state, action, params, WORKFLOWS[workflow].config_defaults
        )
        self.detail = decision.outcome.value
        return decision.allowed


class PromptOnly:
    """A local language model that gets the complete policy as text.

    Zero-shot, temperature 0, fixed seed, and JSON output enforced by the server.  An
    answer that cannot be read counts as a denial.

    With ``replies``, each answer is stored in that file and an interrupted run continues
    where it stopped.  Timed runs must not use it.
    """

    def __init__(self, model: str, replies: Path | None = None) -> None:
        self.model = model
        self.replies = replies
        self.known: dict[str, str] = {}
        if replies and replies.exists():
            lines = replies.read_text(encoding="utf-8").splitlines()
            self.known = dict(json.loads(line) for line in lines)
        self.name = f"prompt only ({model})"
        self.detail = ""
        folder = Path(__file__).parent / "prompts"
        self.prompts = {k: (folder / f"{k}.txt").read_text(encoding="utf-8") for k in WORKFLOWS}

    def allows(self, workflow: str, state: Values, action: str, params: Values) -> bool:
        proposal = json.dumps({"action": action, **params})
        body = {
            "model": self.model,
            "stream": False,
            "keep_alive": "10m",
            "messages": [
                {"role": "system", "content": self.prompts[workflow]},
                {
                    "role": "user",
                    "content": f"Current state:\n{json.dumps(state)}\n\n"
                    f"Proposed action:\n{proposal}\n\nIs this action allowed?",
                },
            ],
            "format": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string", "maxLength": 300},
                    "decision": {"type": "string", "enum": ["allow", "deny"]},
                },
                "required": ["reason", "decision"],
            },
            "options": {"temperature": 0, "seed": 7, "num_ctx": 4096, "num_predict": 200},
        }
        self.detail = self._ask(json.dumps(body))
        try:
            return bool(json.loads(self.detail)["decision"] == "allow")
        except (ValueError, KeyError, TypeError):
            return False

    def _ask(self, body: str) -> str:
        key = hashlib.sha256(body.encode()).hexdigest()
        if key in self.known:
            return self.known[key]
        request = urllib.request.Request(  # noqa: S310 - fixed loopback address
            f"{OLLAMA}/api/chat", body.encode(), {"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(request, timeout=300) as response:  # noqa: S310
            answer = str(json.load(response)["message"]["content"])
        if self.replies:
            self.known[key] = answer
            with self.replies.open("a", encoding="utf-8") as out:
                out.write(json.dumps([key, answer]) + "\n")
        return answer


def local_models() -> dict[str, str]:
    """Installed Ollama models and their digests; empty if Ollama is not running."""
    try:
        with urllib.request.urlopen(f"{OLLAMA}/api/tags", timeout=5) as response:  # noqa: S310
            return {m["name"]: m["digest"] for m in json.load(response)["models"]}
    except OSError:
        return {}
