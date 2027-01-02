"""Validation des appareils par le téléphone responsable, sans serveur.

Le responsable garde la clé principale. Un autre appareil lui envoie sa clé
publique (« demande ») ; le responsable la signe (« validation »). La page de
vérification ne connaît que la clé principale publique. Aucune clé privée n'est
transmise, sauf la copie de secours, chiffrée par un code.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from pathlib import Path

from autorisations import config, qr

ITERATIONS = 300_000
LONGUEUR_CODE = 10


class ErreurAppareil(Exception):
    """Message à montrer tel quel à l'utilisateur."""


def _principale() -> Path:
    return qr.dossier_cles() / "cle_principale.secret"


def _certificat() -> Path:
    return qr.dossier_cles() / "certificat_qr.secret"


def _sortie(nom: str, *lignes: str) -> Path:
    dossier = config.dossier_sorties()
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / nom
    chemin.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    return chemin


def code_appareil(cle: str) -> str:
    """Code court, à comparer de vive voix avant de valider."""
    x = hashlib.sha256(cle.encode()).hexdigest()[:8].upper()
    return f"{x[:4]}-{x[4:]}"


def mon_code() -> str:
    return code_appareil(qr.cle_publique())


def est_responsable() -> bool:
    return _principale().is_file()


def certificat() -> str:
    """Signature de cet appareil par le responsable, ou chaîne vide."""
    chemin = _certificat()
    return chemin.read_text().strip() if chemin.is_file() else ""


def _cle_principale() -> int:
    if not est_responsable():
        raise ErreurAppareil("Seul le téléphone responsable peut faire cela.")
    return int(_principale().read_text().strip(), 16)


def _certifier(cle: str) -> str:
    return qr._b64(qr.signer(f"appareil:{cle}".encode(), _cle_principale()))


def devenir_responsable() -> None:
    """Crée la clé principale (jamais écrasée) et valide cet appareil."""
    if not est_responsable():
        qr.ecrire_secret(_principale(), f"{qr.nouvelle_cle():064x}")
    qr.ecrire_secret(_certificat(), _certifier(qr.cle_publique()))


def publier_cle_principale() -> Path:
    return _sortie("cle_principale_qr.txt", qr.publique(_cle_principale()))


def creer_demande() -> Path:
    return _sortie("demande_appareil.txt", "DJIDJA-DEMANDE", qr.cle_publique())


def valider(cle: str) -> Path:
    """Crée le fichier de validation à renvoyer à l'appareil demandeur."""
    return _sortie("validation_appareil.txt", "DJIDJA-VALIDATION", cle, _certifier(cle))


def lire_fichier(chemin: Path) -> tuple[str, list[str]]:
    """Reconnaît un fichier reçu : ('demande' | 'validation' | 'secours', lignes)."""
    try:
        if chemin.stat().st_size > 2000:
            raise ErreurAppareil("Ce n'est pas un fichier d'appareil.")
        lignes = chemin.read_text(encoding="utf-8").split()
    except (OSError, UnicodeDecodeError) as e:
        raise ErreurAppareil("Fichier illisible.") from e
    formats = {"DJIDJA-DEMANDE": ("demande", 1), "DJIDJA-VALIDATION": ("validation", 2),
               "DJIDJA-SECOURS": ("secours", 3)}
    if not lignes or lignes[0] not in formats or len(lignes) != formats[lignes[0]][1] + 1:
        raise ErreurAppareil("Ce n'est pas un fichier d'appareil.")
    genre = formats[lignes[0]][0]
    if genre != "secours" and not (len(lignes[1]) == 87 and lignes[1].startswith("B")):
        raise ErreurAppareil("Clé d'appareil incorrecte.")
    return genre, lignes[1:]


def importer_validation(cle: str, signature: str) -> None:
    if cle != qr.cle_publique():
        raise ErreurAppareil("Cette validation est destinée à un autre appareil.")
    if len(signature) != 86:
        raise ErreurAppareil("Validation incorrecte.")
    qr.ecrire_secret(_certificat(), signature)


def _masque(code: str, sel: bytes) -> tuple[bytes, bytes]:
    bloc = hashlib.pbkdf2_hmac("sha256", code.encode(), sel, ITERATIONS, dklen=64)
    return bloc[:32], bloc[32:]


def creer_secours(code: str) -> Path:
    if len(code) < LONGUEUR_CODE or not code.isdigit():
        raise ErreurAppareil(f"Au moins {LONGUEUR_CODE} chiffres.")
    secret = _cle_principale().to_bytes(32, "big")
    sel = secrets.token_bytes(16)
    flux, cle_mac = _masque(code, sel)
    chiffre = bytes(a ^ b for a, b in zip(secret, flux))
    controle = hmac.new(cle_mac, sel + chiffre, hashlib.sha256).hexdigest()
    return _sortie("SECOURS_cle_principale.txt", "DJIDJA-SECOURS", sel.hex(), chiffre.hex(), controle)


def restaurer_secours(lignes: list[str], code: str) -> None:
    if est_responsable():
        raise ErreurAppareil("Cet appareil est déjà responsable.")
    try:
        sel, chiffre = bytes.fromhex(lignes[0]), bytes.fromhex(lignes[1])
    except ValueError as e:
        raise ErreurAppareil("Copie de secours abîmée.") from e
    flux, cle_mac = _masque(code, sel)
    controle = hmac.new(cle_mac, sel + chiffre, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(controle.encode(), lignes[2].encode()):
        raise ErreurAppareil("Code incorrect.")
    qr.ecrire_secret(_principale(), f"{int.from_bytes(bytes(a ^ b for a, b in zip(chiffre, flux)), 'big'):064x}")
    devenir_responsable()
