"""
Build the full project report PDF — everything in one document:
cover, contents, architecture, concepts, encryption, metrics methodology,
the fresh measured performance results (tables + charts), and reproducibility.

    python -m benchmarks.make_report_pdf
"""
from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

import markdown
from xhtml2pdf import pisa

import benchmarks.make_perf_pdf as perf

ROOT = Path(__file__).resolve().parent.parent.parent      # ~/EHR
DOCS = ROOT / "docs"
OUT = ROOT / "ehr-system" / "results" / "MedLedger-Report.pdf"

# report chapters sourced from markdown docs (performance is generated separately)
DOC_CHAPTERS = [
    ("Overview & Architecture", "README.md"),
    ("Concepts", "CONCEPTS.md"),
    ("Encryption Techniques", "ENCRYPTION.md"),
    ("Metrics & Methodology", "METRICS.md"),
]
REPRO = ("Reproducibility & Setup", "INSTALLATION.md")

MD_EXT = ["tables", "fenced_code", "sane_lists"]

# xhtml2pdf has no emoji font; drop emoji so they don't render as tofu boxes
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\U00002190-\U000021FF\U00002600-\U000027BF\U00002B00-\U00002BFF️✅⚠✓✔•]")

# box-drawing chars (used in ASCII diagrams) also have no glyph -> map to ASCII
_BOX = str.maketrans({
    "─": "-", "━": "-", "═": "=", "│": "|", "┃": "|", "║": "|",
    "┌": "+", "┐": "+", "└": "+", "┘": "+", "├": "+", "┤": "+", "┬": "+",
    "┴": "+", "┼": "+", "╔": "+", "╗": "+", "╚": "+", "╝": "+", "╠": "+",
    "╣": "+", "╦": "+", "╩": "+", "╬": "+",
    "▶": ">", "►": ">", "◀": "<", "▼": "v", "▲": "^", "└": "+",
})


def _md(path: Path) -> str:
    text = path.read_text().translate(_BOX)
    return _EMOJI.sub("", markdown.markdown(text, extensions=MD_EXT))


def _perf_body() -> str:
    """Reuse the performance generator's sections (regenerates charts too)."""
    full = perf.build_html()
    body = full.split("<body>", 1)[1].rsplit("</body>", 1)[0]
    i = body.find("<h2>")                 # drop the perf-doc title, keep sections
    return body[i:] if i >= 0 else body


def build() -> str:
    date = dt.date.today().isoformat()
    chapters = [t for t, _ in DOC_CHAPTERS] + ["Performance Results (measured)", REPRO[0]]

    parts = []
    # cover
    parts.append(
        '<div class="cover">'
        '<div class="cover-title">MedLedger</div>'
        '<div class="cover-sub">Hybrid Blockchain-Edge EHR System with '
        'Attribute-Based Cryptographic Mechanisms</div>'
        f'<div class="cover-meta">Project Report &middot; {date}</div>'
        '</div>')
    # contents
    toc = "".join(f"<li>{t}</li>" for t in chapters)
    parts.append(f'<h1 class="chapter">Contents</h1><ol class="toc">{toc}</ol>')

    n = 1
    for title, fname in DOC_CHAPTERS:
        p = DOCS / fname
        if p.exists():
            parts.append(f'<h1 class="chapter">{n}. {title}</h1>{_md(p)}')
            n += 1
    # performance (fresh measured data)
    parts.append(f'<h1 class="chapter">{n}. Performance Results (measured)</h1>{_perf_body()}')
    n += 1
    # reproducibility
    p = DOCS / REPRO[1]
    if p.exists():
        parts.append(f'<h1 class="chapter">{n}. {REPRO[0]}</h1>{_md(p)}')

    css = """
    @page { size: A4; margin: 2cm; @frame footer { -pdf-frame-content: footer;
            bottom: 1cm; height: 1cm; } }
    body { font-family: Helvetica, Arial, sans-serif; color: #1a1a1a; font-size: 10pt; line-height: 1.4; }
    .cover { margin-top: 7cm; text-align: center; }
    .cover-title { font-size: 40pt; font-weight: bold; color: #0b8f66; }
    .cover-sub { font-size: 14pt; color: #333; margin-top: 10pt; }
    .cover-meta { font-size: 10pt; color: #777; margin-top: 24pt; }
    h1.chapter { page-break-before: always; font-size: 18pt; color: #0b8f66;
                 border-bottom: 1.5pt solid #0b8f66; padding-bottom: 3pt; margin-bottom: 10pt; }
    h2 { font-size: 12.5pt; color: #0a6; margin: 12pt 0 4pt 0; }
    h3 { font-size: 11pt; color: #333; margin: 10pt 0 3pt 0; }
    p, li { font-size: 10pt; }
    ol.toc li { font-size: 11pt; margin: 3pt 0; }
    table { width: 100%; border-collapse: collapse; margin: 6pt 0; }
    th, td { border: 0.5pt solid #bbb; padding: 3pt 5pt; font-size: 8.5pt; text-align: left; }
    th { background: #eef7f2; }
    code { font-family: Courier, monospace; font-size: 8.5pt; background: #f3f3f3; }
    pre { background: #f5f5f5; border: 0.5pt solid #ddd; padding: 5pt; font-size: 8pt;
          font-family: Courier, monospace; }
    img { max-width: 13cm; }
    blockquote { border-left: 2pt solid #0b8f66; margin: 6pt 0; padding: 2pt 8pt; color: #555; }
    .cap { color: #666; font-size: 8.5pt; }
    """
    footer = '<div id="footer" style="text-align:center;color:#999;font-size:8pt;">MedLedger — Project Report</div>'
    return (f'<html><head><style>{css}</style></head><body>{footer}'
            f'{"".join(parts)}</body></html>')


def main():
    html = build()
    with OUT.open("wb") as f:
        pisa.CreatePDF(html, dest=f)
    print(f"[✓] wrote {OUT}")


if __name__ == "__main__":
    main()
