"""Pinned tools.  Downloads are verified against checksums recorded here."""

from __future__ import annotations

import hashlib
import os
import platform
import shutil
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

from planproof.paths import project_root

TLA_VERSION = "1.8.0"
TLA_URL = f"https://github.com/tlaplus/tlaplus/releases/download/v{TLA_VERSION}/tla2tools.jar"
TLA_SHA256 = "660e7b331afbf57249801377f8352d12d953c838bf94e1dedd6b4c42bc6766c8"

JRE_VERSION = "21.0.13.1+2"
_JRE_BASE = (
    "https://github.com/adoptium/temurin21-binaries/releases/download/jdk-21.0.13.1%2B2/"
    "OpenJDK21U-jre_x64_{os}_hotspot_21.0.13.1_2.{suffix}"
)
JRE = {
    "win32": (
        _JRE_BASE.format(os="windows", suffix="zip"),
        "e15ee1e54a5a3b38027a09cedfa87bc3348d7dd3ce50866dd3d9671d7fffc6c1",
    ),
    "linux": (
        _JRE_BASE.format(os="linux", suffix="tar.gz"),
        "18f44fab9065217f3ba61d0eef8a7b5f3c3713aa7293001b0d4ac10ede3850f0",
    ),
}


class ToolchainError(RuntimeError):
    """Java or TLC is missing."""


def tools_dir() -> Path:
    return project_root() / ".tools"


def find_java() -> Path:
    """Prefer an explicit choice, then the pinned JRE, then whatever is on PATH."""
    explicit = os.environ.get("PLANPROOF_JAVA")
    if explicit:
        return Path(explicit)
    name = "java.exe" if sys.platform == "win32" else "java"
    for candidate in sorted((tools_dir() / "jre").glob(f"*/bin/{name}")):
        return candidate
    on_path = shutil.which("java")
    if on_path:
        return Path(on_path)
    raise ToolchainError("Java not found. Run: planproof setup-tools")


def find_tla() -> Path:
    jar = Path(os.environ.get("PLANPROOF_TLA_JAR", tools_dir() / "tla2tools.jar"))
    if not jar.is_file():
        raise ToolchainError("tla2tools.jar not found. Run: planproof setup-tools")
    return jar


def available() -> bool:
    try:
        find_java()
        find_tla()
    except ToolchainError:
        return False
    return True


def _download(url: str, sha256: str, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".partial")
    with urllib.request.urlopen(url, timeout=120) as response, partial.open("wb") as out:  # noqa: S310
        shutil.copyfileobj(response, out)
    actual = hashlib.sha256(partial.read_bytes()).hexdigest()
    if actual != sha256:
        partial.unlink()
        raise ToolchainError(f"Checksum mismatch for {url}: {actual}")
    partial.replace(target)


def setup() -> list[str]:
    """Install whatever is missing below ``.tools/``; nothing outside is touched."""
    messages = []
    jar = tools_dir() / "tla2tools.jar"
    if not jar.is_file():
        _download(TLA_URL, TLA_SHA256, jar)
        messages.append(f"Installed TLC {TLA_VERSION}.")
    try:
        find_java()
    except ToolchainError:
        if sys.platform not in JRE or platform.machine().lower() not in {"amd64", "x86_64"}:
            raise ToolchainError(
                "No pinned JRE for this platform; install Java 11 or newer."
            ) from None
        url, sha256 = JRE[sys.platform]
        archive = tools_dir() / url.rsplit("/", 1)[-1]
        _download(url, sha256, archive)
        target = tools_dir() / "jre"
        if archive.suffix == ".zip":
            with zipfile.ZipFile(archive) as bundle:
                bundle.extractall(target)  # noqa: S202 - checksum verified above
        else:
            with tarfile.open(archive) as bundle:
                bundle.extractall(target, filter="data")
        archive.unlink()
        messages.append(f"Installed Temurin JRE {JRE_VERSION}.")
    return messages or ["All tools are already installed."]
