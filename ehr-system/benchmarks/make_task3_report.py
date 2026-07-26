"""Generate the Task-3 comparison report (Word .docx):
Broadcast (BGW) vs Ring-LWE (post-quantum) encryption."""
import csv
import datetime as dt
from pathlib import Path

from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

RESULTS = Path(__file__).resolve().parent.parent / "results"
OUT = Path("/home/aryan/EHR/docs/reports/TASK3-BROADCAST-VS-RINGLWE-REPORT.docx")


def add_table(doc, headers, rows):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Light Grid Accent 1"
    for j, h in enumerate(headers):
        c = t.rows[0].cells[j]
        c.text = ""
        run = c.paragraphs[0].add_run(h)
        run.bold = True
    for row in rows:
        cells = t.add_row().cells
        for j, val in enumerate(row):
            cells[j].text = str(val)
    doc.add_paragraph()
    return t


def h(doc, text, level):
    p = doc.add_heading(text, level=level)
    for r in p.runs:
        r.font.color.rgb = RGBColor(0x0B, 0x6E, 0x4F)
    return p


doc = Document()
doc.styles["Normal"].font.name = "Calibri"
doc.styles["Normal"].font.size = Pt(11)

# --- title ---
t = doc.add_paragraph()
t.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = t.add_run("BROADCAST vs RING-LWE ENCRYPTION")
r.bold = True; r.font.size = Pt(20); r.font.color.rgb = RGBColor(0x0B, 0x6E, 0x4F)
s = doc.add_paragraph(); s.alignment = WD_ALIGN_PARAGRAPH.CENTER
rs = s.add_run("Task 3 — Comparison Report"); rs.italic = True; rs.font.size = Pt(12)

for k, v in [
    ("Project:", "Hybrid Blockchain-Edge EHR Prototype"),
    ("Objective:", "Understand broadcast encryption and ring-based (Ring-LWE) "
        "encryption, run both, and compare which is best for sharing a record "
        "key with a care-team."),
    ("Prepared By:", "Blockchain / Cryptography Engineer"),
    ("Date:", dt.date.today().isoformat()),
]:
    p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(1)
    rk = p.add_run(k + " "); rk.bold = True; p.add_run(v)

# --- 1. Objective ---
h(doc, "1. Objective", 1)
doc.add_paragraph(
    "Compare two ways of encrypting a health record's key so that a group of "
    "clinicians (a care-team) can open it: BGW broadcast encryption, which the "
    "prototype already uses, and Ring-LWE, a post-quantum (quantum-safe) "
    "encryption scheme. The goal is to measure both and decide which is best.")

# --- 2. The two schemes ---
h(doc, "2. The two schemes", 1)
doc.add_paragraph(
    "Broadcast encryption (BGW): the record key is encrypted ONCE to a chosen "
    "group of people. Only members of the group can open it, and the encrypted "
    "output stays the same small size no matter how many people are in the "
    "group. Removing a member is cheap (re-broadcast to the smaller group).")
doc.add_paragraph(
    "Ring-LWE encryption: a public-key scheme built on hard lattice problems. It "
    "is post-quantum, meaning it stays secure even against a future quantum "
    "computer. It encrypts to one person at a time, so sharing with a group "
    "means one encrypted copy per member.")

# --- 3. Test setup ---
h(doc, "3. Test setup", 1)
add_table(doc, ["Item", "Setting"], [
    ["Message", "One 256-bit record key"],
    ["Group sizes tested", "1, 2, 4, 8, 16, 32, 64 members"],
    ["Broadcast (BGW)", "Universe of 64 users; encrypt once to the group"],
    ["Ring-LWE", "n = 256, q = 12289; encrypt the key to each member"],
    ["Measurement", "Average of repeated runs on the same machine"],
])

