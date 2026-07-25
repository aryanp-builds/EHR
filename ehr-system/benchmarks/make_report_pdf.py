"""
Build ONE self-contained project-report PDF (simple language, ~8-10 pages):
cover, overview, tech stack, architecture, file structure, workflow flowchart,
how the cryptography works, real-stack (Tier B) installation, and the measured
performance results with charts.

    python -m benchmarks.make_report_pdf
"""
from __future__ import annotations

import csv
import datetime as dt
import json
from pathlib import Path

from xhtml2pdf import pisa

ROOT = Path(__file__).resolve().parent.parent.parent      # ~/EHR
RESULTS = ROOT / "ehr-system" / "results"
OUT = RESULTS / "MedLedger-Report.pdf"


# ---------------------------------------------------------------- helpers
def _csv(name):
    p = RESULTS / f"{name}.csv"
    if not p.exists():
        return [], []
    rows = list(csv.reader(p.open()))
    return rows[0], rows[1:]


def _num(x):
    try:
        v = float(x)
    except (ValueError, TypeError):
        return str(x)
    if v == int(v):
        return f"{int(v):,}"
    if abs(v) >= 1:
        return f"{v:,.2f}"
    return f"{v:.4f}".rstrip("0").rstrip(".")


def _table(headers, rows):
    head = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{_num(c)}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><tr>{head}</tr>{body}</table>"


def _img(name, w=12):
    p = RESULTS / f"{name}.png"
    return f'<div class="fig"><img src="{p}" style="width:{w}cm;" /></div>' if p.exists() else ""


def _read(text):
    return f'<p class="read">{text}</p>'


# ---------------------------------------------------------------- charts
def _make_flowchart():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch

    steps = [
        "Patient encrypts the record (attribute-based encryption)",
        "Encrypted file is stored on IPFS and gets an address (CID)",
        "The CID + access rule are recorded on the blockchain",
        "Doctor requests access to the record",
        "Patient grants consent (recorded on-chain)",
        "Doctor decrypts and views the record",
        "Doctor publishes an encrypted diagnosis report",
        "Patient reads the diagnosis",
    ]
    n = len(steps)
    fig, ax = plt.subplots(figsize=(7, 0.66 * n))
    ax.set_xlim(0, 10)
    ax.set_ylim(-0.3, n)
    ax.axis("off")
    for i, s in enumerate(steps):
        y = n - 1 - i
        ax.add_patch(FancyBboxPatch((0.4, y + 0.12), 9.2, 0.62,
                     boxstyle="round,pad=0.03", fc="#e8f7f1", ec="#0b8f66", lw=1.2))
        ax.text(5, y + 0.43, f"{i + 1}. {s}", ha="center", va="center", fontsize=9)
        if i < n - 1:                      # arrow points DOWN to the next step
            ax.annotate("", xy=(5, y - 0.18), xytext=(5, y + 0.10),
                        arrowprops=dict(arrowstyle="-|>", color="#0b8f66", lw=1.6))
    fig.tight_layout(pad=0.2)
    fig.savefig(RESULTS / "flowchart.png", dpi=130)
    plt.close(fig)


def _make_e2e_chart(e2e):
    lat = e2e.get("latency", [])
    if not lat:
        return
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ops = [r["op"].split(" (")[0] for r in lat]
    means = [float(r["mean"]) for r in lat]
    fig, ax = plt.subplots(figsize=(7, 3))
    ax.barh(ops[::-1], means[::-1], color="#0bb583")
    ax.set_xscale("log")
    ax.set_xlabel("mean latency (ms, log scale)")
    ax.grid(axis="x", ls=":", alpha=0.5)
    fig.tight_layout()
    fig.savefig(RESULTS / "e2e_latency.png", dpi=130)
    plt.close(fig)


