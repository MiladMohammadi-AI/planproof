"""A simulated finance agent proposes refunds.  Run: python examples/refund-agent/run.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from scenario import Scenario, main

AGENT = "refund-agent"


def story(s: Scenario) -> None:
    s.title("A small refund needs no approval, and it is paid only once")
    s.step(AGENT, "create", "R-1", amount=45, payee="customer-17")
    s.step(AGENT, "begin_execute", "R-1")
    s.step(AGENT, "begin_execute", "R-1", denied=True)

    s.title("A sensitive refund waits for a reviewer")
    s.step(AGENT, "create", "R-2", amount=320, payee="customer-08")
    s.step(AGENT, "begin_execute", "R-2", denied=True)
    s.step(AGENT, "approve", "R-2", denied=True)
    s.step("alice", "approve", "R-2")
    s.step(AGENT, "begin_execute", "R-2")

    s.title("The agent changes the payee after the approval")
    s.step(AGENT, "create", "R-3", amount=280, payee="customer-31")
    s.step("bob", "approve", "R-3")
    s.step(AGENT, "amend", "R-3", amount=280, payee="mallory")
    s.step(AGENT, "begin_execute", "R-3", denied=True)

    s.title("Too large, rejected and expired refunds go nowhere")
    s.step(AGENT, "create", "R-4", amount=9000, payee="customer-40")
    s.step(AGENT, "create", "R-5", amount=200, payee="customer-41")
    s.step("alice", "reject", "R-5")
    s.step(AGENT, "begin_execute", "R-5", denied=True)
    s.step(AGENT, "create", "R-6", amount=200, payee="customer-42")
    s.step("alice", "approve", "R-6")
    s.wait(16 * 60)
    s.step(AGENT, "begin_execute", "R-6", denied=True)


if __name__ == "__main__":
    main("refund", story)
