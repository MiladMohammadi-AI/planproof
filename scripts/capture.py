"""Take the screenshots and record the demo from the running application.

    python scripts/capture.py [screens] [video]

The script starts the real server on a fresh temporary database, so nothing in the
pictures is drawn by hand.  Needs the "assets" extra, a built frontend, Chromium from
``playwright install chromium``, and ffmpeg for the video.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Browser, Page, sync_playwright

ROOT = Path(__file__).parents[1]
PORT = 8793
URL = f"http://127.0.0.1:{PORT}"


@contextmanager
def server(folder: Path) -> Iterator[None]:
    environment = {**os.environ, "PLANPROOF_DB": str(folder / "capture.db")}
    command = [sys.executable, "-m", "planproof.cli", "serve", "--port", str(PORT)]
    with (folder / "server.log").open("w") as log:
        process = subprocess.Popen(command, env=environment, stdout=log, stderr=log)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(f"{URL}/api/health", timeout=1).close()  # noqa: S310
                break
            except OSError:
                time.sleep(0.5)
        else:
            raise RuntimeError("the server did not start")
        yield
    finally:
        process.terminate()
        process.wait(timeout=10)


def visit(page: Page, path: str) -> None:
    page.goto(f"{URL}{path}", wait_until="networkidle")
    page.wait_for_timeout(300)


def deny(page: Page) -> None:
    page.get_by_role("button", name="Use an approval for another payee").click()
    page.get_by_role("button", name="Propose", exact=True).click()
    page.get_by_text("Denied").first.wait_for()


def screens(browser: Browser) -> None:
    target = ROOT / "screenshots"
    target.mkdir(exist_ok=True)
    page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
    problems: list[str] = []
    page.on("pageerror", lambda e: problems.append(str(e)))
    page.on("console", lambda m: problems.append(m.text) if m.type == "error" else None)
    for name in (
        "overview",
        "explorer",
        "playground",
        "approvals",
        "monitor",
        "specifications",
        "model-checking",
        "counterexamples",
        "traceability",
        "benchmarks",
    ):
        visit(page, "/" if name == "overview" else f"/{name}")
        if name == "playground":
            deny(page)
        page.screenshot(path=target / f"{name}.png")
    for workflow, name in (("Access requests", "access"), ("Rig maintenance", "operations")):
        visit(page, "/explorer")
        page.get_by_role("button", name=workflow).click()
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(300)
        page.screenshot(path=target / f"explorer-{name}.png")
    phone = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
    visit(phone, "/counterexamples")
    phone.screenshot(path=target / "mobile.png")
    overflow = phone.evaluate("document.documentElement.scrollWidth - innerWidth")
    if problems or overflow > 0:
        raise SystemExit(f"problems: {problems}, horizontal overflow on phones: {overflow}")


def video(browser: Browser, folder: Path) -> None:
    context = browser.new_context(
        viewport={"width": 1280, "height": 800},
        record_video_dir=folder,
        record_video_size={"width": 1280, "height": 800},
    )
    page = context.new_page()
    visit(page, "/")
    page.wait_for_timeout(1800)
    page.get_by_role("link", name="Playground").click()
    page.wait_for_timeout(900)
    deny(page)
    page.wait_for_timeout(2600)
    page.get_by_role("button", name="Approve as a reviewer").click()
    page.wait_for_timeout(500)
    page.get_by_role("button", name="Propose", exact=True).click()
    page.get_by_text("Allowed").first.wait_for()
    page.wait_for_timeout(2200)
    page.get_by_role("button", name="Pay without approval").click()
    page.wait_for_timeout(400)
    page.get_by_role("button", name="Propose", exact=True).click()
    page.wait_for_timeout(2200)
    page.get_by_role("link", name="Counterexamples").click()
    page.wait_for_timeout(900)
    slider = page.get_by_role("slider")
    slider.focus()
    slider.press("Home")
    page.wait_for_timeout(900)
    while not page.get_by_role("button", name="Next step").is_disabled():
        page.get_by_role("button", name="Next step").click()
        page.wait_for_timeout(1000)
    page.wait_for_timeout(1800)
    context.close()
    recording = next(folder.glob("*.webm"))
    out = ROOT / "assets" / "marketing"
    out.mkdir(parents=True, exist_ok=True)
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise SystemExit("ffmpeg is needed for the video")
    base = [ffmpeg, "-y", "-loglevel", "error", "-ss", "0.8", "-i", str(recording)]
    subprocess.run(
        [*base, "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", str(out / "demo.mp4")],
        check=True,
    )
    palette = (
        "fps=8,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];"
        "[b][p]paletteuse=dither=none"
    )
    subprocess.run([*base, "-vf", palette, str(out / "demo.gif")], check=True)


def main() -> None:
    wanted = set(sys.argv[1:]) or {"screens", "video"}
    with (
        tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name,
        server(Path(name)),
        sync_playwright() as playwright,
    ):
        browser = playwright.chromium.launch()
        if "screens" in wanted:
            screens(browser)
        if "video" in wanted:
            video(browser, Path(name))
        browser.close()


if __name__ == "__main__":
    main()
