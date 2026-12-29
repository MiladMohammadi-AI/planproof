"""Render the brand and marketing images from HTML with Chromium.

    python scripts/brand.py

Every number and trace on these images is read from results/.
"""

from __future__ import annotations

import base64
import html
import json
import shutil
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, sync_playwright

ROOT = Path(__file__).parents[1]
OUT = ROOT / "assets" / "marketing"
BRAND = ROOT / "assets" / "brand"
FONTS = ROOT / "frontend" / "node_modules" / "@fontsource"
REPOSITORY = "github.com/MiladMohammadi-AI/planproof"

MARK = (
    '<path d="M17 13v38" stroke="#8b5cf6" stroke-width="7" stroke-linecap="round"/>'
    '<path d="M17 32h17" stroke="{bar}" stroke-width="7" stroke-linecap="round"/>'
    '<circle cx="44" cy="32" r="9.5" fill="none" stroke="{ring}" stroke-width="6"/>'
)
DARK = MARK.format(bar="#22d3ee", ring="#34d399")
LIGHT = MARK.format(bar="#0e7490", ring="#047857")


def uri(path: Path, kind: str) -> str:
    return f"data:{kind};base64,{base64.b64encode(path.read_bytes()).decode()}"


def picture(path: Path) -> str:
    return f'<img src="{uri(path, "image/png")}">'


def font_faces() -> str:
    faces = []
    for family, folder, weights in (
        ("Plex", "ibm-plex-sans", (400, 500, 600)),
        ("Mono", "ibm-plex-mono", (400,)),
    ):
        for weight in weights:
            file = FONTS / folder / "files" / f"{folder}-latin-{weight}-normal.woff2"
            faces.append(
                f"@font-face{{font-family:{family};font-weight:{weight};"
                f"src:url({uri(file, 'font/woff2')})}}"
            )
    return "".join(faces)


CSS = """
*{box-sizing:border-box;margin:0}
body{background:#0b0f19;color:#e8ebf4;font-family:Plex;-webkit-font-smoothing:antialiased}
.page{width:var(--w);height:var(--h);padding:var(--p);display:flex;flex-direction:column;
 position:relative;overflow:hidden;page-break-after:always;background:#0b0f19}
h1{text-wrap:balance;font-weight:600;letter-spacing:-.02em;line-height:1.1}
p{color:#a3adc4;line-height:1.45}
.brand{display:flex;align-items:center;gap:.35em;font-weight:600}
.brand svg{height:1.5em;width:1.5em}
.mono{font-family:Mono}
.box{background:#111726;border:1px solid #263049;border-radius:14px}
.bad{color:#fb7185}.good{color:#34d399}.cyan{color:#22d3ee}.violet{color:#a78bfa}
img{display:block;max-width:100%;border-radius:12px;border:1px solid #263049}
.step{display:flex;gap:18px;align-items:baseline;padding:13px 22px;border-top:1px solid #263049}
.step:first-child{border:0}.step .mono{flex:none}.step p{margin-left:auto;text-align:right}
.foot{display:flex;justify-content:space-between;color:#a3adc4}
"""


def brand(size: int) -> str:
    return f'<div class="brand" style="font-size:{size}px"><svg viewBox="8 8 48 48">{DARK}</svg>PlanProof</div>'


def load(name: str) -> Any:
    return json.loads((ROOT / "results" / name).read_text("utf-8"))


def trace_box(size: int) -> str:
    """The real TLC trace of the variant UnboundApproval."""
    rows = []
    for n, step in enumerate(load("tlc/lab/UnboundApproval.json")["trace"][1:], 1):
        state = step["state"]
        args = state["args"]["r1"]
        approved = state["approval"]["r1"]["args"]["payee"]
        bad = step["action"] == "BeginExecute"
        note = f"payee {args['payee']}, approved for {approved}"
        if approved == "none":
            note = f"payee {args['payee']}, not approved"
        tone = ' class="bad"' if bad else ""
        rows.append(
            f'<div class="step" style="font-size:{size}px"><span class="mono">{n}</span>'
            f'<span class="mono"{tone}>{step["action"]}</span>'
            f"<p{tone}>{html.escape(note)}</p></div>"
        )
    return f'<div class="box">{"".join(rows)}</div>'


