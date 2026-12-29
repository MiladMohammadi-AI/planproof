"""Locations of the versioned artefacts that live next to the package."""

from __future__ import annotations

import os
from pathlib import Path


def project_root() -> Path:
    """Return the checkout that holds ``specs/``, or ``PLANPROOF_ROOT`` if it is set."""
    configured = os.environ.get("PLANPROOF_ROOT")
    if configured:
        return Path(configured).resolve()
    for candidate in Path(__file__).resolve().parents:
        if (candidate / "specs" / "registry.toml").is_file():
            return candidate
    raise RuntimeError("Cannot find specs/registry.toml; set PLANPROOF_ROOT to the checkout.")
