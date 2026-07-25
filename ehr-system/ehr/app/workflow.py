"""
Command-line demo of the hybrid blockchain-edge EHR workflow (paper Fig. 6).

Run::

    python -m ehr.app.workflow demo                 # local ledger (default)
    python -m ehr.app.workflow demo --backend fabric  # real Hyperledger Fabric

The demo reproduces the paper's running example: patient *Annie Foster* is
attested by the DMV (driver_license), Blue Cross (insurance_id) and Mercy
Hospital (patient_id); her EHR is encrypted under
``(Doctor or Nurse) and Floor in 2-5``.  A Mercy doctor (1-of-3 ABSA threshold)
gains access; an insurance researcher requires 3-of-3; an unauthorized user is
denied and logged.
"""
from __future__ import annotations

import click

from ehr.fabric import model as m
from ehr.app.system import EHRSystem


ABE_POLICY = "(Doctor or Nurse) and Floor in 2-5"
PATIENT_GID = "GID:Annie-Foster:1"
EHR_ID = "ehr#205"
EHR_DATA = (b'{"patient":"Annie Foster","dx":"stage-1 hypertension",'
            b'"bp":"150/95","hr":78,"note":"routine urine examination pending"}')


def build_system(backend: str, absa_backend: str = "python",
                 abe_backend: str = "python") -> EHRSystem:
    sys = EHRSystem(ledger_backend=backend, absa_backend=absa_backend,
                    abe_backend=abe_backend)
    # ABSA authorities for the patient's private attributes
    sys.add_absa_authority("DMV", "driver_license")
    sys.add_absa_authority("BlueCross", "insurance_id")
    sys.add_absa_authority("MercyHospital", "patient_id")
    # MA-ABE authorities for data-user attributes
    sys.add_abe_authority("HospitalHR", ["Doctor", "Nurse", "Cardiologist",
                                         "RespiratorySpecialist"])
    sys.add_abe_authority("FacilitiesDept", [f"Floor:{i}" for i in range(1, 8)])
    # ACL Rule1: a Mercy doctor whose ABSA threshold is met may READ ehr#205
    sys.add_acl_rule(m.ACLRule(
        rule_id="Rule1",
        description="Only doctor from Mercy Hospital can access EHR",
        subject="Mercy.Doctor", operation=m.READ, object_id=EHR_ID,
        conditions=[("role", "==", "Doctor"), ("organization", "==", "Mercy"),
                    ("threshold_met", "==", "true")],
        action=m.ALLOW,
    ))
    # ACL Rule2: a Blue Cross insurance researcher (full 3-of-3 threshold) may READ
    sys.add_acl_rule(m.ACLRule(
        rule_id="Rule2",
        description="Blue Cross researcher with full attribute proof may access",
        subject="BlueCross.Researcher", operation=m.READ, object_id=EHR_ID,
        conditions=[("role", "==", "Researcher"),
                    ("organization", "==", "BlueCross"),
                    ("threshold_met", "==", "true")],
        action=m.ALLOW,
    ))
    return sys


def _print_result(title, result):
    click.echo(click.style(f"\n=== {title} ===", fg="cyan", bold=True))
    for s in result.steps:
        click.echo("   • " + s)
    if result.plaintext is not None:
        click.echo(click.style("   ► EHR recovered: ", fg="green")
                   + result.plaintext.decode(errors="replace"))
    else:
        click.echo(click.style("   ► access denied / no plaintext", fg="red"))


@click.group()
def cli():
    """Hybrid Blockchain-Edge EHR management demo."""


@cli.command()
@click.option("--backend", type=click.Choice(["local", "fabric"]),
              default="local", help="ledger backend")
@click.option("--absa", "absa_backend", type=click.Choice(["python", "ursa", "auto"]),
              default="python", help="ABSA backend (ursa = real Hyperledger Ursa)")
@click.option("--abe", "abe_backend", type=click.Choice(["python", "openabe", "auto"]),
              default="python", help="MA-ABE backend (openabe = real OpenABE)")
