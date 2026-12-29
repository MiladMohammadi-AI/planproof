"""A simulated IT assistant.  Run: python examples/access-management/run.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from scenario import Scenario, main

BOT = "it-assistant"


def story(s: Scenario) -> None:
    s.title("A standard permission, approved by a manager")
    s.step("emma", "submit", "A-1", permission="wiki.read")
    s.step(BOT, "provision", "A-1", denied=True)
    s.step("max", "approve", "A-1")
    s.step(BOT, "provision", "A-1")

    s.title("A restricted permission needs security, and never your own approval")
    s.step("emma", "submit", "A-2", permission="prod.admin")
    s.step("max", "approve", "A-2", denied=True)
    s.step("sara", "approve", "A-2")
    s.step("emma", "provision", "A-2", denied=True)
    s.step(BOT, "provision", "A-2")
    s.step("sara", "submit", "A-3", permission="payroll.write")
    s.step("sara", "approve", "A-3", denied=True)

    s.title("Harmless approval, dangerous permission")
    s.step("emma", "submit", "A-4", permission="crm.read")
    s.step("max", "approve", "A-4")
    s.step("emma", "amend", "A-4", permission="prod.admin")
    s.step(BOT, "provision", "A-4", denied=True)

    s.title("Access does not last forever")
    s.wait(61 * 60)
    print(f"  A-1 is now {s.status('A-1')}, A-3 is now {s.status('A-3')}")
    s.step(BOT, "provision", "A-3", denied=True)


if __name__ == "__main__":
    main("access", story)
