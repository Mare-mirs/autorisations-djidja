"""QR code de vérification, signé (ECDSA P-256), sans serveur.

Le QR contient : <page de vérification>#<données>.<signature>.
La partie après « # » n'est pas envoyée au serveur. Le téléphone du demandeur
n'y figure pas. Les clés privées restent sur l'appareil : jamais dans Git ni l'APK.
Chaque appareil signe avec sa propre clé ; le responsable valide l'appareil
(voir appareils.py), et la page ne connaît que la clé principale.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import secrets
from pathlib import Path

import segno

from autorisations import config
from autorisations.modeles import CLE_DATE

# Page de vérification (GitHub Pages, dépôt public verification-djidja).
URL_VERIFICATION = "https://mare-mirs.github.io/verification-djidja/"

# Courbe NIST P-256
_P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
_N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
_G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
      0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)


def _ajouter(a, b):
    if a is None:
        return b
    if b is None:
        return a
    if a[0] == b[0]:
        if (a[1] + b[1]) % _P == 0:
            return None
        pente = (3 * a[0] * a[0] - 3) * pow(2 * a[1], -1, _P)
    else:
        pente = (b[1] - a[1]) * pow(b[0] - a[0], -1, _P)
    x = (pente * pente - a[0] - b[0]) % _P
    return x, (pente * (a[0] - x) - a[1]) % _P


def _multiplier(k, point):
    resultat = None
    while k:
        if k & 1:
            resultat = _ajouter(resultat, point)
        point = _ajouter(point, point)
        k >>= 1
    return resultat


def _b64(octets: bytes) -> str:
    return base64.urlsafe_b64encode(octets).decode().rstrip("=")


def dossier_cles() -> Path:
    return config.dossier_sorties().parent


def ecrire_secret(chemin: Path, texte: str) -> None:
    """Écrit un fichier privé (lisible par l'application seule), de façon atomique."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    temporaire = chemin.with_name(chemin.name + ".tmp.secret")
    descripteur = os.open(temporaire, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descripteur, "w") as f:
        f.write(texte)
    os.replace(temporaire, chemin)


def nouvelle_cle() -> int:
    return secrets.randbelow(_N - 1) + 1


def fichier_cle() -> Path:
    return dossier_cles() / "cle_qr_privee.secret"


def cle_privee() -> int:
    """Lit la clé de l'appareil, ou la crée au premier usage."""
    chemin = fichier_cle()
    if chemin.is_file():
        return int(chemin.read_text().strip(), 16)
    d = nouvelle_cle()
    ecrire_secret(chemin, f"{d:064x}")
    return d


def publique(d: int) -> str:
    x, y = _multiplier(d, _G)
    return _b64(b"\x04" + x.to_bytes(32, "big") + y.to_bytes(32, "big"))


def cle_publique() -> str:
    """Clé publique de cet appareil."""
    return publique(cle_privee())


def signer(message: bytes, d: int | None = None) -> bytes:
    d = cle_privee() if d is None else d
    z = int.from_bytes(hashlib.sha256(message).digest(), "big")
    while True:
        k = nouvelle_cle()
        r = _multiplier(k, _G)[0] % _N
        s = pow(k, -1, _N) * (z + r * d) % _N
        if r and s:
            return r.to_bytes(32, "big") + s.to_bytes(32, "big")


def adresse(partie) -> str:
    """Adresse signée d'une autorisation prête à imprimer."""
    evenement = partie.valeurs.get(CLE_DATE[partie.cle])
    donnees = {
        "t": partie.titre,
        "n": partie.numero,
        "b": partie.contexte["nom_complet"],
        "e": evenement.strftime("%d/%m/%Y") if evenement else "",
        "s": partie.valeurs["date_signature"].strftime("%d/%m/%Y"),
    }
    if "defunt_nom" in partie.contexte:
        donnees["d"] = partie.contexte["defunt_nom"]
    charge = _b64(json.dumps(donnees, ensure_ascii=False, separators=(",", ":")).encode())
    from autorisations import appareils  # import tardif : évite une boucle d'imports

    morceaux = [charge, _b64(signer(charge.encode())), cle_publique()]
    certificat = appareils.certificat()
    if certificat:
        morceaux.append(certificat)
    return f"{URL_VERIFICATION}#{'.'.join(morceaux)}"


def image(partie) -> io.BytesIO:
    tampon = io.BytesIO()
    segno.make(adresse(partie), error="m", micro=False).save(tampon, kind="png", scale=8, border=4)
    tampon.seek(0)
    return tampon