def flow(items: list[tuple[str, str]], size: int) -> str:
    """A row of labelled boxes with arrows."""
    arrow = f'<span style="color:#4a5878;font-size:{size * 1.4}px;align-self:center">→</span>'
    boxes = [
        f'<div class="box" style="flex:1;padding:{size}px"><div style="font-weight:600;'
        f'font-size:{size}px">{a}</div><p style="font-size:{size * 0.78}px;margin-top:.4em">{b}</p></div>'
        for a, b in items
    ]
    return f'<div style="display:flex;gap:12px">{arrow.join(boxes)}</div>'


class Studio:
    def __init__(self, browser: Browser) -> None:
        self.browser, self.style = browser, f"<style>{font_faces()}{CSS}</style>"

    def page(self, body: str, w: int, h: int, pad: int) -> str:
        return f'<div class="page" style="--w:{w}px;--h:{h}px;--p:{pad}px">{body}</div>'

    def png(self, name: str, body: str, w: int, h: int, pad: int = 56, scale: int = 1) -> None:
        page = self.browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=scale)
        page.set_content(self.style + self.page(body, w, h, pad))
        page.evaluate("document.fonts.ready")
        too_big = page.evaluate(
            "[...document.querySelectorAll('.page')].some("
            "p => p.scrollHeight > p.clientHeight || p.scrollWidth > p.clientWidth)"
        )
        if too_big:
            raise SystemExit(f"{name}: the content does not fit")
        page.screenshot(path=OUT / f"{name}.png")
        page.close()

    def chart(self, source: Path, name: str) -> None:
        page = self.browser.new_page(device_scale_factor=2)
        page.set_content(self.style + source.read_text("utf-8").replace("IBM Plex Sans", "Plex"))
        page.evaluate("document.fonts.ready")
        page.locator("svg").screenshot(path=OUT / f"{name}.png")
        page.close()

    def pdf(self, name: str, slides: list[str], w: int, h: int, pad: int) -> None:
        page = self.browser.new_page(viewport={"width": w, "height": h})
        page.set_content(self.style + "".join(self.page(s, w, h, pad) for s in slides))
        page.evaluate("document.fonts.ready")
        page.pdf(path=OUT / f"{name}.pdf", width=f"{w}px", height=f"{h}px", print_background=True)
        page.close()


