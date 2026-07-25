"""
Multi-Authority CP-ABE (MA-ABE) facade.

Ties together the CP-ABE core (:mod:`ehr.abe.cpabe`), the policy/LSSS layer
(:mod:`ehr.abe.lsss`) and the DEM (:mod:`ehr.abe.dem`) into the multi-authority
scheme used by the paper (Guo et al., IEEE TNSM 2023, Section IV-A): several
attribute authorities independently manage disjoint attribute universes and
jointly issue a participant's decryption key, while EHR data is encrypted under
a boolean access policy.

Trust model (mirrors the paper's roles)
--------------------------------------
* A one-time **system setup** fixes the global parameters and the master
  scalars ``(alpha, a)`` -- the paper's ``Initial Setup(lambda) -> IP``.
* Each **attribute authority** runs ``Authority Setup`` for the attributes it
  owns, keeping the per-attribute secrets ``t_x`` and publishing ``T1_x``.
* **Key Generation** for a participant (by ``GID``) is split: the coordinator
  builds the identity-bound core ``(K, L)`` and each authority contributes
  ``K_x = L^{t_x}`` for its attributes -- so no authority learns the user's
  ``t`` and the coordinator never learns any ``t_x``.

This is the interface analogue of OpenABE's ``oabe_setup / oabe_keygen /
oabe_enc / oabe_dec`` used in the paper's Section VI-A.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Sequence

from ehr.abe import cpabe, dem


@dataclass
class AbeAuthority:
    """An attribute authority owning a set of attributes and their secrets."""

    name: str
    _secrets: Dict[str, int] = field(default_factory=dict)   # attr -> t_x

    # --- Authority Setup(IP, AT_i) -> SIK_i, VK_i (per attribute) ----------
    def register_attribute(self, attribute: str) -> object:
        """Create a fresh secret for ``attribute`` and return its public key."""
        if attribute not in self._secrets:
            self._secrets[attribute] = cpabe.make_attribute_secret()
        return cpabe.attribute_public_g1(self._secrets[attribute])

    def owns(self, attribute: str) -> bool:
        return attribute in self._secrets

    def public_keys(self) -> Dict[str, object]:
        return {a: cpabe.attribute_public_g1(t) for a, t in self._secrets.items()}

    # --- Extract contribution: K_x = L^{t_x} ------------------------------
    def issue_attribute_key(self, attribute: str, L: object) -> object:
        return cpabe.issue_attribute_key(self._secrets[attribute], L)


@dataclass
class EncryptedEHR:
    """A full MA-ABE ciphertext: CP-ABE-wrapped key + DEM-encrypted payload."""

    policy: str
    kem: cpabe.Ciphertext          # CP-ABE ciphertext over the GT message key
    dem: dem.DemBlob               # symmetric ciphertext of the EHR bytes


class MultiAuthorityABE:
    """Coordinator that owns the global params and the registry of authorities."""

    name = "python"

    def __init__(self):
        self.gp, self._syssec = cpabe.system_setup()
        self.authorities: Dict[str, AbeAuthority] = {}
        self._registry: Dict[str, AbeAuthority] = {}   # attribute -> authority

    # --- setup -------------------------------------------------------------
    def add_authority(self, name: str, attributes: Sequence[str]) -> AbeAuthority:
        auth = self.authorities.get(name) or AbeAuthority(name=name)
        self.authorities[name] = auth
        for attr in attributes:
            auth.register_attribute(attr)
            self._registry[attr] = auth
        return auth

    def public_key_map(self) -> Dict[str, object]:
        """Aggregate ``T1_x`` for every registered attribute (used by encrypt)."""
        t1: Dict[str, object] = {}
        for auth in self.authorities.values():
            t1.update(auth.public_keys())
        return t1

    # --- key generation ----------------------------------------------------
    def keygen(self, gid: str, attributes: Sequence[str]) -> cpabe.UserKey:
        for attr in attributes:
            if attr not in self._registry:
                raise KeyError(f"attribute {attr!r} is not managed by any authority")
        t, K, L = cpabe.issue_user_core(self._syssec, self.gp, gid)
        Kx = {attr: self._registry[attr].issue_attribute_key(attr, L)
              for attr in attributes}
        del t  # coordinator discards per-user t immediately
        return cpabe.UserKey(gid=gid, attributes=list(attributes), K=K, L=L, Kx=Kx)

    # --- encrypt / decrypt (KEM/DEM hybrid) --------------------------------
    def encrypt(self, policy: str, plaintext: bytes) -> EncryptedEHR:
        kappa, _ = cpabe.random_message_key()
        kem = cpabe.encrypt_key(self.gp, policy, self.public_key_map(), kappa)
        dem_key = cpabe.derive_dem_key(kappa)
        blob = dem.dem_encrypt(dem_key, plaintext)
        return EncryptedEHR(policy=policy, kem=kem, dem=blob)

    def decrypt(self, enc: EncryptedEHR, user_key: cpabe.UserKey):
        """Return the EHR plaintext, or ``None`` if the user is unauthorized."""
        kappa = cpabe.decrypt_key(enc.kem, user_key)
        if kappa is None:
            return None
        dem_key = cpabe.derive_dem_key(kappa)
        try:
            return dem.dem_decrypt(dem_key, enc.dem)
        except ValueError:
            return None
