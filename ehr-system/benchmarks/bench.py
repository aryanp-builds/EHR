"""
Performance benchmarks reproducing the paper's experiments (Section VII).

Measures execution times for the ABSA, MA-ABE, and Paillier modules and the
local-ledger transaction throughput, mirroring the paper's figures:

    Fig. 7 / 13 / 20 : ABSA sign, aggregate, and (constant) verify times
    Fig. 10 / 18     : MA-ABE keygen / encrypt / decrypt vs. number of attributes
    Fig. 11 / 12     : Paillier keygen vs. key bits; op time vs. input size
    Fig. 14-17       : blockchain transaction throughput (here: local ledger)

Runs without matplotlib (prints a table + writes CSV to results/); if matplotlib
is installed it also saves PNG charts to results/.

Usage::

    python -m benchmarks.bench all        # everything (slow)
    python -m benchmarks.bench absa       # one group
    python -m benchmarks.bench maabe paillier
"""
from __future__ import annotations

import csv
import statistics
import sys
import time
from pathlib import Path

RESULTS = Path(__file__).resolve().parent.parent / "results"
RESULTS.mkdir(exist_ok=True)

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    HAVE_PLT = True
except Exception:
    HAVE_PLT = False


def _timeit(fn, repeat=5):
    """Return mean milliseconds over ``repeat`` runs (best-effort warm-up)."""
    fn()  # warm-up
    samples = []
    for _ in range(repeat):
        t0 = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - t0) * 1000.0)
    return statistics.mean(samples)


def _save_csv(name, header, rows):
    path = RESULTS / f"{name}.csv"
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"   wrote {path}")


def _bar(name, title, xlabel, ylabel, labels, values):
    if not HAVE_PLT:
        return
    plt.figure(figsize=(6, 4))
    plt.bar([str(x) for x in labels], values, color="#3b7dd8")
    plt.title(title); plt.xlabel(xlabel); plt.ylabel(ylabel)
    plt.tight_layout(); plt.savefig(RESULTS / f"{name}.png", dpi=120); plt.close()
    print(f"   wrote {RESULTS / f'{name}.png'}")


def _line(name, title, xlabel, ylabel, xs, series, logx=False):
    if not HAVE_PLT:
        return
    plt.figure(figsize=(6, 4))
    for label, ys in series.items():
        plt.plot(xs, ys, marker="o", label=label)
    if logx:
        plt.xscale("log")
    plt.title(title); plt.xlabel(xlabel); plt.ylabel(ylabel); plt.legend()
    plt.grid(True, alpha=0.3)
    plt.tight_layout(); plt.savefig(RESULTS / f"{name}.png", dpi=120); plt.close()
    print(f"   wrote {RESULTS / f'{name}.png'}")


# ===========================================================================
# ABSA
# ===========================================================================
def bench_absa():
    from ehr.absa import absa
    print("\n[ABSA]  (paper Fig. 7/13/20)")
    gid = "GID:bench"
    auths = [absa.AttributeAuthority.setup(f"A{i}", f"attr{i}") for i in range(10)]
    keys = [absa.SigningKey(gid, a.attribute, a.name, a.extract(gid),
                            a.participant_vk(gid)) for a in auths]
    msg = b"benchmark-challenge"

    sign_ms = _timeit(lambda: absa.sign(msg, keys[0]), repeat=10)
    sig0 = absa.sign(msg, keys[0])
    vk0 = keys[0].vk
    agg_ms = _timeit(lambda: absa.aggregate_signatures([sig0, sig0], [vk0, vk0]),
                     repeat=10)
    s_agg = absa.aggregate_signatures([sig0], [vk0])
    v_agg = absa.aggregate_verification_keys([vk0])
    verify_ms = _timeit(lambda: absa.verify(msg, s_agg, v_agg), repeat=10)
    print(f"   sign={sign_ms:.1f} ms/attr   aggregate(2)={agg_ms:.3f} ms   "
          f"verify={verify_ms:.1f} ms")

    # verify time vs number of individual signatures (should stay ~constant)
    counts = [1, 2, 4, 8]
    verify_series = []
    for n in counts:
        sigs = [absa.sign(msg, keys[i]) for i in range(n)]
        vks = [keys[i].vk for i in range(n)]
        sa = absa.aggregate_signatures(sigs, vks)
        va = absa.aggregate_verification_keys(vks)
        verify_series.append(_timeit(lambda: absa.verify(msg, sa, va), repeat=5))
    print(f"   verify vs #sigs {counts} -> "
          f"{[round(v,1) for v in verify_series]} ms (constant after aggregation)")

    _save_csv("absa_verify_vs_count", ["num_signatures", "verify_ms"],
              list(zip(counts, verify_series)))
    _bar("absa_phase_times", "ABSA phase times", "phase", "time (ms)",
         ["sign", "aggregate", "verify"], [sign_ms, agg_ms, verify_ms])
    _line("absa_verify_vs_count", "ABSA verify time vs #individual signatures",
          "#individual signatures", "verify time (ms)",
          counts, {"aggregated verify": verify_series})