def demo(backend, absa_backend, abe_backend):
    """Run the full Fig. 6 workflow end-to-end."""
    sys = build_system(backend, absa_backend, abe_backend)
    click.echo(click.style(
        f"Hybrid Blockchain-Edge EHR  (ledger={backend}, "
        f"absa={sys.absa.name}, abe={sys.maabe.name})", bold=True))

    # --- patient onboarding ---
    click.echo("\n[setup] Encrypting Annie's EHR with MA-ABE, storing on IPFS, "
               "registering CID on-chain, ABSA-signing attributes...")
    patient = sys.register_patient(
        gid=PATIENT_GID, ehr_id=EHR_ID, ehr_bytes=EHR_DATA,
        abe_policy=ABE_POLICY,
        absa_attributes=["driver_license", "insurance_id", "patient_id"],
    )
    rec = sys.ledger.get_ehr(EHR_ID)
    click.echo(f"        on-chain EHR address: CID={rec.cid[:24]}...  policy={rec.policy!r}")
    click.echo(f"        IPFS storage online: {sys.ipfs.online()}")

    # --- data users ---
    doctor = sys.register_data_user(
        gid="GID:Charlie", label="Mercy.Doctor#102",
        abe_attributes=["Doctor", "Floor:4", "Cardiologist"],
        request_ctx={"role": "Doctor", "organization": "Mercy"},
    )
    researcher = sys.register_data_user(
        gid="GID:Researcher", label="BlueCross.Researcher#7",
        abe_attributes=["Nurse", "Floor:3"],   # satisfies the ABE policy
        request_ctx={"role": "Researcher", "organization": "BlueCross"},
    )
    intruder = sys.register_data_user(
        gid="GID:Mallory", label="Other.Doctor#66",
        abe_attributes=["Doctor", "Floor:6"],
        request_ctx={"role": "Doctor", "organization": "OtherHospital"},
    )

    # 0) Consent gate: the doctor authenticates + satisfies the ACL, but the
    #    patient has NOT consented yet -> access is DENIED. Access is completely
    #    consent-based: attributes alone are never enough.
    r0 = sys.request_access(doctor, patient,
                            presented_attributes=["patient_id"], threshold=1)
    _print_result("Doctor access BEFORE consent (expect DENY)", r0)

    # The patient explicitly consents to the doctor and the researcher.
    sys.grant_consent(patient, doctor)
    sys.grant_consent(patient, researcher)
    click.echo(click.style(
        "\n[patient] granted consent to Mercy.Doctor#102 and BlueCross.Researcher#7",
        fg="yellow"))

    # 1) Doctor: now has consent + 1-of-3 ABSA threshold + ACL -> ALLOW
    r1 = sys.request_access(doctor, patient,
                            presented_attributes=["patient_id"], threshold=1)
    _print_result("Doctor access WITH consent (1-of-3 threshold)", r1)

    # 2) Insurance researcher: consent + full 3-of-3 ABSA threshold
    r2 = sys.request_access(researcher, patient,
                            presented_attributes=["driver_license", "insurance_id",
                                                  "patient_id"], threshold=3)
    _print_result("Insurance researcher access (3-of-3 threshold)", r2)

    # 3) Intruder from another hospital: no consent (and ACL denies) -> DENY
    r3 = sys.request_access(intruder, patient,
                            presented_attributes=["patient_id"], threshold=1)
    _print_result("Unauthorized hospital access attempt", r3)

    # 4) Patient revokes the doctor's consent -> the same doctor is now denied,
    #    proving the patient stays in control at all times.
    sys.revoke_consent(patient, doctor)
    click.echo(click.style("\n[patient] revoked consent from Mercy.Doctor#102",
                           fg="yellow"))
    r4 = sys.request_access(doctor, patient,
                            presented_attributes=["patient_id"], threshold=1)
    _print_result("Doctor access AFTER revocation (expect DENY)", r4)

    # --- audit trail ---
    click.echo(click.style("\n=== On-chain access log (immutable) ===",
                           fg="cyan", bold=True))
    for e in sys.ledger.get_access_log(EHR_ID):
        click.echo(f"   [{e.decision:5}] {e.requester:22} op={e.operation} "
                   f"absa={e.absa_verified} :: {e.reason}")
    if backend == "local":
        click.echo(f"   hash-chain integrity verified: {sys.ledger.verify_chain()}")

    # --- Paillier privacy-preserving insurance claim (Sec. V-C) ---
    click.echo(click.style("\n=== Insurance claim check on encrypted data "
                           "(Paillier HE) ===", fg="cyan", bold=True))
    from ehr.paillier import he
    ctx = he.HeContext.generate(n_length=1024)
    recorded_amount = 4500          # actual billed amount in the EHR (private)
    predicted_claim = 4500          # insurer's predictive-analytics figure
    enc_recorded = ctx.encrypt(recorded_amount)
    enc_claim = ctx.encrypt(predicted_claim)
    settled = he.claim_is_settled(ctx, enc_claim, enc_recorded)
    click.echo(f"   • Insurer computes Enc(claim) - Enc(recorded) on ciphertexts "
               f"without decrypting either value")
    click.echo(f"   • Claim settled (values match): "
               + click.style(str(settled), fg="green" if settled else "red"))
    total = he.homomorphic_add(ctx.encrypt(120), ctx.encrypt(85))
    click.echo(f"   • Homomorphic aggregate of two encrypted readings "
               f"(120)+(85) -> decrypts to {ctx.decrypt(total)}")


