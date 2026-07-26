"""
Task 3 comparison: BGW broadcast encryption vs Ring-LWE (post-quantum lattice).

Use-case: share one record's 256-bit symmetric key with a care-team of size |S|.

  * BGW broadcast : encrypt ONCE to the whole set S -> one constant-size
    ciphertext; classical (pairing) security.
  * Ring-LWE      : single-recipient PKE, so encrypt the key to EACH member ->
    |S| ciphertexts (size grows linearly); post-quantum security.

Measures keygen/encrypt/decrypt time, key sizes, and total ciphertext size vs
group size, and writes a CSV + chart.

    python -m benchmarks.broadcast_vs_ringlwe
"""
from __future__ import annotations

import csv
import statistics
import time
from pathlib import Path

RESULTS = Path(__file__).resolve().parent.parent / "results"


def _timeit(fn, repeat=3):
    ts = []
    for _ in range(repeat):
        t = time.perf_counter()
        fn()
        ts.append((time.perf_counter() - t) * 1000)
    return statistics.mean(ts)


def main():
    import secrets
    from ehr.broadcast import bgw
    from ehr.common import bls
    from ehr.lattice.ringlwe import RingLWE

    key = secrets.token_bytes(32)                 # the 256-bit record key to share
    key_bits = [(key[i // 8] >> (i % 8)) & 1 for i in range(256)]
    sizes = [1, 2, 4, 8, 16, 32, 64]

    # --- BGW setup (universe of 64 users) ---
    n = 64
    bgw_sys = bgw.BGWBroadcast(n)
    bgw_hdr = None
    bgw_enc = _timeit(lambda: bgw_sys.encrypt(list(range(1, 9)), key))
    _ct = bgw_sys.encrypt(list(range(1, 9)), key)
    bgw_dec = _timeit(lambda: bgw_sys.decrypt(_ct, 1))
    bgw_hdr = (len(bytes.fromhex(bls.point2_to_hex(_ct.header.c0)))
               + len(bytes.fromhex(bls.point2_to_hex(_ct.header.c1))))
    bgw_sk = len(bytes.fromhex(bls.point1_to_hex(bgw_sys.private_key(1))))

    # --- Ring-LWE ---
    rlwe = RingLWE(n=256, q=12289)
    rl_keygen = _timeit(lambda: rlwe.keygen())
    pk, sk = rlwe.keygen()
    rl_enc = _timeit(lambda: rlwe.encrypt(pk, key_bits))
    _rct = rlwe.encrypt(pk, key_bits)
    rl_dec = _timeit(lambda: rlwe.decrypt(sk, _rct))
    rl_ct = rlwe.ciphertext_bytes()
    rl_pk = rlwe.public_key_bytes()
    rl_sk = rlwe.secret_key_bytes()

    # --- totals vs group size ---
    rows = []
    for s in sizes:
        bgw_total = bgw_hdr + 48            # constant header + short wrapped key
        rlwe_total = rl_ct * s             # one ciphertext per recipient
        rows.append((s, bgw_total, rlwe_total,
                     round(bgw_enc, 1), round(rl_enc * s, 1),
                     round(bgw_dec, 1), round(rl_dec, 1)))

    # print summary
    print("=" * 78)
    print("BGW BROADCAST vs RING-LWE (sharing a 256-bit key with a care-team)")
    print("=" * 78)
    print(f"{'Property':<34}{'BGW broadcast':<22}{'Ring-LWE (PQ)'}")
    print("-" * 78)
    print(f"{'Security':<34}{'classical (pairings)':<22}{'post-quantum (lattice)'}")
    print(f"{'Recipients per ciphertext':<34}{'whole set S':<22}{'one (per-member)'}")
    print(f"{'Ciphertext vs group size':<34}{'constant':<22}{'linear (x |S|)'}")
    print(f"{'Public/secret key size (B)':<34}{'~' + str(bgw_sk) + ' sk':<22}{str(rl_pk)+' pk / '+str(rl_sk)+' sk'}")
    print(f"{'KeyGen (ms)':<34}{'(system setup)':<22}{rl_keygen:.1f}")
    print(f"{'Encrypt (ms, one op)':<34}{bgw_enc:<22.1f}{rl_enc:.1f}")
    print(f"{'Decrypt (ms, one op)':<34}{bgw_dec:<22.1f}{rl_dec:.1f}")
    print()
    print(f"{'|S|':>4} | {'BGW total (B)':>14} | {'RingLWE total (B)':>18} | "
          f"{'BGW enc':>8} | {'RLWE enc':>9}")
    print("-" * 70)
    for s, bt, rt, be, re, bd, rd in rows:
        print(f"{s:>4} | {bt:>14} | {rt:>18} | {be:>8} | {re:>9}")

    # save CSV
    RESULTS.mkdir(exist_ok=True)
    with (RESULTS / "broadcast_vs_ringlwe.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["group_size", "bgw_total_bytes", "ringlwe_total_bytes",
                    "bgw_encrypt_ms", "ringlwe_encrypt_total_ms",
                    "bgw_decrypt_ms", "ringlwe_decrypt_ms"])
        w.writerows(rows)

    # chart: total ciphertext size vs group size
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(6, 3.6))
        ax.plot(sizes, [r[1] for r in rows], "o-", label="BGW broadcast (constant)")
        ax.plot(sizes, [r[2] for r in rows], "s-", label="Ring-LWE (per recipient)")
        ax.set_xlabel("care-team size |S|")
        ax.set_ylabel("total ciphertext size (bytes)")
        ax.set_title("Total Ciphertext Size vs Group Size")
        ax.legend(fontsize=8)
        ax.grid(True, ls=":", alpha=0.5)
        fig.tight_layout()
        fig.savefig(RESULTS / "broadcast_vs_ringlwe.png", dpi=130)
        plt.close(fig)
        print("\n[chart] results/broadcast_vs_ringlwe.png")
    except Exception as e:
        print("chart skipped:", e)


if __name__ == "__main__":
    main()