# ===========================================================================
# MA-ABE
# ===========================================================================
def bench_maabe():
    from ehr.abe.maabe import MultiAuthorityABE
    print("\n[MA-ABE]  (paper Fig. 10/18)")
    counts = [2, 4, 6, 8, 10]
    keygen_ms, enc_ms, dec_ms = [], [], []
    for n in counts:
        ma = MultiAuthorityABE()
        attrs = [f"Attr{i}" for i in range(n)]
        ma.add_authority("Auth", attrs)
        policy = " and ".join(attrs)                 # AND of n attributes
        data = b"x" * 256

        keygen_ms.append(_timeit(lambda: ma.keygen("GID:u", attrs), repeat=3))
        enc = None
        def _enc():
            nonlocal enc
            enc = ma.encrypt(policy, data)
        enc_ms.append(_timeit(_enc, repeat=3))
        uk = ma.keygen("GID:u", attrs)
        dec_ms.append(_timeit(lambda: ma.decrypt(enc, uk), repeat=3))
        print(f"   n={n:2}: keygen={keygen_ms[-1]:6.1f}  enc={enc_ms[-1]:6.1f}  "
              f"dec={dec_ms[-1]:6.1f} ms")

    _save_csv("maabe_vs_attrs",
              ["num_attributes", "keygen_ms", "encrypt_ms", "decrypt_ms"],
              list(zip(counts, keygen_ms, enc_ms, dec_ms)))
    _line("maabe_vs_attrs", "MA-ABE time vs #attributes", "#attributes",
          "time (ms)", counts,
          {"keygen": keygen_ms, "encrypt": enc_ms, "decrypt": dec_ms})


# ===========================================================================
# Paillier
# ===========================================================================
def bench_paillier():
    from ehr.paillier import he
    print("\n[Paillier]  (paper Fig. 11/12)")
    # keygen vs key bits
    bits = [128, 256, 512, 1024, 2048]
    keygen_ms = [_timeit(lambda b=b: he.HeContext.generate(n_length=b), repeat=3)
                 for b in bits]
    for b, t in zip(bits, keygen_ms):
        print(f"   keygen {b:4} bits: {t:8.1f} ms")

    # op time vs input size (add / scalar-mul / decrypt) at fixed key size
    ctx = he.HeContext.generate(n_length=1024)
    sizes = [2 ** 8, 2 ** 12, 2 ** 16]
    add_ms, mul_ms, dec_ms = [], [], []
    for v in sizes:
        a, b = ctx.encrypt(v), ctx.encrypt(v)
        add_ms.append(_timeit(lambda: he.homomorphic_add(a, b), repeat=5))
        mul_ms.append(_timeit(lambda: he.homomorphic_scalar_mul(a, 3), repeat=5))
        s = a + b
        dec_ms.append(_timeit(lambda: ctx.decrypt(s), repeat=5))
    print(f"   ops @1024-bit vs input {sizes}: "
          f"add={[round(x,2) for x in add_ms]} "
          f"mul={[round(x,2) for x in mul_ms]} dec={[round(x,2) for x in dec_ms]} ms")

    _save_csv("paillier_keygen", ["bits", "keygen_ms"], list(zip(bits, keygen_ms)))
    _save_csv("paillier_ops", ["input_size", "add_ms", "mul_ms", "dec_ms"],
              list(zip(sizes, add_ms, mul_ms, dec_ms)))
    _line("paillier_keygen", "Paillier keygen vs key bits", "key size (bits)",
          "time (ms)", bits, {"keygen": keygen_ms})
    _line("paillier_ops", "Paillier op time vs input size", "input size",
          "time (ms)", sizes,
          {"add": add_ms, "scalar-mul": mul_ms, "decrypt": dec_ms}, logx=True)


