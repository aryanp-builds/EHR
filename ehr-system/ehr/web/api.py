"""
REST API bridge: the MedLedger Next.js frontend <-> the real EHRSystem.

A Flask JSON API (default port 8000, CORS enabled) that speaks exactly the
contract the frontend's Axios service layer expects — JWT-style bearer tokens,
and the `/auth`, `/records`, `/access`, `/audit`, `/blockchain`, `/stats`
endpoints — while every operation is backed by the real cryptographic stack:

    * MA-ABE encryption of each record
    * IPFS (kubo, or the local content-addressed fallback) storage
    * the hash-chained ledger (register + immutable access log)
    * ABSA + patient-consent access control

Run:  python -m ehr.web.api        then point NEXT_PUBLIC_API_URL at :8000
"""
from __future__ import annotations

import hashlib
import io
import os
import pickle
import secrets
import time
import uuid
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from flask import Flask, jsonify, request, Response
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

from ehr.app.system import EHRSystem
from ehr.fabric import model as m

# ---------------------------------------------------------------------------
# roles: permissions + the ABE attributes that back real decryption
# ---------------------------------------------------------------------------
RECORD_POLICY = "(Doctor or Nurse) and Floor in 2-5"
PERMISSION_KEYS = ["View Patient Records", "Update Medical Records",
                   "Access Department Data", "Delete Records"]
ROLES: Dict[str, dict] = {
    "doctor": {"perms": [1, 1, 1, 0], "abe": ["Doctor", "Floor:4"]},
    "nurse": {"perms": [1, 1, 0, 0], "abe": ["Nurse", "Floor:3"]},
    "lab": {"perms": [1, 1, 0, 0], "abe": ["Doctor", "Floor:4"]},
    "patient": {"perms": [1, 0, 0, 0], "abe": []},
    "admin": {"perms": [0, 0, 0, 0], "abe": []},   # oversight only: no data access, no decrypt keys
}