CARE_TEAM = {
    1: "Dr. Ellis · Cardiology",
    2: "Dr. Grant · Surgery",
    3: "Nurse Kim · ICU",
    4: "Dr. Okafor · Radiology",
    5: "Dr. Singh · Oncology",
    6: "Dr. Reyes · General Practice",
}


@cli.command()
@click.option("--backend", type=click.Choice(["local", "fabric"]),
              default="local", help="ledger backend")
def broadcast(backend):
    """Broadcast an EHR to a named, *revocable* care team (BGW broadcast encryption).

    Unlike the attribute-policy `demo`, here the patient shares with an explicit
    set of clinicians and can revoke one at O(1) cost (constant-size ciphertext).
    """
    import pickle
    from ehr.broadcast import bgw
    from ehr.common import bls

    click.echo(click.style(
        f"Broadcast-Encryption EHR sharing  (BGW, ledger={backend})", bold=True))
    sysm = EHRSystem(ledger_backend=backend)
    n = len(CARE_TEAM)
    bc = bgw.BGWBroadcast(n)
    click.echo(f"\nCare-team registry ({n} clinicians); each holds a 1-element "
               f"BGW private key ({len(bytes.fromhex(bls.point1_to_hex(bc.private_key(1))))} B):")
    for i, name in CARE_TEAM.items():
        click.echo(f"   #{i}  {name}")

    def _share(S, tag):
        ct = bc.encrypt(S, EHR_DATA)
        cid = sysm.ipfs.add_bytes(pickle.dumps(ct))
        sysm.ledger.register_ehr(EHR_ID, PATIENT_GID, cid, f"broadcast:{sorted(S)}")
        hdr = (len(bytes.fromhex(bls.point2_to_hex(ct.header.c0)))
               + len(bytes.fromhex(bls.point2_to_hex(ct.header.c1))))
        click.echo(click.style(f"\n=== {tag}: broadcast to {sorted(S)} "
                               f"({', '.join(CARE_TEAM[i] for i in sorted(S))}) ===",
                               fg="cyan", bold=True))
        click.echo(f"   encrypted -> IPFS (online={sysm.ipfs.online()}) CID={cid[:24]}...")
        click.echo(f"   on-chain EHR record policy='broadcast:{sorted(S)}'")
        click.echo(f"   ciphertext header = {hdr} B  (constant, independent of |S|)")
        return cid

    # 1) initial share to the active care team
    S = [1, 3, 5]
    cid = _share(S, "Patient shares EHR")

    # 2) whole registry tries to read (fetch from IPFS, then BGW-decrypt)
    fetched = pickle.loads(sysm.ipfs.cat(cid))
    click.echo("\n   care team attempts to read:")
    for i, name in CARE_TEAM.items():
        pt = bc.decrypt(fetched, i)
        if pt is not None:
            click.echo(click.style(f"     [READ ] #{i} {name}: ", fg="green")
                       + pt.decode(errors="replace")[:46] + "...")
        else:
            click.echo(click.style(f"     [deny ] #{i} {name}: not a recipient", fg="red"))

    # 3) revoke Nurse Kim (#3): re-broadcast to S without 3 (O(1), same header size)
    S2 = [1, 5]
    cid2 = _share(S2, "Patient revokes #3 (Nurse Kim)")
    fetched2 = pickle.loads(sysm.ipfs.cat(cid2))
    click.echo("\n   after revocation:")
    for i in (1, 3, 5):
        pt = bc.decrypt(fetched2, i)
        state = (click.style("READ", fg="green") if pt is not None
                 else click.style("DENIED (revoked)", fg="red"))
        click.echo(f"     #{i} {CARE_TEAM[i]}: {state}")

    click.echo(click.style(
        "\nKey property: revocation re-broadcasts with the SAME 2-element header "
        "and no re-keying — O(1) in the number of recipients.", fg="yellow"))


if __name__ == "__main__":
    cli()
