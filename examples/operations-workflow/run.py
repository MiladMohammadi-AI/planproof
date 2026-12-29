"""A synthetic test rig.  Run: python examples/operations-workflow/run.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from scenario import Scenario, main


def story(s: Scenario) -> None:
    s.title("The rig is running, so nobody may lock it out")
    s.step("ops-agent", "start_operation")
    s.step("ines", "request_work", "W-1")
    s.step("ines", "isolate", "W-1", denied=True)
    s.step("sue", "authorize", "W-1")
    s.step("ines", "isolate", "W-1", denied=True)
    s.step("ops-agent", "stop_operation")
    s.step("ines", "isolate", "W-1")

    s.title("Work is in progress, so the agent may not start the rig")
    s.step("ines", "start_work", "W-1")
    s.step("ops-agent", "start_operation", denied=True)
    s.step("ines", "finish_work", "W-1")
    s.step("sue", "return_to_service", "W-1", denied=True)

    s.title("An independent inspection brings the rig back")
    s.step("ines", "inspect", "W-1", denied=True)
    s.step("ivan", "inspect", "W-1")
    s.step("sue", "return_to_service", "W-1")
    s.step("ops-agent", "start_operation")


if __name__ == "__main__":
    main("operations", story)
