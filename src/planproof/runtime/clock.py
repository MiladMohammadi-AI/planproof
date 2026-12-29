"""Time as the workflows see it: whole seconds that are left."""

from __future__ import annotations

import math


def remaining(expires_at: float, now: float) -> int:
    """Seconds left, rounded down, so an approval is never treated as fresher than it is."""
    return max(0, math.floor(expires_at - now))
