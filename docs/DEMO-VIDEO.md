# Demo Video Guide — Silent Split‑Screen Walkthrough

A no‑voiceover recording that visibly proves the system works **and** that data
is encrypted, where it is stored, and how access is controlled. The trick is a
**split screen**: the EHR web app on the left, a **live evidence terminal** on
the right that updates as you act — so the proof is on camera without narration.

---

## 0. Screen layout

```
┌───────────────────────────────┬──────────────────────────────┐
│  BROWSER                       │  TERMINAL                    │
│  http://localhost:3000         │  bash scripts/demo-evidence.sh│
│  (the EHR web app)             │  (live encryption / IPFS /   │
│                                │   Fabric evidence board)     │
└───────────────────────────────┴──────────────────────────────┘
```

Recording on **Ubuntu GNOME (Wayland)** — no install needed:
- **Start/stop recording:** `Ctrl` + `Alt` + `Shift` + `R` (red dot = recording).
- Saves to `~/Videos/` as a `.webm`. (Optional: convert to mp4 later with any tool.)
- To record a chosen area, open the screenshot UI with `PrtSc`, pick the camera
  icon and the area/screen, then record.

---

## 1. Bring up the full stack (before recording)

Three terminals:

```bash
# T1 — IPFS
ipfs daemon

# T2 — Fabric (only if containers aren't up) then the app on the exact paper stack
cd ~/EHR/ehr-system && bash scripts/finish_fabric.sh    # if `docker ps` shows no ehr containers
cd ~/EHR && bash start-dev.sh --full

# T3 — the live evidence board (this goes ON SCREEN, right half)
cd ~/EHR/ehr-system && bash scripts/demo-evidence.sh
```

Wait until the app answers on http://localhost:3000 and the evidence board shows
`Ledger: Hyperledger Fabric` · `MA-ABE: OpenABE_CPABE` · `IPFS: online (kubo)`.

> Each write takes ~2–4 s on the full stack — that's real OpenABE + real Fabric
> endorsement. Pause on those beats; they show the system genuinely working.

---

## 2. Shot list (what to click, what the camera proves)

Demo logins: `patient@ehr.io / patient` · `doctor@ehr.io / doctor` · `admin@ehr.io / admin`
(or register a fresh patient + doctor live for authenticity).

| # | On screen (left / browser) | What the RIGHT panel proves |
|---|---|---|
| 1 | **Landing → Register** a new patient (Role → Personal → Professional → Review → Enroll). | A blockchain identity is created. |
| 2 | Patient dashboard → **Upload record**. Type a diagnosis / attach a file. Show the *encryption status → IPFS → blockchain confirmation* progress. | New "MOST RECENT RECORD" appears: **policy**, **plaintext N B**, **ENCRYPTED blob on IPFS with hex bytes**, **IPFS CID**, **on‑chain tx + block #**. This is the money shot — plaintext in, ciphertext stored. |
| 3 | *(optional close‑up)* In T‑extra run `ipfs cat <CID> \| xxd \| head` and `ipfs block stat <CID>`. | The bytes on IPFS are unreadable random data at that exact CID — real off‑chain encrypted storage. |
| 4 | Sign out → sign in as the **doctor**. Search the patient → open the record → **Request access**. | Access log gains `[DENY] … no patient consent` — request logged on‑chain, but blocked. |
| 5 | Try to view the record as the doctor **before consent**. | Content is blocked (403); ciphertext only. |
| 6 | Sign in as **patient** → **Access Requests** → **Grant**. | Access log flips to `[ALLOW] … allowed by Rule`, new Fabric block; height increments. |
| 7 | Back as **doctor** → open the record — now it **decrypts and displays**. Add a diagnosis → **Run AI analysis** → **Encrypt & publish** report. | MA‑ABE decrypt succeeded only after consent; a new encrypted diagnosis record appears on the board. |
| 8 | As **patient** → open **Diagnosis reports** → read the doctor's report. | Full round‑trip: patient owns and reads the result. |
| 9 | As **patient** → **Revoke** the doctor's consent. Then as doctor, try again → blocked. | Access log shows `[DENY] … consent revoked`; consent is the mandatory gate. |
| 10 | Sign in as **admin** → **Blockchain** page (real block numbers + hashes) and **Audit Logs** (immutable, role‑scoped). | The whole trail is on the real Fabric ledger; hashes chain block‑to‑block. |

End the recording after the admin blockchain view (strongest closing shot).

---

## 3. Talking points as on‑screen captions (optional)

If you add text overlays in an editor, these are the lines that land:
- "Record encrypted with Multi‑Authority ABE (OpenABE) before it ever leaves the browser session."
- "Only the encrypted blob goes to IPFS — here's its CID and its random bytes."
- "Only the IPFS CID + access policy are written to Hyperledger Fabric — never the data."
- "Access requires the patient's on‑chain consent — no attribute or admin can override it."
- "Every request, grant, revoke, and read is an immutable ledger transaction."

---

## 4. If something glitches while recording

- Evidence board says *API not reachable* → the app isn't up; check T2 (`start-dev.sh --full`).
- A write spins >10 s or errors → the Fabric chaincode may have dropped (clock/idle).
  Rebuild: `cd ~/EHR/ehr-system && bash scripts/finish_fabric.sh`, then relaunch.
- Need a guaranteed‑smooth take → record on `bash start-dev.sh --fabric` (real
  blockchain + real ABSA, Python MA‑ABE, faster) — the UI and evidence board look
  identical; only the ABE label changes.
- **Keep the clock steady:** this machine's NTP is off. If Fabric misbehaves after
  the machine sleeps, it's a clock jump — resync time and rebuild before recording.

---

See also **DEMO-RUNBOOK.md** (launch tiers + teardown) and **ENCRYPTION.md**
(the schemes the captions refer to).