# ===========================================================================
# BGW broadcast encryption
# ===========================================================================
def bench_broadcast():
    from ehr.broadcast import bgw
    from ehr.common import bls
    print("\n[BGW broadcast]  (constant-size ciphertext, O(1) revocation)")

    # (a) setup time vs universe size n
    ns = [4, 8, 16, 32, 64]
    setup_ms = [_timeit(lambda k=k: bgw.BGWBroadcast(k), repeat=3) for k in ns]
    for k, t in zip(ns, setup_ms):
        print(f"   setup n={k:3}: {t:8.1f} ms")

    # (b) encrypt/decrypt time + header size vs #recipients |S| at fixed n
    n = 64
    sysb = bgw.BGWBroadcast(n)
    data = b"x" * 256
    sizes = [1, 2, 4, 8, 16, 32, 64]
    enc_ms, dec_ms, hdr_bytes = [], [], []
    for s in sizes:
        S = list(range(1, s + 1))
        ct = {}
        enc_ms.append(_timeit(lambda S=S: ct.__setitem__("c", sysb.encrypt(S, data)),
                              repeat=3))
        c = ct["c"]
        dec_ms.append(_timeit(lambda: sysb.decrypt(c, 1), repeat=3))
        hb = (len(bytes.fromhex(bls.point2_to_hex(c.header.c0)))
              + len(bytes.fromhex(bls.point2_to_hex(c.header.c1))))
        hdr_bytes.append(hb)
        print(f"   |S|={s:3}: enc={enc_ms[-1]:6.1f}  dec={dec_ms[-1]:6.1f} ms  "
              f"header={hb} B")

    keysz = len(bytes.fromhex(bls.point1_to_hex(sysb.private_key(1))))
    print(f"   private key size = {keysz} B (one G1 element, constant); "
          f"header stays {hdr_bytes[0]} B for all |S| (constant).")

    _save_csv("bgw_setup_vs_n", ["universe_n", "setup_ms"], list(zip(ns, setup_ms)))
    _save_csv("bgw_vs_recipients",
              ["num_recipients", "encrypt_ms", "decrypt_ms", "header_bytes"],
              list(zip(sizes, enc_ms, dec_ms, hdr_bytes)))
    _line("bgw_setup_vs_n", "BGW setup vs universe size n", "universe size n",
          "time (ms)", ns, {"setup": setup_ms})
    _line("bgw_time_vs_recipients", "BGW enc/dec vs #recipients", "#recipients |S|",
          "time (ms)", sizes, {"encrypt": enc_ms, "decrypt": dec_ms})
    _line("bgw_header_size", "BGW ciphertext header size vs #recipients (constant)",
          "#recipients |S|", "header size (bytes)", sizes, {"header": hdr_bytes})


# ===========================================================================
# Ledger throughput
# ===========================================================================
def bench_ledger():
    from ehr.fabric import get_ledger, model as m
    print("\n[Ledger throughput]  (paper Fig. 14-17; here: local ledger)")
    lg = get_ledger("local")
    lg.register_ehr("ehr#1", "GID:p", "cid", "(Doctor)")
    lg.add_acl_rule(m.ACLRule("R", "d", "s", m.READ, "ehr#1",
                              [("threshold_met", "==", "true")], m.ALLOW))
    N = 2000
    t0 = time.perf_counter()
    for i in range(N):
        lg.request_access(f"u{i}", "ehr#1", m.READ, True, {})
    dt = time.perf_counter() - t0
    tps = N / dt
    print(f"   processed {N} access-control tx in {dt:.3f}s -> {tps:,.0f} tx/s "
          f"(local); chain integrity={lg.verify_chain()}")
    _save_csv("ledger_throughput", ["num_tx", "seconds", "tps"], [[N, dt, tps]])


GROUPS = {"absa": bench_absa, "maabe": bench_maabe,
          "paillier": bench_paillier, "broadcast": bench_broadcast,
          "ledger": bench_ledger}


def main(argv):
    which = argv or ["all"]
    if which == ["all"]:
        which = list(GROUPS)
    print(f"matplotlib charts: {'ON' if HAVE_PLT else 'OFF (CSV only)'}")
    for name in which:
        if name in GROUPS:
            GROUPS[name]()
        else:
            print(f"unknown benchmark group: {name!r} (choose from {list(GROUPS)})")
    print(f"\nResults saved under: {RESULTS}")


if __name__ == "__main__":
    main(sys.argv[1:])