# --- 4. Results ---
h(doc, "4. Results", 1)
h(doc, "4.1 Core properties (measured)", 2)
add_table(doc, ["Property", "BGW Broadcast", "Ring-LWE (post-quantum)"], [
    ["Security", "Classical pairings (broken by quantum)", "Lattice (post-quantum)"],
    ["Recipients per ciphertext", "The whole group", "One (per member)"],
    ["Ciphertext size vs group size", "Constant", "Linear (grows with group)"],
    ["Public / secret key size", "~96 B secret key", "1024 B public / 64 B secret"],
    ["Key generation", "One-time system setup", "4.2 ms"],
    ["Encrypt (one operation)", "127.0 ms", "11.8 ms"],
    ["Decrypt (one operation)", "831.8 ms", "4.5 ms"],
    ["Removing a member (revocation)", "O(1) re-broadcast", "Re-encrypt to new group"],
])

h(doc, "4.2 Total ciphertext size vs group size (measured)", 2)
rows = []
p = RESULTS / "broadcast_vs_ringlwe.csv"
if p.exists():
    with p.open() as f:
        for row in list(csv.reader(f))[1:]:
            rows.append([row[0], f"{int(row[1]):,}", f"{int(row[2]):,}"])
add_table(doc, ["Care-team size", "BGW total (bytes)", "Ring-LWE total (bytes)"], rows)

# chart
img = RESULTS / "broadcast_vs_ringlwe.png"
if img.exists():
    doc.add_picture(str(img), width=Inches(5.5))
    cap = doc.paragraphs[-1]; cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c = doc.add_paragraph(); c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rc = c.add_run("Figure 1. Total ciphertext size vs group size."); rc.italic = True
    rc.font.size = Pt(9)

# --- 5. Analysis ---
h(doc, "5. Analysis — which wins on each point", 1)
for txt in [
    "Size for large groups: BGW wins clearly. It stays 432 bytes for 1 or 64 "
    "members, while Ring-LWE grows to 65,536 bytes (about 150 times larger) for "
    "64 members.",
    "Speed per operation: Ring-LWE wins. Its encrypt (11.8 ms) and decrypt "
    "(4.5 ms) are much faster than BGW (127 ms and 832 ms). BGW decryption is "
    "the slowest single operation in the test.",
    "Future security: Ring-LWE wins, and this matters for health data. BGW's "
    "security is broken by a quantum computer, so an attacker could store the "
    "ciphertext today and decrypt it later. Ring-LWE resists this.",
    "Removing a member: BGW wins. It removes a member with one small "
    "re-broadcast; Ring-LWE re-encrypts for the remaining members.",
]:
    b = doc.add_paragraph(txt, style="List Bullet")

# --- 6. Conclusion ---
h(doc, "6. Conclusion — which is best?", 1)
doc.add_paragraph(
    "There is no single winner; the best choice depends on what you optimise "
    "for. For efficient sharing with large care-teams today, BGW broadcast is "
    "best because of its constant size and cheap member removal — this is why "
    "the prototype uses it. For long-term protection against future quantum "
    "attackers, Ring-LWE is best, and per operation it is actually faster; its "
    "weakness is that the size grows with the group.")
doc.add_paragraph(
    "Recommendation: keep BGW broadcast for everyday group sharing, but treat "
    "its lack of quantum safety as a real long-term risk. The ideal solution is "
    "a post-quantum broadcast scheme that combines BGW's constant size with "
    "Ring-LWE's quantum resistance. This does not exist in the prototype today "
    "and is proposed as the next innovation step.")

add_table(doc, ["If your priority is...", "Choose"], [
    ["Smallest size for big groups", "BGW broadcast"],
    ["Cheap member removal", "BGW broadcast"],
    ["Fastest encrypt / decrypt", "Ring-LWE"],
    ["Protection against future quantum attacks", "Ring-LWE"],
    ["Both small size and quantum-safe", "Post-quantum broadcast (future work)"],
])

doc.save(str(OUT))
print("wrote", OUT)
