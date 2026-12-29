"""Print docs/RESEARCH_REPORT.md as a PDF.  Run: python scripts/report_pdf.py"""

from __future__ import annotations

from pathlib import Path

import markdown
from playwright.sync_api import sync_playwright

DOCS = Path(__file__).parents[1] / "docs"
STYLE = """
@page{size:A4;margin:22mm 20mm}
body{font:10.5pt/1.5 Georgia,'Times New Roman',serif;color:#111726}
h1{font-size:21pt;line-height:1.2;margin:0 0 6pt}
h2{font-size:14pt;margin:18pt 0 6pt;break-after:avoid}
p,li{orphans:3;widows:3}
img{width:100%;border-radius:6px;margin:4pt 0}
p:has(img){break-inside:avoid}
table{border-collapse:collapse;width:100%;font-size:9pt;margin:8pt 0;break-inside:avoid}
th,td{border-bottom:1px solid #c5cbda;padding:4pt 6pt;text-align:left}
code{font:9pt Consolas,monospace}
a{color:#5b34d6;text-decoration:none}
ol li{margin-bottom:3pt}
"""


def main() -> None:
    text = (DOCS / "RESEARCH_REPORT.md").read_text("utf-8")
    base = "https://github.com/MiladMohammadi-AI/planproof/blob/main/docs/"
    for page in ("methodology.md", "limitations.md", "results.md"):
        text = text.replace(f"]({page})", f"]({base}{page})")
    body = markdown.markdown(text, extensions=["tables", "sane_lists"])
    source = DOCS / "report.tmp.html"
    source.write_text(
        f'<!doctype html><html lang="en"><meta charset="utf-8"><title>PlanProof</title>'
        f"<style>{STYLE}</style>{body}</html>",
        encoding="utf-8",
    )
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page_ = browser.new_page()
            page_.goto(source.as_uri(), wait_until="load")
            page_.pdf(
                path=DOCS / "RESEARCH_REPORT.pdf",
                prefer_css_page_size=True,
                print_background=True,
                display_header_footer=True,
                header_template="<span></span>",
                footer_template='<div style="font-size:8px;width:100%;text-align:center">'
                '<span class="pageNumber"></span></div>',
            )
            browser.close()
    finally:
        source.unlink()
    print("wrote docs/RESEARCH_REPORT.pdf")


if __name__ == "__main__":
    main()
