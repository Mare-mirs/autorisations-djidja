import base64

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils

from autorisations import qr


def test_signature_verifiable(tmp_path, monkeypatch):
    monkeypatch.setenv("AUTORISATIONS_SORTIES", str(tmp_path / "sorties"))
    sig = qr.signer(b"essai")
    brut = qr.cle_publique()
    cle = ec.EllipticCurvePublicKey.from_encoded_point(
        ec.SECP256R1(), base64.urlsafe_b64decode(brut + "=" * (-len(brut) % 4)))
    der = utils.encode_dss_signature(int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big"))
    cle.verify(der, b"essai", ec.ECDSA(hashes.SHA256()))
