"""Typed access to ``specs/registry.toml``."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from planproof.paths import project_root


@dataclass(frozen=True)
class Property:
    name: str
    kind: str  #: "safety", "liveness" or "typing"
    description: str


@dataclass(frozen=True)
class ModelConfig:
    """One TLC run: a module plus a configuration file."""

    workflow: str
    name: str
    module: Path
    file: Path
    expected_violation: str | None = None  #: None when the run must succeed

    @property
    def is_lab(self) -> bool:
        return self.file.parent.parent.name == "counterexamples"

    def sections(self) -> dict[str, list[str]]:
        """Split a TLC configuration into its keyword sections."""
        result: dict[str, list[str]] = {}
        current: list[str] = []
        for raw in self.file.read_text(encoding="utf-8").splitlines():
            line = re.sub(r"\\\*.*", "", raw).strip()
            if not line:
                continue
            keyword, _, rest = line.partition(" ")
            if keyword.isupper() and "_" not in keyword.replace("CHECK_DEADLOCK", ""):
                current = result.setdefault(keyword, [])
                line = rest.strip()
            if line:
                current.append(line)
        return result

    def checked_properties(self) -> list[str]:
        sections = self.sections()
        return sections.get("INVARIANTS", []) + sections.get("PROPERTIES", [])


@dataclass(frozen=True)
class Specification:
    workflow: str
    module: Path
    model: Path
    configs: tuple[ModelConfig, ...]
    conformance: tuple[str, ...]  #: configurations compared with the runtime monitor
    properties: tuple[Property, ...]


@dataclass(frozen=True)
class LabCase:
    config: ModelConfig
    defect: str
    trace: str
    assumption: str


@dataclass(frozen=True)
class Registry:
    specifications: dict[str, Specification]
    lab: tuple[LabCase, ...]

    def configs(self) -> list[ModelConfig]:
        return [c for s in self.specifications.values() for c in s.configs]

    def lab_configs(self) -> list[ModelConfig]:
        return [case.config for case in self.lab]

    def find(self, name: str) -> ModelConfig:
        for config in self.configs() + self.lab_configs():
            if config.name == name:
                return config
        raise KeyError(name)


@cache
def load_registry() -> Registry:
    root = project_root()
    data = tomllib.loads((root / "specs" / "registry.toml").read_text(encoding="utf-8"))
    specifications = {}
    for key, entry in data["workflows"].items():
        model = root / entry["model"]
        specifications[key] = Specification(
            workflow=key,
            module=root / entry["module"],
            model=model,
            configs=tuple(
                ModelConfig(key, name, model, model.parent / f"{name}.cfg")
                for name in entry["configs"]
            ),
            conformance=tuple(entry["conformance"]),
            properties=tuple(Property(**p) for p in entry["properties"]),
        )
    lab = []
    for case in data["lab"]:
        folder = root / "counterexamples" / case["workflow"]
        config = ModelConfig(
            case["workflow"],
            case["name"],
            folder / f"{case['name']}.tla",
            folder / f"{case['name']}.cfg",
            case["violates"] or None,
        )
        lab.append(LabCase(config, case["defect"], case["trace"], case["assumption"]))
    return Registry(specifications, tuple(lab))