# ---------------------------------------------------------------- content
def build():
    e2e = json.loads((RESULTS / "e2e.json").read_text()) if (RESULTS / "e2e.json").exists() else {}
    _make_flowchart()
    _make_e2e_chart(e2e)
    date = dt.date.today().isoformat()

    S = []

    # ---- cover ----
    S.append(
        '<div class="cover">'
        '<div class="cover-title">MedLedger</div>'
        '<div class="cover-sub">A blockchain-based system for storing and sharing '
        'medical records safely</div>'
        '<div class="cover-line"></div>'
        '<div class="cover-desc">Hybrid Blockchain-Edge Electronic Health Record '
        'management with attribute-based cryptography</div>'
        f'<div class="cover-meta">Project Report &middot; {date}</div>'
        '</div><div class="pb"></div>')

    # ---- 1. overview ----
    S.append("<h2>1. Overview</h2>"
        "<p>MedLedger is a system that lets patients own and control their medical "
        "records. Every record is encrypted before it leaves the patient. The "
        "encrypted file is stored off the blockchain on IPFS, and only its address "
        "and access rules are written to a Hyperledger Fabric blockchain, so no "
        "sensitive data is ever put on-chain.</p>"
        "<p>A doctor, nurse, or lab can see a record only after the patient gives "
        "consent, and the patient can take that consent back at any time. Every "
        "request, grant, revoke, and read is saved on the blockchain as a "
        "permanent, tamper-proof entry, giving a complete and trustworthy audit "
        "trail. The design follows the research paper by Guo et al. (IEEE "
        "Transactions on Network and Service Management, 2023).</p>")

    # ---- 2. tech stack ----
    S.append("<h2>2. Technology stack</h2>"
        "<p>The project combines a modern web app, a Python cryptography engine, a "
        "real blockchain, and off-chain storage.</p>")
    S.append(_table(["Part", "Technology used"], [
        ["Frontend (web app)", "Next.js 15, React 19, TypeScript, Tailwind CSS"],
        ["Backend API", "Python, Flask, JWT login"],
        ["Record encryption", "Multi-Authority Attribute-Based Encryption (OpenABE)"],
        ["Anonymous authentication", "Attribute-Based Signature Aggregation (Hyperledger Ursa)"],
        ["Compute on encrypted data", "Paillier homomorphic encryption"],
        ["Group / care-team sharing", "BGW broadcast encryption"],
        ["Blockchain (ledger)", "Hyperledger Fabric, smart contract written in Go"],
        ["Off-chain file storage", "IPFS (kubo)"],
        ["Performance testing", "Custom benchmarks + Hyperledger Caliper"],
        ["Cryptographic curves", "BLS12-381 and BN254"],
    ]))

    # ---- 3. architecture ----
    S.append("<h2>3. System architecture</h2>"
        "<p>The system has two clear parts that talk to each other over a REST "
        "API.</p>"
        "<p><b>Frontend (ehr-frontend).</b> A web app that shows the patient, "
        "doctor, and admin dashboards. It only displays information and calls the "
        "API &mdash; it holds no keys and does no cryptography itself.</p>"
        "<p><b>Backend (ehr-system).</b> The engine that does all the real work: "
        "encryption, signatures, homomorphic operations, IPFS storage, and the "
        "blockchain. It exposes everything through a single API file "
        "(<code>ehr/web/api.py</code>).</p>"
        "<p>The rule that keeps data safe is simple: the encrypted record goes to "
        "IPFS, and only its address (a content hash called a CID) plus the access "
        "log go on the blockchain. The actual medical data is never on-chain.</p>")

    # ---- 4. file structure ---- (own page so the tree never splits)
    S.append('<div class="pb"></div><h2>4. File structure</h2><pre>'
        "EHR/\n"
        "|- docs/                      documentation\n"
        "|- start-dev.sh               starts the whole app with one command\n"
        "|- ehr-system/                BACKEND (Python)\n"
        "|   |- ehr/absa/              attribute-based signatures (Ursa)\n"
        "|   |- ehr/abe/               attribute-based encryption (OpenABE)\n"
        "|   |- ehr/paillier/          homomorphic encryption\n"
        "|   |- ehr/broadcast/         BGW broadcast encryption\n"
        "|   |- ehr/storage/           IPFS storage + one-time links\n"
        "|   |- ehr/fabric/            blockchain ledger + Fabric driver\n"
        "|   |- ehr/app/               orchestration + command-line workflow\n"
        "|   |- ehr/web/api.py         REST API the frontend talks to\n"
        "|   |- chaincode/ehr/ehr.go   Fabric smart contract\n"
        "|   |- benchmarks/            performance tests + report generators\n"
        "|   |- caliper/               load-test harness\n"
        "|   |- scripts/               setup scripts (Fabric, Ursa, OpenABE)\n"
        "|   +- results/               benchmark results + charts\n"
        "+- ehr-frontend/              FRONTEND (Next.js)\n"
        "    +- src/                   dashboards, components, API client\n"
        "</pre>")

    # ---- 5. workflow ----
    S.append("<h2>5. Workflow</h2>"
        "<p>The picture below shows how one record moves from the patient to the "
        "doctor and back. Each step is either an encryption action or a blockchain "
        "transaction.</p>"
        + _img("flowchart", 11))

    # ---- 6. how it works ----
    S.append("<h2>6. How the cryptography works</h2>"
        "<h3>6.1 Encryption by rule (attribute-based encryption)</h3>"
        "<p>A record is locked with a rule such as &ldquo;(Doctor or Nurse) and "
        "Floor in 2-5&rdquo;. Only a person whose attributes match the rule can "
        "unlock it. The patient does not need to know exactly who will read it "
        "&mdash; they encrypt to a role, not to a name. The attribute keys are "
        "given out by several independent authorities, so there is no single "
        "master key that could be stolen.</p>"
        "<h3>6.2 Anonymous authentication (attribute-based signatures)</h3>"
        "<p>Before asking for a record, a requester proves they hold enough of the "
        "required attributes (for example 2 out of 3) without revealing which ones "
        "or who they are. Many small signatures are combined into one short "
        "signature that can be checked quickly.</p>"
        "<h3>6.3 Consent-based access control</h3>"
        "<p>Encryption answers &ldquo;can you unlock it?&rdquo; Consent answers "
        "&ldquo;did the owner allow you?&rdquo; Even a doctor with matching "
        "attributes is refused until the patient grants consent for that exact "
        "record, and the patient can revoke it whenever they want. No attribute, "
        "rule, or administrator can override the patient's decision.</p>"
        "<h3>6.4 Computing on encrypted data (Paillier)</h3>"
        "<p>Paillier encryption allows adding numbers while they stay encrypted. "
        "This lets an insurer check that a claimed value matches a recorded value "
        "without ever seeing the patient's actual data.</p>"
        "<h3>6.5 Group sharing (BGW broadcast encryption)</h3>"
        "<p>To share a record with a fixed care-team, broadcast encryption locks it "
        "once to a chosen set of people. The extra data added to the ciphertext "
        "stays the same small size no matter how many people are in the group, and "
        "one member can be removed without re-encrypting for everyone else.</p>")

    # ---- 7. installation (Tier B) ----
    S.append("<h2>7. Installation &mdash; real production stack</h2>"
        "<p>These steps set up the exact production components: Hyperledger Fabric, "
        "real IPFS, Hyperledger Ursa, and OpenABE. Python 3.11+ and Node 18+ must "
        "already be installed, and the backend Python packages installed with "
        "<code>pip install -e .</code> inside <code>ehr-system</code>.</p>"
        "<h3>Step 1 &mdash; Real IPFS (kubo)</h3>"
        "<pre>ipfs init\nipfs daemon            # runs the IPFS node on port 5001</pre>"
        "<h3>Step 2 &mdash; Hyperledger Fabric ledger (needs Docker)</h3>"
        "<pre>sudo setfacl -m u:$USER:rw /var/run/docker.sock\n"
        "cd ~/EHR/ehr-system\n"
        "bash scripts/finish_fabric.sh   # pulls the Fabric images, creates the\n"
        "                                # channel, and deploys the ehr smart contract</pre>"
        "<h3>Step 3 &mdash; Exact crypto stack (Ursa + OpenABE)</h3>"
        "<pre>bash scripts/setup_ursa.sh      # builds the Ursa signature shim (needs Rust)\n"
        "bash scripts/setup_openabe.sh   # builds OpenABE (patched for modern gcc)</pre>"
        "<h3>Step 4 &mdash; Run the whole app on the real stack</h3>"
        "<pre>cd ~/EHR\n"
        "bash start-dev.sh --full        # API on port 8000, web app on port 3000,\n"
        "                                # using Fabric + Ursa + OpenABE + IPFS</pre>"
        "<p>Then open <b>http://localhost:3000</b>. Each write takes about 2-4 "
        "seconds because it performs real encryption and real blockchain ordering.</p>")

    # ---- 8. performance ----
    S.append('<div class="pb"></div><h2>8. Performance results (measured)</h2>')
    env = e2e.get("environment", {})
    if env:
        S.append("<p class='read'>Measured on the real stack: "
                 + "; ".join(f"{k} = {v}" for k, v in env.items()) + ".</p>")

    lat = e2e.get("latency", [])
    if lat:
        S.append("<h3>8.1 End-to-end operation latency (ms)</h3>"
                 "<p>Time from asking for an operation to it being fully finished "
                 "and committed to the blockchain.</p>")
        S.append(_table(["Operation", "Mean", "Median", "p95", "Min", "Max"],
                 [[r["op"], r["mean"], r["median"], r["p95"], r["min"], r["max"]] for r in lat]))
        S.append(_img("e2e_latency", 11))
        S.append(_read("Writes (upload, request, grant) take a few seconds because "
                 "each one is real encryption plus blockchain ordering; reading a "
                 "record back is only a few milliseconds."))

    tput = e2e.get("throughput", [])
    if tput:
        S.append("<h3>8.2 Throughput</h3>")
        S.append(_table(["Workload", "Operations / second"],
                 [[r["workload"], r["ops_per_s"]] for r in tput]))

    bc = e2e.get("blockchain", [])
    if bc:
        S.append("<h3>8.3 Blockchain (Hyperledger Fabric)</h3>")
        S.append(_table(["Metric", "Value"], [[r["metric"], r["value"]] for r in bc]))

    h, rows = _csv("maabe_vs_attrs")
    if rows:
        S.append("<h3>8.4 Record encryption vs number of attributes (ms)</h3>")
        S.append(_table(["#attributes", "KeyGen", "Encrypt", "Decrypt"], rows))
        S.append(_img("maabe_vs_attrs", 10))
        S.append(_read("Decryption grows with the number of attributes in the rule; "
                 "key generation and encryption grow much more slowly."))

    h, rows = _csv("absa_verify_vs_count")
    if rows:
        S.append("<h3>8.5 Signature verification vs number of signatures (ms)</h3>")
        S.append(_table(["#signatures", "Verify"], rows))
        S.append(_img("absa_verify_vs_count", 10))
        S.append(_read("Verification time stays about the same no matter how many "
                 "signatures are combined &mdash; this constant cost is the key "
                 "efficiency property."))

    h, rows = _csv("paillier_keygen")
    if rows:
        S.append("<h3>8.6 Paillier key generation vs key size (ms)</h3>")
        S.append(_table(["Key bits", "KeyGen"], rows))
        S.append(_img("paillier_keygen", 10))
        S.append(_read("Key generation grows quickly as the key gets larger."))

    h, rows = _csv("paillier_ops")
    if rows:
        S.append("<h3>8.7 Paillier operations on encrypted data (ms)</h3>")
        S.append(_table(["Input size", "Add", "Scalar-mul", "Decrypt"], rows))
        S.append(_img("paillier_ops", 10))
        S.append(_read("Adding and multiplying on encrypted numbers is almost "
                 "instant, whatever the size of the input."))

    h, rows = _csv("bgw_vs_recipients")
    if rows:
        S.append("<h3>8.8 Broadcast encryption vs number of recipients</h3>")
        S.append(_table(["#recipients", "Encrypt (ms)", "Decrypt (ms)", "Header (bytes)"], rows))
        S.append(_img("bgw_time_vs_recipients", 10))
        S.append(_img("bgw_header_size", 10))
        S.append(_read("The extra header stays constant at 384 bytes for any group "
                 "size, and encrypt/decrypt time stays flat &mdash; this is why "
                 "broadcast encryption is efficient for care-team sharing."))

    # ---- 9. summary ----
    S.append("<h2>9. Summary</h2>"
        "<p>MedLedger delivers a working, end-to-end EHR system that keeps records "
        "encrypted, stores them off-chain, records only pointers and access "
        "decisions on a real blockchain, and puts the patient in full control "
        "through consent. The measurements confirm the expected behaviour: reads "
        "are fast, writes carry the real cost of encryption and blockchain "
        "ordering, signature verification is constant, and broadcast encryption "
        "keeps a constant-size header for any group.</p>")

    css = """
    @page { size: A4; margin: 1.6cm; @frame footer { -pdf-frame-content: footer;
            bottom: 0.8cm; height: 0.8cm; } }
    body { font-family: Helvetica, Arial, sans-serif; font-size: 9.5pt; color: #1a1a1a; line-height: 1.4; }
    .pb { page-break-before: always; }
    .cover { margin-top: 6cm; text-align: center; }
    .cover-title { font-size: 42pt; font-weight: bold; color: #0b8f66; }
    .cover-sub { font-size: 14pt; color: #333; margin-top: 8pt; }
    .cover-line { border-top: 1.5pt solid #0b8f66; width: 60%; margin: 14pt auto; }
    .cover-desc { font-size: 10.5pt; color: #555; }
    .cover-meta { font-size: 10pt; color: #888; margin-top: 22pt; }
    h2 { font-size: 13pt; color: #0b8f66; border-bottom: 0.75pt solid #0b8f66;
         padding-bottom: 2pt; margin: 13pt 0 5pt 0; }
    h3 { font-size: 10.5pt; color: #222; margin: 9pt 0 3pt 0; }
    p, li { font-size: 9.5pt; margin: 4pt 0; }
    .read { color: #555; font-size: 9pt; font-style: italic; margin: 3pt 0 6pt 0; }
    .fig { text-align: center; margin: 4pt 0; }
    table { width: 100%; border-collapse: collapse; margin: 4pt 0; }
    th, td { border: 0.5pt solid #bbb; padding: 3pt 5pt; font-size: 8.5pt; text-align: left; }
    th { background: #eef7f2; }
    pre { background: #f5f5f5; border: 0.5pt solid #ddd; padding: 5pt; font-size: 8pt;
          font-family: Courier, monospace; line-height: 1.3; }
    code { font-family: Courier, monospace; font-size: 8.5pt; }
    img { max-width: 12cm; }
    """
    footer = '<div id="footer" style="text-align:center;color:#aaa;font-size:7.5pt;">MedLedger — Project Report</div>'
    return f'<html><head><style>{css}</style></head><body>{footer}{"".join(S)}</body></html>'


def main():
    with OUT.open("wb") as f:
        pisa.CreatePDF(build(), dest=f)
    print(f"[✓] wrote {OUT}")


if __name__ == "__main__":
    main()
