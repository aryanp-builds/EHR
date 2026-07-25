"""
End-to-end performance harness for the running MedLedger API (port 8000).

Measures the operations of the base-paper workflow against the live system:
record upload (encrypt -> IPFS -> ledger), access-control decisions, secure
storage read, and authentication — reporting execution time, latency
percentiles, throughput, and access/response time.

Usage:  python -m benchmarks.api_bench            # API must be running on :8000
"""
from __future__ import annotations

import statistics
import sys
import time
import uuid

import requests

BASE = "http://127.0.0.1:8000"


def _stats(samples_ms):
    s = sorted(samples_ms)
    n = len(s)
    return {
        "n": n,
        "mean": statistics.mean(s),
        "median": statistics.median(s),
        "p95": s[min(n - 1, int(0.95 * n))],
        "min": s[0],
        "max": s[-1],
    }


def _fmt(name, st):
    return (f"  {name:<28} mean={st['mean']:8.2f}  median={st['median']:8.2f}  "
            f"p95={st['p95']:8.2f}  min={st['min']:7.2f}  max={st['max']:7.2f}  ms  (n={st['n']})")


def auth(tok):
    return {"Authorization": f"Bearer {tok}"}


def register(role, name, email, pw, hospital="Metro Health"):
    r = requests.post(f"{BASE}/auth/register", json={
        "role": role, "name": name, "email": email, "password": pw, "hospital": hospital})
    r.raise_for_status()
    return r.json()["accessToken"]


def login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw})
    r.raise_for_status()
    return r.json()["accessToken"]


def main():
    print("MedLedger — end-to-end performance evaluation")
    print(f"target: {BASE}\n")

    tag = uuid.uuid4().hex[:6]
    ptok = register("patient", f"Perf Patient {tag}", f"pp_{tag}@ehr.io", "pw12345")
    dtok = register("doctor", f"Perf Doctor {tag}", f"pd_{tag}@ehr.io", "pw12345")

    payload = b"%PDF-1.4 " + b"clinical-record-bytes " * 200   # ~4 KB record

    # ---- 1. Authentication latency -------------------------------------
    login_ms = []
    for _ in range(20):
        t = time.perf_counter()
        login(f"pp_{tag}@ehr.io", "pw12345")
        login_ms.append((time.perf_counter() - t) * 1000)

    # ---- 2. Record upload (encrypt -> IPFS -> blockchain tx) ------------
    upload_ms, record_ids = [], []
    N_UP = 25
    t_all = time.perf_counter()
    for i in range(N_UP):
        files = {"file": (f"rec{i}.pdf", payload, "application/pdf")}
        data = {"title": f"Record {i}", "category": "Radiology"}
        t = time.perf_counter()
        r = requests.post(f"{BASE}/records/upload", headers=auth(ptok), files=files, data=data)
        upload_ms.append((time.perf_counter() - t) * 1000)
        record_ids.append(r.json()["id"])
    upload_tput = N_UP / (time.perf_counter() - t_all)

    # ---- 3. Access-control decision (request -> grant) -----------------
    req_ms, grant_ms = [], []
    N_AC = 20
    t_all = time.perf_counter()
    for i in range(N_AC):
        rid = record_ids[i % len(record_ids)]
        t = time.perf_counter()
        rr = requests.post(f"{BASE}/access/request", headers=auth(dtok), json={"recordId": rid})
        req_ms.append((time.perf_counter() - t) * 1000)
        qid = rr.json()["id"]
        t = time.perf_counter()
        requests.post(f"{BASE}/access/requests/{qid}/grant", headers=auth(ptok))
        grant_ms.append((time.perf_counter() - t) * 1000)
    ac_tput = N_AC / (time.perf_counter() - t_all)

    # ---- 4. Secure storage read (access/response time) -----------------
    read_ms = []
    for i in range(30):
        rid = record_ids[i % len(record_ids)]
        t = time.perf_counter()
        requests.get(f"{BASE}/records/{rid}/content", headers=auth(ptok))
        read_ms.append((time.perf_counter() - t) * 1000)

    # ---- 5. Ledger / blockchain query ----------------------------------
    health_ms = []
    for _ in range(20):
        t = time.perf_counter()
        requests.get(f"{BASE}/blockchain/health", headers=auth(dtok))
        health_ms.append((time.perf_counter() - t) * 1000)

    print("Latency (lower is better):")
    print(_fmt("Authentication (login)", _stats(login_ms)))
    print(_fmt("Record upload (E2E)", _stats(upload_ms)))
    print(_fmt("  = encrypt+IPFS+tx", _stats(upload_ms)))
    print(_fmt("Access request (tx)", _stats(req_ms)))
    print(_fmt("Access grant (consent+tx)", _stats(grant_ms)))
    print(_fmt("Secure storage read", _stats(read_ms)))
    print(_fmt("Ledger health query", _stats(health_ms)))
    print("\nThroughput:")
    print(f"  Record uploads              {upload_tput:6.1f} ops/s")
    print(f"  Access-control decisions    {ac_tput:6.1f} ops/s")

    health = requests.get(f"{BASE}/blockchain/health", headers=auth(dtok)).json()
    print(f"\nLedger state: height={health['blockHeight']} blocks, "
          f"status={health['status']}, peers={health['peers']}")


if __name__ == "__main__":
    try:
        requests.get(f"{BASE}/blockchain/health", timeout=3)
    except Exception:
        print("ERROR: API not reachable on :8000 — start it with `python -m ehr.web.api`")
        sys.exit(1)
    main()
