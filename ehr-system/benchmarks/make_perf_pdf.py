"""
Build a precise, simple PDF of the performance test results.

Reads the fresh benchmark CSVs in results/ plus results/e2e.json (end-to-end
numbers captured from api_bench) and renders a tables-only PDF via xhtml2pdf.
No prose, no extra commentary — just the measured results.

    python -m benchmarks.make_perf_pdf
"""
from __future__ import annotations

import csv
import datetime as dt
import json
from pathlib import Path

from xhtml2pdf import pisa

RESULTS = Path(__file__).resolve().parent.parent / "results"
OUT = RESULTS.parent.parent / "docs" / "reports" / "MedLedger-Performance-Results.pdf"


def _csv(name):
    p = RESULTS / f"{name}.csv"
    if not p.exists():
        return [], []
    with p.open() as f:
        r = list(csv.reader(f))
    return r[0], r[1:]


def _fmt(x):
    try:
        v = float(x)
    except (ValueError, TypeError):
        return str(x)
    if v == int(v):
        return f"{int(v):,}"          # whole numbers: 2, 384, 97 (no .00)
    if abs(v) >= 1:
        return f"{v:,.2f}"            # 2,557.81
    return f"{v:.4f}".rstrip("0").rstrip(".")   # 0.4, 0.0105


def _table(headers, rows, hmap=None):
    hmap = hmap or {}
    head = "".join(f"<th>{hmap.get(h, h)}</th>" for h in headers)
    body = ""
    for row in rows:
        body += "<tr>" + "".join(f"<td>{_fmt(c)}</td>" for c in row) + "</tr>"
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def _section(title, caption, table_html):
    return f"<h2>{title}</h2><p class='cap'>{caption}</p>{table_html}"


def _img(name, width_cm=12):
    p = RESULTS / f"{name}.png"
    return (f'<div><img src="{p}" style="width:{width_cm}cm;" /></div>'
            if p.exists() else "")


def _make_e2e_chart(e2e):
    """Horizontal bar chart of mean end-to-end latency (log scale)."""
    lat = e2e.get("latency", [])
    if not lat:
        return
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ops = [r["op"].split(" (")[0] for r in lat]
    means = [float(r["mean"]) for r in lat]
    fig, ax = plt.subplots(figsize=(7, 3.2))
    ax.barh(ops[::-1], means[::-1], color="#0bb583")
    ax.set_xscale("log")
    ax.set_xlabel("mean latency (ms, log scale)")
    ax.grid(axis="x", ls=":", alpha=0.5)
    fig.tight_layout()
    fig.savefig(RESULTS / "e2e_latency.png", dpi=130)
    plt.close(fig)


def build_html():
    e2e = {}
    ej = RESULTS / "e2e.json"
    if ej.exists():
        e2e = json.loads(ej.read_text())
    _make_e2e_chart(e2e)

    parts = []

    # environment
    env = e2e.get("environment", {})
    env_rows = [[k, v] for k, v in env.items()]
    if env_rows:
        parts.append(_section("Test environment", "",
                              _table(["Parameter", "Value"], env_rows)))

    # end-to-end latency
    lat = e2e.get("latency", [])
    if lat:
        rows = [[r["op"], r["mean"], r["median"], r["p95"], r["min"], r["max"]]
                for r in lat]
        parts.append(_section(
            "1. End-to-end operation latency (ms)",
            "Measured over the live REST API on the full stack.",
            _table(["Operation", "Mean", "Median", "p95", "Min", "Max"], rows))
            + _img("e2e_latency", 13))

    # throughput
    tput = e2e.get("throughput", [])
    if tput:
        rows = [[r["workload"], r["ops_per_s"]] for r in tput]
        parts.append(_section("2. Throughput (ops/s)", "",
                              _table(["Workload", "Ops/s"], rows)))

    # blockchain
    bc = e2e.get("blockchain", [])
    if bc:
        rows = [[r["metric"], r["value"]] for r in bc]
        parts.append(_section("3. Blockchain (Hyperledger Fabric)", "",
                              _table(["Metric", "Value"], rows)))

    # ---- crypto primitives (from CSVs) ----
    h, rows = _csv("maabe_vs_attrs")
    if rows:
        parts.append(_section("4. MA-ABE / CP-ABE vs #attributes (ms)", "",
                              _table(h, rows, {"num_attributes": "#attrs",
                              "keygen_ms": "KeyGen", "encrypt_ms": "Encrypt",
                              "decrypt_ms": "Decrypt"})) + _img("maabe_vs_attrs"))

    h, rows = _csv("absa_verify_vs_count")
    if rows:
        parts.append(_section("5. ABSA aggregate verification vs #signatures (ms)", "",
                              _table(h, rows, {"num_signatures": "#signatures",
                              "verify_ms": "Verify"})) + _img("absa_verify_vs_count"))

    h, rows = _csv("paillier_keygen")
    if rows:
        parts.append(_section("6. Paillier key generation vs key size (ms)", "",
                              _table(h, rows, {"bits": "Key bits",
                              "keygen_ms": "KeyGen"})) + _img("paillier_keygen"))
    h, rows = _csv("paillier_ops")
    if rows:
        parts.append(_section("7. Paillier homomorphic operations (ms)", "",
                              _table(h, rows, {"input_size": "Input size",
                              "add_ms": "Add", "mul_ms": "Scalar-mul", "dec_ms": "Decrypt"}))
                              + _img("paillier_ops"))

    h, rows = _csv("bgw_vs_recipients")
    if rows:
        parts.append(_section("8. BGW broadcast encryption vs #recipients", "",
                              _table(h, rows, {"num_recipients": "#recipients",
                              "encrypt_ms": "Encrypt (ms)", "decrypt_ms": "Decrypt (ms)",
                              "header_bytes": "Header (bytes)"}))
                              + _img("bgw_time_vs_recipients") + _img("bgw_header_size"))

    date = dt.date.today().isoformat()
    css = """
    @page { size: A4; margin: 2cm; }
    body { font-family: Helvetica, Arial, sans-serif; color: #111; font-size: 10pt; }
    h1 { font-size: 17pt; margin: 0 0 2pt 0; }
    .sub { color: #555; font-size: 9pt; margin: 0 0 14pt 0; }
    h2 { font-size: 11pt; margin: 14pt 0 4pt 0; color: #0b6; }
    .cap { color: #555; font-size: 8.5pt; margin: 0 0 4pt 0; }
    table { width: 100%; border-collapse: collapse; margin-bottom: 6pt; }
    th, td { border: 0.5pt solid #bbb; padding: 3pt 5pt; text-align: right; font-size: 9pt; }
    th { background: #eef7f2; text-align: right; }
    th:first-child, td:first-child { text-align: left; }
    """
    body = "".join(parts)
    return f"""<html><head><style>{css}</style></head><body>
    <h1>MedLedger — Performance Test Results</h1>
    <p class="sub">Hybrid blockchain-edge EHR system · measured {date}</p>
    {body}
    </body></html>"""


def main():
    html = build_html()
    with OUT.open("wb") as f:
        pisa.CreatePDF(html, dest=f)
    print(f"[✓] wrote {OUT}")


if __name__ == "__main__":
    main()