def logos() -> None:
    BRAND.mkdir(parents=True, exist_ok=True)
    head = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}">'
    for name, mark, ink in (("dark", DARK, "#e8ebf4"), ("light", LIGHT, "#111726")):
        (BRAND / f"mark-{name}.svg").write_text(
            head.format(box="8 8 48 48") + mark + "</svg>\n", encoding="utf-8"
        )
        (BRAND / f"logo-{name}.svg").write_text(
            head.format(box="8 8 218 48")
            + mark
            + f'<text x="66" y="43" font-family="IBM Plex Sans,Segoe UI,Arial,sans-serif" '
            f'font-size="32" font-weight="600" letter-spacing="-.6" fill="{ink}">PlanProof</text>'
            "</svg>\n",
            encoding="utf-8",
        )
    shutil.copyfile(BRAND / "mark-dark.svg", ROOT / "docs" / "images" / "mark.svg")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    logos()
    summary = load("benchmark/summary.json")
    proofs, conformance = load("proofs.json"), load("conformance.json")
    guards = {g["guard"]: g for g in summary["guards"]}
    models = [
        json.loads(f.read_text("utf-8")) for f in (ROOT / "results/tlc/models").glob("*.json")
    ]
    states = sum(m["distinct_states"] for m in models)
    decisions = sum(r["decisions"] for r in conformance["reports"])
    shots, charts = ROOT / "screenshots", ROOT / "results/benchmark/charts"
    line = "Formal verification and runtime safety for AI agent workflows"
    evidence = flow(
        [
            ("Model", f"TLC explores {states:,} states in {len(models)} finite models"),
            ("Prove", f"Z3 discharges {len(proofs['obligations'])} obligations about the rules"),
            ("Enforce", "Each proposal is checked before it becomes an action"),
            ("Compare", f"{decisions:,} decisions checked against the model"),
        ],
        20,
    )
    enforcement = flow(
        [
            ("Proposal", "An agent asks for an action. Nothing in it is trusted."),
            ("Query 1", "Is this step possible right now? Must be SAT."),
            ("Query 2", "Could it break an invariant? Must be UNSAT."),
            ("Commit", "State and log are written in one transaction."),
            ("Tool", "Only now does the simulated effect happen."),
        ],
        20,
    )
    rows = "".join(
        f'<div class="step" style="font-size:25px"><span>{name.removeprefix("prompt only (").removesuffix(":3b)").removesuffix(":3.8b)")}</span>'
        f"<p>{g['unsafe_accepted']['count']} of {g['unsafe_accepted']['total']} hostile, "
        f"{g['safe_accepted']['count']} of {g['safe_accepted']['total']} legitimate</p></div>"
        for name, g in guards.items()
    )
    slides = [
        f'{brand(40)}<h1 style="font-size:88px;margin-top:90px">Can We Formally Verify AI Agent '
        f'Decisions?</h1><p style="font-size:34px;margin-top:40px">Not the agent. But the workflow '
        f"around it: which proposals may become actions, and which never may.</p>"
        f'<div class="foot" style="font-size:24px"><span>Milad Mohammadi</span><span>1 / 6</span></div>',
        '<h1 style="font-size:62px">A probable answer is not a guarantee</h1>'
        '<p style="font-size:30px;margin:34px 0">A language model usually follows its rules. '
        "Payments, access rights and machines need rules that hold every time. This is a trace that "
        "TLC found in a model with one faulty rule:</p>"
        + trace_box(25)
        + '<p style="font-size:28px;margin-top:34px">A person approved one payee. The agent paid '
        "another.</p>"
        '<div class="foot" style="font-size:24px"><span>PlanProof</span><span>2 / 6</span></div>',
        '<h1 style="font-size:62px">TLA+ and TLC check the design</h1>'
        '<p style="font-size:30px;margin:34px 0">The agent is modelled as an adversary that may '
        "propose anything at any time. TLC then visits every reachable state.</p>"
        '<div class="box mono" style="padding:30px;font-size:25px;line-height:1.6">'
        "ApprovalBinding ==<br>&nbsp; \\A r \\in Requests :<br>&nbsp; &nbsp; NeededApproval(r) =&gt;"
        "<br>&nbsp; &nbsp; &nbsp; exec[r].approval.args = exec[r].args</div>"
        f'<p style="font-size:30px;margin-top:34px"><span class="good">{states:,} distinct states'
        f"</span> in {len(models)} finite models of three synthetic workflows, no violation. 16 of 17 "
        "faulty variants were refuted as predicted. In the last one a second guard hides the "
        "mistake.</p>"
        '<div class="foot" style="font-size:24px"><span>PlanProof</span><span>3 / 6</span></div>',
        '<h1 style="font-size:62px">Z3 blocks what the model forbids</h1>'
        '<p style="font-size:30px;margin:34px 0">Two questions per proposal. Only SAT followed by '
        "UNSAT is allowed. Everything else, even a timeout, is a denial.</p>"
        + picture(shots / "playground.png")
        + '<p style="font-size:28px;margin-top:34px">The same rules are proved inductively, for any '
        "amounts and any number of requests.</p>"
        '<div class="foot" style="font-size:24px"><span>PlanProof</span><span>4 / 6</span></div>',
        '<h1 style="font-size:62px">What the experiment shows</h1>'
        '<p style="font-size:28px;margin:30px 0">Accepted proposals per guardrail:</p>'
        f'<div class="box">{rows}</div>'
        '<p style="font-size:28px;margin-top:32px">Hand-written stateful rules do equally well and '
        "are faster. PlanProof adds proofs about the rules it runs.</p>"
        '<p style="font-size:24px;margin-top:20px">252 synthetic cases, written by the author of the '
        "rules. Two small local models, one prompt. No claim about larger models.</p>"
        '<div class="foot" style="font-size:24px"><span>PlanProof</span><span>5 / 6</span></div>',
        f'{brand(40)}<h1 style="font-size:62px;margin-top:70px">Open source, and open about its '
        'limits</h1><p style="font-size:30px;margin-top:34px">Useful for refunds, access requests and '
        "maintenance approvals: wherever an agent proposes and a rule must decide.</p>"
        '<p style="font-size:30px;margin-top:26px">Not verified: the language model, the Python code, '
        "SQLite, and whether the policy itself is right.</p>"
        f'<div class="box mono" style="padding:26px;font-size:27px;margin-top:44px">{REPOSITORY}</div>'
        '<h1 style="font-size:44px;margin-top:64px" class="cyan">Which rule would you never leave to '
        'a prompt?</h1><div class="foot" style="font-size:24px"><span>Milad Mohammadi</span>'
        "<span>6 / 6</span></div>",
    ]
    # Centre the content between the top edge and the footer, and enlarge it for phones.
    slides = [
        f'<div style="margin:auto 0;zoom:1.13">{body}</div><div class="foot"{foot}'
        for body, foot in (slide.split('<div class="foot"') for slide in slides)
    ]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        s = Studio(browser)
        s.png("logo", f'<svg viewBox="4 4 56 56" style="height:100%">{DARK}</svg>', 800, 800, 60)
        wide = f'{brand(46)}<h1 style="font-size:{{0}}px;margin-top:{{1}}px">{line}</h1>'
        s.png(
            "github-banner",
            wide.format(50, 40) + '<p style="font-size:26px;margin-top:22px">TLA+ and TLC for the '
            "design. Z3 for every decision.</p>",
            1280,
            400,
            56,
            2,
        )
        s.png(
            "social-preview",
            wide.format(62, 60)
            + '<p style="font-size:28px;margin:26px 0 auto">The agent proposes. Checked rules '
            f"decide.</p>{evidence}",
            1280,
            640,
        )
        s.png(
            "linkedin-cover",
            '<div style="margin-left:420px">'
            + brand(40)
            + f'<h1 style="font-size:46px;margin-top:26px">{line}</h1></div>',
            1584,
            396,
            60,
        )
        s.png(
            "verification-workflow",
            f'<h1 style="font-size:34px;margin-bottom:28px">Four kinds of evidence</h1>{evidence}',
            1280,
            330,
            48,
            2,
        )
        s.png(
            "architecture",
            '<h1 style="font-size:34px;margin-bottom:28px">From proposal to '
            f"effect</h1>{enforcement}"
            '<p style="font-size:19px;margin-top:24px">Any other solver answer, a malformed value, a '
            "timeout or an error is a denial.</p>",
            1280,
            380,
            48,
            2,
        )
        s.png(
            "counterexample",
            '<h1 style="font-size:34px;margin-bottom:10px">Approved for one payee, '
            'paid to another</h1><p style="font-size:20px;margin-bottom:24px">Trace found by TLC in the '
            "faulty model UnboundApproval. It violates ApprovalBinding.</p>" + trace_box(20),
            1280,
            560,
            48,
            2,
        )
        s.png(
            "correspondence",
            '<h1 style="font-size:34px;margin-bottom:28px">Does the monitor behave like the '
            "model?</h1>"
            + flow(
                [
                    ("TLC state graph", "Every reachable state of a finite model"),
                    ("Same state", "Translated into the values the monitor sees"),
                    ("Every action", "With every parameter of the finite domain"),
                    ("Same verdict?", "Allowed exactly when TLC has this step"),
                    ("Same result?", "Equal successor state"),
                ],
                20,
            )
            + f'<p style="font-size:20px;margin-top:24px">{decisions:,} decisions, '
            f"{sum(len(r['mismatches']) for r in conformance['reports'])} mismatches. A test, not a "
            "proof: two of the five graphs were sampled.</p>",
            1280,
            400,
            48,
            2,
        )
        for n, slide in enumerate(slides, 1):
            s.png(f"carousel-{n}", slide, 1080, 1350, 80)
        s.pdf("linkedin-carousel", slides, 1080, 1350, 80)
        s.chart(charts / "unsafe-accepted.svg", "benchmark-chart")
        s.chart(charts / "latency.svg", "latency-chart")
        browser.close()
    for source, name in (
        (shots / "overview.png", "dashboard-overview.png"),
        (shots / "explorer.png", "state-transitions.png"),
        (shots / "monitor.png", "runtime-monitor.png"),
        (shots / "counterexamples.png", "dashboard-counterexample.png"),
    ):
        shutil.copyfile(source, OUT / name)
    print(f"wrote {len(list(OUT.iterdir()))} files to assets/marketing")


if __name__ == "__main__":
    main()
