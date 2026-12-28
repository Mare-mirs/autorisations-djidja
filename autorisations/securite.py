"""Code de verrouillage de l'application.

Le code n'est jamais stocké : seulement une empreinte lente à calculer, avec un
sel aléatoire. Le format d'avant la version 0.3 (empreinte SHA-256 fixe) est
encore accepté à l'ouverture, puis remplacé dès que le code est vérifié.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets

ALGO = "pbkdf2_sha256"
ITERATIONS = 120_000
TENTATIVES_AVANT_ATTENTE = 5
ATTENTE_SECONDES = 30


def hacher_code(code: str) -> dict:
    """Ce qu'il faut conserver pour un code (à enregistrer dans les préférences)."""
    sel = secrets.token_bytes(16)
    return {
        "algo": ALGO,
        "sel": sel.hex(),
        "iterations": ITERATIONS,
        "empreinte": hashlib.pbkdf2_hmac("sha256", code.encode("utf-8"), sel, ITERATIONS).hex(),
    }


def est_ancien_format(enregistrement) -> bool:
    """True pour un code enregistré par une version antérieure à la 0.3."""
    return isinstance(enregistrement, dict) and "algo" not in enregistrement


def verifier_code(code: str, enregistrement) -> bool:
    """True si `code` ouvre l'enregistrement d'empreinte donné."""
    if not isinstance(enregistrement, dict) or not code:
        return False
    try:
        sel = bytes.fromhex(enregistrement["sel"])
        attendue = bytes.fromhex(enregistrement["empreinte"])
        iterations = int(enregistrement["iterations"])
        if enregistrement.get("algo") != ALGO or iterations < 1000:
            raise ValueError("format inconnu")
    except (KeyError, TypeError, ValueError):
        return _verifier_ancien(code, enregistrement)
    obtenu = hashlib.pbkdf2_hmac("sha256", code.encode("utf-8"), sel, iterations)
    return hmac.compare_digest(obtenu, attendue)


def _verifier_ancien(code: str, enregistrement) -> bool:
    empreinte = hashlib.sha256(("djidja:" + code).encode("utf-8")).hexdigest()
    return hmac.compare_digest(empreinte, str(enregistrement.get("hash", "")))


def attente(tentatives_ratees: int) -> int:
    """Secondes d'attente imposées après des codes incorrects (0 si aucune).

    L'attente augmente par paliers de cinq tentatives.
    """
    if tentatives_ratees < TENTATIVES_AVANT_ATTENTE:
        return 0
    paliers = 1 + (tentatives_ratees - TENTATIVES_AVANT_ATTENTE) // TENTATIVES_AVANT_ATTENTE
    return ATTENTE_SECONDES * paliers
