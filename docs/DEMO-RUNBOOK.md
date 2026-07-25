# Demo Runbook — Presentation Day

A one-page checklist to bring up MedLedger on the **exact paper stack**
(Hyperledger Fabric + Ursa ABSA + OpenABE MA-ABE + kubo IPFS) and drive the
live demo. Three launch tiers are given; start with **Full**, fall back if needed.

---

## 0. Pre-flight (do this ~15 min before)

```bash
# Docker socket access (resets when the Docker daemon restarts)
sudo setfacl -m u:$USER:rw /var/run/docker.sock

# Is the Fabric network already up? (want 5 containers)
docker ps --format '{{.Names}}' | grep -E 'orderer|peer0|ccaas'
#   orderer.example.com / peer0.org1 / peer0.org2 / peer0org1_ehr_ccaas / peer0org2_ehr_ccaas

# If NOT up, bring it up (~2-4 min):
cd ~/EHR/ehr-system && bash scripts/finish_fabric.sh
```

Component status check (all four should be ready):
```bash
cd ~/EHR/ehr-system
ls .tools/ursa-absa/target/release/ursa_absa   # Ursa ABSA  -> present
ls .tools/openabe/cli/oabe_enc                  # OpenABE    -> present
docker ps | grep -c ehr_ccaas                   # Fabric     -> 2
curl -s -X POST http://127.0.0.1:5001/api/v0/version  # IPFS -> {"Version":...} (start `ipfs daemon` if not)
```

---

## 1. Launch — pick a tier

| Tier | Command | Stack | Speed |
|---|---|---|---|
| **Full** (paper-exact) | `cd ~/EHR && bash start-dev.sh --full` | Fabric + Ursa + **OpenABE** + IPFS | ~2–4 s / write |
| **Fabric** (safe) | `cd ~/EHR && bash start-dev.sh --fabric` | Fabric + Ursa + Python-ABE | ~2–3 s / write |
| **Local** (fallback) | `cd ~/EHR && bash start-dev.sh` | all in-process | instant |

**Full** needs `ipfs daemon` running in its own terminal first. On launch you should see:
```
[*] Sourcing Fabric peer env (org1) + selecting the real Fabric backend
[*] Full mode: MA-ABE = real OpenABE
[*] Full mode: IPFS = live kubo node on :5001
```
> First launch reseeds ACL rules on-chain (~15–20 s) before the API answers — normal.

Open **http://localhost:3000**.

---

## 2. Demo script (the paper's Fig-6 / Illustrative-Example flow)

Logins: `patient@ehr.io / patient` · `doctor@ehr.io / doctor` · `admin@ehr.io / admin`

1. **Patient** signs in → **Upload record** (encrypt → IPFS → on-chain). Point out the
   *encryption status → IPFS CID → blockchain confirmation* chain.
2. **Doctor** signs in → search the patient → **Request access**.
3. **Patient** → **Access Requests** → **Grant** (consent + on-chain tx).
4. **Doctor** → open the record (now decrypts) → **Add diagnosis** → **Run AI analysis**
   → **Encrypt & publish** the diagnosis report.
5. **Patient** → reads the diagnosis under **Diagnosis reports**.
6. **Patient** → **Revoke** consent → Doctor can no longer open it (denied).
7. **Admin** signs in → **Audit Logs** (immutable, role-scoped) + **Blockchain** explorer.

---

## 3. Live "it's really real" proof points

- **Real Fabric blocks:** Admin → **Blockchain** page shows genuine Fabric block
  numbers + hashes (each block's `previousHash` = the prior block's hash).
- **Real chaincode, queried directly** (in a Fabric terminal):
  ```bash
  cd ~/EHR/ehr-system && source scripts/fabric_env.sh org1
  peer chaincode query -C mychannel -n ehr -c '{"function":"GetAccessLog","Args":["*"]}'
  ```
- **Real IPFS:** grab a record's CID (record details / upload response `ipfsCid`), then
  in the kubo terminal:
  ```bash
  ipfs block stat <CID>     # Size: N  -> the encrypted blob is really on IPFS
  ```
- **Consent gate:** doctor read returns **403 before** the grant, **200 after** — the
  patient's consent is the mandatory gate, enforced on-chain.

---

## 4. Talking points (why each piece is there)

- **MA-ABE / CP-ABE (OpenABE)** — records encrypted to a *policy*, not named people
  (`(Doctor or Nurse) and Floor in 2-5`); KEM/DEM hybrid for arbitrary file sizes.
- **ABSA (Ursa)** — anonymous `(t,n)` attribute authentication; per-attribute BLS
  signatures aggregate into one, verified with a single pairing (near-constant).
- **Consent** — completely consent-based: no attribute or ACL rule overrides the
  patient's decision; grant/revoke are on-chain.
- **Paillier HE** — insurer settles a claim over *encrypted* values without decrypting.
- **BGW broadcast encryption** (extension) — constant-size (384 B) revocable
  care-team sharing; `python -m ehr.app.workflow broadcast`.
- **Fabric + IPFS** — sensitive bytes never on-chain; only the CID + access log are.

See `ENCRYPTION.md` (techniques + rationale) and `PERFORMANCE.md` (measured numbers).

---

## 5. If something breaks mid-demo

| Symptom | Fix |
|---|---|
| API won't start / port busy | `fuser -k 8000/tcp 3000/tcp` then relaunch |
| Fabric write errors / "broken pipe" | re-run `sudo setfacl -m u:$USER:rw /var/run/docker.sock`; check `docker ps` |
| Fabric containers gone | `cd ~/EHR/ehr-system && bash scripts/finish_fabric.sh` |
| Everything flaky | drop to `bash start-dev.sh --fabric`, or plain `bash start-dev.sh` (identical UI) |
| Frontend unstyled / ChunkLoadError | `cd ~/EHR/ehr-frontend && rm -rf .next && npm run dev`, hard-refresh |
| IPFS version warning on `ipfs daemon` | cosmetic — ignore; `:5001` still serves fine |

---

## 6. Teardown (after the demo)

```bash
fuser -k 3000/tcp 8000/tcp 2>/dev/null          # stop app
# (Ctrl+C the ipfs daemon terminal)
cd ~/EHR/ehr-system/.tools/fabric-samples/test-network && ./network.sh down   # stop Fabric
```