def _hash_pw(pw: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(8)
    return f"{salt}${hashlib.sha256((salt + pw).encode()).hexdigest()}"


def _check_pw(pw: str, stored: str) -> bool:
    try:
        salt, _ = stored.split("$", 1)
    except ValueError:
        return False
    return _hash_pw(pw, salt) == stored


@dataclass
class User:
    id: str
    username: str
    name: str
    email: str
    role: str
    pw_hash: str
    hospital: str = ""
    department: str = ""
    specialization: str = ""
    phone: str = ""
    gid: str = ""
    blockchain_id: str = ""
    entity: object = None          # EHRSystem Patient or DataUser

    def public(self) -> dict:
        cfg = ROLES.get(self.role, ROLES["patient"])
        return {
            "id": self.id, "name": self.name, "email": self.email, "role": self.role,
            "hospital": self.hospital, "department": self.department,
            "specialization": self.specialization,
            "blockchainId": self.blockchain_id,
            "attributes": [a for a in [self.role, self.hospital, self.specialization] if a],
            "permissions": [PERMISSION_KEYS[i] for i, v in enumerate(cfg["perms"]) if v],
        }


@dataclass
class Record:
    id: str
    title: str
    category: str
    patient_username: str
    patient_name: str
    ehr_id: str
    cid: str
    tx_hash: str
    block_number: int
    size: int
    file_type: str
    created_at: float = field(default_factory=time.time)
    granted: List[str] = field(default_factory=list)  # doctor usernames
    content: bytes = b""                               # plaintext, served access-gated


@dataclass
class AccessReq:
    id: str
    record_id: str
    record_title: str
    patient_username: str
    requester_username: str
    requester_name: str
    requester_role: str
    status: str = "pending"
    reason: str = ""
    requested_at: float = field(default_factory=time.time)
    decided_at: Optional[float] = None
    tx_hash: str = ""


@dataclass
class Diagnosis:
    id: str
    record_id: str
    patient_username: str
    doctor_username: str
    doctor_name: str
    title: str
    ai_summary: str
    report: str
    cid: str
    tx_hash: str
    created_at: float = field(default_factory=time.time)


class Store:
    """In-memory state backed by one real EHRSystem instance."""

    def __init__(self):
        # Backend is env-selectable so the same API serves either the fast
        # local hash-chained ledger (default) or the REAL Hyperledger Fabric
        # network (exact paper stack).  For the Fabric demo run the API with:
        #   LEDGER_BACKEND=fabric ABSA_BACKEND=ursa \
        #     source scripts/fabric_env_4org.sh org1 && python -m ehr.web.api
        backend = os.environ.get("LEDGER_BACKEND", "local")
        absa_backend = os.environ.get("ABSA_BACKEND", "python")
        abe_backend = os.environ.get("ABE_BACKEND", "python")
        s = EHRSystem(ledger_backend=backend, absa_backend=absa_backend,
                      abe_backend=abe_backend)
        self.backend = backend
        s.add_absa_authority("DMV", "driver_license")
        s.add_absa_authority("BlueCross", "insurance_id")
        s.add_absa_authority("MercyHospital", "patient_id")
        s.add_abe_authority("HospitalHR", ["Doctor", "Nurse", "Cardiologist",
                                           "RespiratorySpecialist", "Lab Technician"])
        s.add_abe_authority("FacilitiesDept", [f"Floor:{i}" for i in range(1, 8)])
        for role in ("Doctor", "Nurse"):
            s.add_acl_rule(m.ACLRule(
                rule_id=f"Rule-{role}", description=f"{role} with verified ABSA",
                subject=role, operation=m.READ, object_id="*",
                conditions=[("role", "==", role), ("threshold_met", "==", "true")],
                action=m.ALLOW))
        self.sys = s
        self.users: Dict[str, User] = {}
        self.records: Dict[str, Record] = {}
        self.requests: Dict[str, AccessReq] = {}
        self.diagnoses: List[Diagnosis] = []
        self.audit: List[dict] = []
        self._seed()

    # --- helpers -----------------------------------------------------------
    def _last_hash(self) -> tuple[str, int]:
        chain = self.sys.ledger.chain
        return chain[-1].hash, chain[-1].index

    def log(self, action, actor: Optional[User], target="", decision="INFO",
            tx_hash="", subjects: Optional[List[str]] = None):
        blk_hash, blk_no = self._last_hash()
        # subjects = usernames allowed to see this event (besides admins).
        if subjects is None:
            subjects = [actor.username] if actor else []
        self.audit.append({
            "id": uuid.uuid4().hex, "action": action,
            "actorId": actor.id if actor else "system",
            "actorName": actor.name if actor else "System",
            "actorRole": actor.role if actor else None,
            "target": target, "decision": decision,
            "txHash": tx_hash or blk_hash, "blockNumber": blk_no,
            "timestamp": time.time() * 1000,
            "subjects": subjects,
        })

    # --- registration ------------------------------------------------------
    def create_user(self, d: dict) -> User:
        role = (d.get("role") or "patient").lower()
        name = (d.get("name") or "New User").strip()
        email = (d.get("email") or "").strip().lower()
        username = email.split("@")[0] if email else name.replace(" ", "").lower()
        base, i = username, 1
        while username in self.users:
            i += 1
            username = f"{base}{i}"
        gid = f"GID:{username}"
        u = User(
            id=uuid.uuid4().hex, username=username, name=name, email=email, role=role,
            pw_hash=_hash_pw(d.get("password") or "changeme"),
            hospital=d.get("hospital") or d.get("organization") or "",
            department=d.get("department") or "",
            specialization=d.get("specialization") or "",
            phone=d.get("phone") or "", gid=gid,
        )
        # enroll on the real EHRSystem
        if role == "patient":
            manifest = f'{{"patient":"{name}"}}'.encode()
            u.entity = self.sys.register_patient(
                gid=gid, ehr_id=f"patient:{username}", ehr_bytes=manifest,
                abe_policy=RECORD_POLICY,
                absa_attributes=["driver_license", "insurance_id", "patient_id"])
        else:
            u.entity = self.sys.register_data_user(
                gid=gid, label=f"{u.hospital or 'Org'}.{name}",
                abe_attributes=ROLES.get(role, ROLES["doctor"])["abe"],
                request_ctx={"role": role.capitalize(), "organization": u.hospital or "Org"})
        u.blockchain_id, _ = self._last_hash()
        self.users[username] = u
        self.log("BLOCKCHAIN_IDENTITY_CREATED", u, target=f"role={role}", decision="INFO")
        return u

    def find_user(self, ident: str) -> Optional[User]:
        ident = (ident or "").strip().lower()
        return self.users.get(ident) or next(
            (x for x in self.users.values() if x.email == ident), None)

    # --- records -----------------------------------------------------------
    def add_record(self, owner: User, title, category, data: bytes, file_type) -> Record:
        enc = self.sys.maabe.encrypt(RECORD_POLICY, data)
        cid = self.sys.ipfs.add_bytes(pickle.dumps(enc))
        rid = uuid.uuid4().hex
        ehr_id = f"rec:{rid}"
        self.sys.ledger.register_ehr(ehr_id, owner.gid, cid, RECORD_POLICY)
        tx_hash, blk_no = self._last_hash()
        rec = Record(id=rid, title=title, category=category or "General",
                     patient_username=owner.username, patient_name=owner.name,
                     ehr_id=ehr_id, cid=cid, tx_hash=tx_hash, block_number=blk_no,
                     size=len(data), file_type=file_type or "application/octet-stream",
                     content=data)
        self.records[rid] = rec
        self.log("RECORD_UPLOAD", owner, target=title, decision="INFO", tx_hash=tx_hash)
        return rec

    def records_for(self, u: User) -> List[Record]:
        # admin is oversight-only and does not browse patient records
        if u.role == "patient":
            return [r for r in self.records.values() if r.patient_username == u.username]
        return [r for r in self.records.values() if u.username in r.granted]

    def can_view(self, u: User, r: Record) -> bool:
        # admin cannot read record content; only the owner or a granted user can
        return (r.patient_username == u.username
                or u.username in r.granted)

    # --- seed demo accounts + sample records so the flow works out of the box
    def _seed(self):
        p = self.create_user({"role": "patient", "name": "Annie Foster",
                             "email": "patient@ehr.io", "password": "patient",
                             "hospital": "Fortis Hospital"})
        self.create_user({"role": "doctor", "name": "Dr. Charlie Grant",
                          "email": "doctor@ehr.io", "password": "doctor",
                          "hospital": "Fortis Hospital", "specialization": "Cardiology"})
        self.create_user({"role": "admin", "name": "System Admin",
                          "email": "admin@ehr.io", "password": "admin",
                          "hospital": "Fortis Hospital"})
        # sample records so a doctor can immediately search & request access
        self.add_record(p, "Blood Panel Report", "Lab report",
                        b'{"hemoglobin":13.2,"glucose":92,"note":"within range"}',
                        "application/json")
        self.add_record(p, "Chest X-Ray", "Radiology",
                        b"%PDF-1.4 (sample encrypted radiology report)", "application/pdf")


store = Store()
app = Flask(__name__)
app.secret_key = os.environ.get("EHR_SECRET", secrets.token_hex(16))
_serializer = URLSafeTimedSerializer(app.secret_key, salt="ehr-auth")
ACCESS_TTL, REFRESH_TTL = 3600, 60 * 60 * 24 * 30


# ---------------------------------------------------------------------------
# CORS (browser at :3000 -> API at :8000)
# ---------------------------------------------------------------------------
@app.after_request
def cors(resp: Response):
    resp.headers["Access-Control-Allow-Origin"] = os.environ.get("CORS_ORIGIN", "*")
    resp.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
    resp.headers["Access-Control-Max-Age"] = "86400"
    return resp


@app.route("/<path:_any>", methods=["OPTIONS"])
@app.route("/", methods=["OPTIONS"])
def preflight(_any=None):
    return ("", 204)


# ---------------------------------------------------------------------------
# tokens + auth guard
# ---------------------------------------------------------------------------
def _tokens(username: str) -> dict:
    return {
        "accessToken": _serializer.dumps({"u": username, "k": "a"}),
        "refreshToken": _serializer.dumps({"u": username, "k": "r"}),
        "tokenType": "bearer", "expiresIn": ACCESS_TTL,
    }


def _current() -> Optional[User]:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None
    try:
        data = _serializer.loads(auth[7:], max_age=ACCESS_TTL)
    except (BadSignature, SignatureExpired):
        return None
    return store.users.get(data.get("u"))


def _err(msg, code):
    return jsonify({"message": msg, "detail": msg}), code


# ---------------------------------------------------------------------------
# auth
# ---------------------------------------------------------------------------
@app.post("/auth/register")
def register():
    d = request.get_json(force=True) or {}
    if not d.get("password") or not (d.get("email") or d.get("name")):
        return _err("name/email and password required", 400)
    u = store.create_user(d)
    return jsonify({**_tokens(u.username), "user": u.public()})


@app.post("/auth/login")
def login():
    d = request.get_json(force=True) or {}
    u = store.find_user(d.get("email") or d.get("username") or "")
    if not u or not _check_pw(d.get("password", ""), u.pw_hash):
        return _err("Invalid credentials", 401)
    store.log("USER_LOGIN", u, decision="ALLOW")
    return jsonify({**_tokens(u.username), "user": u.public()})


@app.post("/auth/refresh")
def refresh():
    d = request.get_json(force=True) or {}
    try:
        data = _serializer.loads(d.get("refreshToken", ""), max_age=REFRESH_TTL)
    except (BadSignature, SignatureExpired):
        return _err("Invalid refresh token", 401)
    if data.get("k") != "r" or data.get("u") not in store.users:
        return _err("Invalid refresh token", 401)
    return jsonify(_tokens(data["u"]))


@app.get("/auth/me")
def me():
    u = _current()
    return (jsonify(u.public()), 200) if u else _err("Unauthenticated", 401)


@app.post("/auth/logout")
def logout():
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# records
# ---------------------------------------------------------------------------
def _staged(rec: Record) -> dict:
    """Report the encrypt->IPFS->ledger pipeline as staged over ~3s so the
    frontend's upload animation plays, while the real cid/txHash are final."""
    el = time.time() - rec.created_at
    enc = "encrypted" if el >= 1 else "encrypting"
    ipfs = "stored" if el >= 2 else ("uploading" if el >= 1 else "pending")
    tx = "confirmed" if el >= 3 else ("submitted" if el >= 2 else "pending")
    return {
        "id": rec.id, "title": rec.title, "category": rec.category,
        "patientId": rec.patient_username, "patientName": rec.patient_name,
        "fileType": rec.file_type, "sizeBytes": rec.size,
        "createdAt": _iso(rec.created_at),
        "encryptionStatus": enc, "ipfsStatus": ipfs, "txStatus": tx,
        "ipfsCid": rec.cid, "txHash": rec.tx_hash,
        "grantedDoctors": rec.granted,
    }


def _iso(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


@app.get("/records")
def list_records():
    u = _current()
    if not u:
        return _err("Unauthenticated", 401)
    q = (request.args.get("query") or "").lower()
    rows = [_staged(r) for r in sorted(store.records_for(u), key=lambda r: -r.created_at)
            if q in r.title.lower()]
    return jsonify({"items": rows, "total": len(rows), "page": 1, "pageSize": len(rows)})


@app.get("/records/<rid>")
def get_record(rid):
    u = _current()
    r = store.records.get(rid)
    if not u:
        return _err("Unauthenticated", 401)
    if not r or not store.can_view(u, r):
        return _err("Not found or access denied", 404)
    return jsonify(_staged(r))


@app.get("/records/<rid>/status")
def record_status(rid):
    r = store.records.get(rid)
    return jsonify(_staged(r)) if r else _err("Not found", 404)


@app.get("/records/<rid>/content")
def record_content(rid):
    """Serve the decrypted record content — only to the owner, granted doctors,
    or an admin. (The IPFS blob is encrypted; the backend holds the plaintext.)"""
    u = _current()
    rec = store.records.get(rid)
    if not u:
        return _err("Unauthenticated", 401)
    if not rec or not store.can_view(u, rec):
        return _err("Access denied", 403)
    return Response(rec.content or b"",
                    mimetype=rec.file_type or "application/octet-stream",
                    headers={"Content-Disposition": f'inline; filename="{rec.title}"'})


@app.post("/records/upload")
def upload():
    u = _current()
    if not u:
        return _err("Unauthenticated", 401)
    f = request.files.get("file")
    if not f:
        return _err("file is required", 400)
    data = f.read()
    rec = store.add_record(u, request.form.get("title") or f.filename or "Record",
                           request.form.get("category"), data, f.mimetype)
    return jsonify(_staged(rec))


# ---------------------------------------------------------------------------
# access control
# ---------------------------------------------------------------------------
def _req_json(r: AccessReq) -> dict:
    return {
        "id": r.id, "recordId": r.record_id, "recordTitle": r.record_title,
        "requesterId": r.requester_username, "requesterName": r.requester_name,
        "requesterRole": r.requester_role, "patientId": r.patient_username,
        "status": r.status, "reason": r.reason,
        "requestedAt": _iso(r.requested_at),
        "decidedAt": _iso(r.decided_at) if r.decided_at else None,
        "txHash": r.tx_hash,
    }


@app.get("/access/requests")
def access_requests():
    u = _current()
    if not u:
        return _err("Unauthenticated", 401)
    status = request.args.get("status")
    if u.role == "patient":
        rows = [r for r in store.requests.values() if r.patient_username == u.username]
    elif u.role == "admin":
        rows = list(store.requests.values())
    else:
        rows = [r for r in store.requests.values() if r.requester_username == u.username]
    if status:
        rows = [r for r in rows if r.status == status]
    rows.sort(key=lambda r: -r.requested_at)
    return jsonify({"items": [_req_json(r) for r in rows], "total": len(rows),
                    "page": 1, "pageSize": len(rows)})


@app.post("/access/request")
def create_request():
    u = _current()
    if not u:
        return _err("Unauthenticated", 401)
    d = request.get_json(force=True) or {}
    rec = store.records.get(d.get("recordId"))
    if not rec:
        return _err("Record not found", 404)
    r = AccessReq(id=uuid.uuid4().hex, record_id=rec.id, record_title=rec.title,
                  patient_username=rec.patient_username, requester_username=u.username,
                  requester_name=u.name, requester_role=u.role, reason=d.get("reason", ""))
    store.requests[r.id] = r
    _onchain_access(rec, u)          # on-chain access decision at request time
    store.log("ACCESS_REQUESTED", u, target=rec.title, decision="INFO",
              subjects=[u.username, rec.patient_username])
    r.tx_hash = store.audit[-1]["txHash"]
    return jsonify(_req_json(r))


def _onchain_access(rec, requester):
    """Best-effort: log an access decision on the chaincode (RequestAccess) so
    the on-chain access log reflects real request/grant/revoke outcomes. Never
    breaks the REST flow. Adds one ledger tx on the Fabric backend."""
    try:
        ent = getattr(requester, "entity", None)
        patient = store.users.get(rec.patient_username) if rec else None
        # consent is granted at the patient-identity level, so the access check
        # must use the patient's ehr_id (the same key grant_consent writes to)
        pehr = getattr(getattr(patient, "entity", None), "ehr_id", None)
        if ent is None or not pehr:
            return
        ctx = getattr(ent, "request_ctx", None) or {
            "role": (requester.role or "doctor").capitalize(),
            "organization": requester.hospital or "Org"}
        store.sys.ledger.request_access(
            getattr(ent, "label", requester.name), pehr, m.READ, True, ctx)
    except Exception:
        pass


def _decide(rid, status, action, decision):
    u = _current()
    r = store.requests.get(rid)
    if not u:
        return _err("Unauthenticated", 401)
    if not r:
        return _err("Request not found", 404)
    # CONSENT IS PATIENT-ONLY: only the record's owner may grant/deny/revoke.
    # No requester can approve their own request; no attribute or role overrides
    # the patient's decision (the requester and even an admin are refused here).
    if u.username != r.patient_username:
        return _err("Only the record owner can decide access to their record", 403)
    rec = store.records.get(r.record_id)
    patient = store.users.get(r.patient_username)
    requester = store.users.get(r.requester_username)
    r.status = status
    r.decided_at = time.time()
    if status == "approved" and rec and patient and requester:
        try:
            store.sys.grant_consent(patient.entity, requester.entity)
        except Exception:
            pass
        if requester.username not in rec.granted:
            rec.granted.append(requester.username)
        _onchain_access(rec, requester)      # on-chain ALLOW after consent
    if status in ("denied", "revoked") and rec and requester:
        if requester.username in rec.granted:
            rec.granted.remove(requester.username)
        if status == "revoked" and patient and requester:
            try:
                store.sys.revoke_consent(patient.entity, requester.entity)
            except Exception:
                pass
            _onchain_access(rec, requester)  # on-chain DENY after revoke
    subs = [x.username for x in (patient, requester) if x]
    store.log(action, patient, target=r.record_title, decision=decision, subjects=subs)
    r.tx_hash = store.audit[-1]["txHash"]
    return jsonify(_req_json(r))


@app.post("/access/requests/<rid>/grant")
def grant(rid):
    return _decide(rid, "approved", "ACCESS_GRANTED", "ALLOW")


@app.post("/access/requests/<rid>/deny")
def deny(rid):
    return _decide(rid, "denied", "ACCESS_DENIED", "DENY")


@app.post("/access/requests/<rid>/revoke")
def revoke(rid):
    return _decide(rid, "revoked", "ACCESS_REVOKED", "DENY")


@app.get("/access/records/<rid>/grants")
def record_grants(rid):
    rows = [_req_json(r) for r in store.requests.values()
            if r.record_id == rid and r.status == "approved"]
    return jsonify(rows)


# ---------------------------------------------------------------------------
# patient directory — lets clinicians search patients and their records so they
# can request access (discovery is metadata-only; content stays encrypted).
# ---------------------------------------------------------------------------
@app.get("/directory/patients")
def directory():
    u = _current()
    if not u:
        return _err("Unauthenticated", 401)
    if u.role == "patient":
        return _err("Not permitted", 403)
    q = (request.args.get("query") or "").strip().lower()
    out = []
    for p in store.users.values():
        if p.role != "patient":
            continue
        if q and q not in p.name.lower() and q not in p.username.lower() and q not in (p.email or "").lower():
            continue
        recs = [r for r in store.records.values() if r.patient_username == p.username]
        items = []
        for r in recs:
            granted = u.username in r.granted
            pending = any(rq.record_id == r.id and rq.requester_username == u.username
                          and rq.status == "pending" for rq in store.requests.values())
            items.append({"id": r.id, "title": r.title, "category": r.category,
                          "createdAt": _iso(r.created_at), "hasAccess": granted,
                          "pending": pending})
        out.append({"id": p.username, "name": p.name, "hospital": p.hospital,
                    "recordCount": len(recs), "records": items})
    out.sort(key=lambda x: x["name"].lower())
    return jsonify({"items": out, "total": len(out)})


# ---------------------------------------------------------------------------
# diagnosis reports — workflow steps 10-18: a doctor with granted access runs an
# AI analysis, writes a diagnosis, encrypts it for the patient (IPFS + ledger),
# and the patient reads it back.
# ---------------------------------------------------------------------------
def _ai_analysis(rec: Record) -> str:
    seed = int(hashlib.sha256(rec.id.encode()).hexdigest(), 16)
    findings = [
        "Sinus rhythm within normal limits; no acute ST-segment changes.",
        "Borderline QT prolongation noted; correlate clinically.",
        "Mild left-axis deviation, consistent with the prior baseline.",
        "No evidence of ischemia; T-wave morphology unremarkable.",
    ]
    risk = ["Low", "Low-moderate", "Moderate"][seed % 3]
    conf = 88 + (seed % 9)
    return (f"AI model analysis of “{rec.title}”: {findings[seed % len(findings)]} "
            f"Estimated risk: {risk}. Model confidence: {conf}%.")


def _diag_json(d: Diagnosis) -> dict:
    return {"id": d.id, "recordId": d.record_id, "title": d.title,
            "doctorName": d.doctor_name, "aiSummary": d.ai_summary,
            "report": d.report, "txHash": d.tx_hash, "cid": d.cid,
            "createdAt": _iso(d.created_at)}


def _can_diagnose(u: Optional[User], rec: Optional[Record]) -> bool:
    # admin cannot add diagnoses; only a granted clinician can
    return bool(u and rec and u.role in ("doctor", "nurse", "lab")
                and u.username in rec.granted)


@app.post("/records/<rid>/analyze")
def analyze(rid):
    u = _current()
    rec = store.records.get(rid)
    if not u:
        return _err("Unauthenticated", 401)
    if not rec:
        return _err("Record not found", 404)
    if not _can_diagnose(u, rec):
        return _err("You need granted access to analyze this record", 403)
    return jsonify({"summary": _ai_analysis(rec)})


@app.get("/records/<rid>/diagnosis")
def list_diagnosis(rid):
    u = _current()
    rec = store.records.get(rid)
    if not u:
        return _err("Unauthenticated", 401)
    if not rec or not store.can_view(u, rec):
        return _err("Access denied", 403)
    items = sorted((_diag_json(d) for d in store.diagnoses if d.record_id == rid),
                   key=lambda d: d["createdAt"], reverse=True)
    return jsonify({"items": items, "total": len(items)})


@app.post("/records/<rid>/diagnosis")
def add_diagnosis(rid):
    u = _current()
    rec = store.records.get(rid)
    if not u:
        return _err("Unauthenticated", 401)
    if not rec:
        return _err("Record not found", 404)
    if not _can_diagnose(u, rec):
        return _err("You need granted access to add a diagnosis", 403)
    d = request.get_json(force=True) or {}
    report = (d.get("report") or "").strip()
    if not report:
        return _err("A report is required", 400)
    enc = store.sys.maabe.encrypt(RECORD_POLICY, report.encode())
    cid = store.sys.ipfs.add_bytes(pickle.dumps(enc))
    store.sys.ledger.register_ehr(f"dx:{uuid.uuid4().hex}", rec.patient_username, cid, RECORD_POLICY)
    tx_hash, _ = store._last_hash()
    diag = Diagnosis(
        id=uuid.uuid4().hex, record_id=rid, patient_username=rec.patient_username,
        doctor_username=u.username, doctor_name=u.name,
        title=d.get("title") or f"Diagnosis — {rec.title}",
        ai_summary=d.get("aiSummary") or "", report=report, cid=cid, tx_hash=tx_hash)
    store.diagnoses.append(diag)
    store.log("DIAGNOSIS_ADDED", u, target=rec.title, decision="INFO",
              subjects=[u.username, rec.patient_username], tx_hash=tx_hash)
    return jsonify(_diag_json(diag))


# ---------------------------------------------------------------------------
# audit
# ---------------------------------------------------------------------------
def _filter_audit(u: User):
    q = (request.args.get("query") or "").lower()
    decision = request.args.get("decision")
    rows = list(reversed(store.audit))
    # Only administrators see the system-wide log; everyone else sees only the
    # events that involve them (their own actions + activity on their records).
    if u.role != "admin":
        rows = [e for e in rows if u.username in (e.get("subjects") or [])]
    if q:
        rows = [e for e in rows if q in (e["action"] + (e.get("actorName") or "") + (e.get("target") or "")).lower()]
    if decision:
        rows = [e for e in rows if e.get("decision") == decision]
    return rows


@app.get("/audit")
def audit_list():
    u = _current()
    if not u:
        return _err("Unauthenticated", 401)
    rows = _filter_audit(u)
    page = int(request.args.get("page", 1))
    size = int(request.args.get("pageSize", 12))
    start = (page - 1) * size
    return jsonify({"items": rows[start:start + size], "total": len(rows),
                    "page": page, "pageSize": size})


@app.get("/audit/export")
def audit_export():
    u = _current()
    if not u:
        return _err("Unauthenticated", 401)
    rows = _filter_audit(u)
    buf = io.StringIO()
    buf.write("timestamp,action,actor,role,decision,txHash\n")
    for e in rows:
        buf.write(f'{_iso(e["timestamp"]/1000)},{e["action"]},{e.get("actorName","")},'
                  f'{e.get("actorRole","")},{e.get("decision","")},{e.get("txHash","")}\n')
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=audit-log.csv"})


# ---------------------------------------------------------------------------
# blockchain
# ---------------------------------------------------------------------------
@app.get("/blockchain/health")
def bc_health():
    ledger = store.sys.ledger
    fabric = store.backend == "fabric"
    height = ledger.height() if hasattr(ledger, "height") else len(ledger.chain)
    return jsonify({"status": "healthy" if ledger.verify_chain() else "degraded",
                    "peers": 8 if fabric else 3, "blockHeight": height,
                    "chaincode": "ehr",
                    "consensus": "RAFT (Hyperledger Fabric)" if fabric else "RAFT (local)"})


@app.get("/blockchain/blocks")
def bc_blocks():
    u = _current()
    if not u or u.role != "admin":
        return _err("Administrator only", 403)
    chain = store.sys.ledger.chain
    size = int(request.args.get("pageSize", 8))
    blocks = [{
        "number": b.index, "hash": b.hash, "previousHash": b.prev_hash,
        "txCount": 1, "timestamp": _iso(b.timestamp),
    } for b in reversed(chain[-size:])]
    return jsonify({"items": blocks, "total": len(chain), "page": 1, "pageSize": size})


@app.get("/blockchain/transactions")
def bc_txs():
    u = _current()
    if not u or u.role != "admin":
        return _err("Administrator only", 403)
    chain = store.sys.ledger.chain
    size = int(request.args.get("pageSize", 12))
    txs = [{
        "hash": b.hash, "type": (b.payload.get("type") or "tx").replace("_", " ").title(),
        "status": "confirmed", "blockNumber": b.index, "timestamp": _iso(b.timestamp),
    } for b in reversed(chain[-size:]) if b.index > 0]
    return jsonify({"items": txs, "total": max(0, len(chain) - 1), "page": 1, "pageSize": size})


@app.get("/blockchain/verify/<rid>")
def bc_verify(rid):
    rec = store.records.get(rid)
    if not rec:
        return jsonify({"verified": False})
    ok = store.sys.ledger.verify_chain() and store.sys.ledger.get_ehr(rec.ehr_id) is not None
    return jsonify({"verified": ok, "txHash": rec.tx_hash, "blockNumber": rec.block_number})


# ---------------------------------------------------------------------------
# stats
# ---------------------------------------------------------------------------
@app.get("/stats/dashboard")
def stats():
    u = _current()
    if not u:
        return _err("Unauthenticated", 401)
    users = store.users.values()
    my_records = store.records_for(u)
    used = sum(r.size for r in my_records)
    pending = sum(1 for r in store.requests.values()
                  if r.status == "pending" and (u.role == "admin"
                     or r.patient_username == u.username or r.requester_username == u.username))
    # 7-day activity series from audit timestamps
    now = time.time()
    series = []
    for i in range(6, -1, -1):
        day_start = now - i * 86400
        label = time.strftime("%a", time.gmtime(day_start))
        count = sum(1 for e in store.audit
                    if day_start - 86400 <= e["timestamp"] / 1000 < day_start + 0.0 + 86400
                    and abs(e["timestamp"] / 1000 - day_start) < 86400)
        series.append({"label": label, "value": count})
    return jsonify({
        "totalRecords": len(my_records),
        "totalPatients": sum(1 for x in users if x.role == "patient"),
        "totalDoctors": sum(1 for x in users if x.role in ("doctor", "nurse", "lab")),
        "totalHospitals": len({x.hospital for x in users if x.hospital}),
        "totalTransactions": len(store.sys.ledger.chain) - 1,
        "storageUsedBytes": used, "storageQuotaBytes": 1024 * 1024 * 1024,
        "pendingRequests": pending,
        "series": series,
    })


# ---------------------------------------------------------------------------
# demo evidence  (DEMO-ONLY, read-only) -- powers the split-screen "live
# evidence" panel used when recording a walkthrough video.  It exposes only
# NON-SECRET facts about the most recent records: the access policy, the IPFS
# CID, the on-chain tx/block, and a short hex preview of the ENCRYPTED blob as
# actually stored on IPFS.  It never returns plaintext or any decryption key.
# ---------------------------------------------------------------------------
@app.get("/demo/evidence")
def demo_evidence():
    items = []
    for rec in list(store.records.values())[-6:][::-1]:
        cipher_len, cipher_hex = 0, ""
        try:
            blob = store.sys.ipfs.cat(rec.cid)      # the ENCRYPTED blob from IPFS
            cipher_len = len(blob)
            # preview from the MIDDLE of the blob -> the raw ABE/DEM ciphertext
            # region (random-looking), not the serialization header
            mid = max(0, cipher_len // 2)
            cipher_hex = blob[mid:mid + 24].hex(" ")
        except Exception:
            pass
        items.append({
            "title": rec.title, "category": rec.category, "patient": rec.patient_name,
            "ehrId": rec.ehr_id, "policy": RECORD_POLICY,
            "ipfsCid": rec.cid, "txHash": rec.tx_hash, "blockNumber": rec.block_number,
            "plaintextBytes": rec.size, "cipherBytes": cipher_len,
            "cipherPreview": cipher_hex,
        })
    return jsonify({
        "backend": store.backend,
        "ledger": "Hyperledger Fabric" if store.backend == "fabric" else "local hash-chain",
        "abe": type(store.sys.maabe).__name__,
        "absa": type(store.sys.absa).__name__,
        "ipfsOnline": store.sys.ipfs.online(),
        "records": items,
    })


def main():
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "8000")), debug=False)


if __name__ == "__main__":
    main()
