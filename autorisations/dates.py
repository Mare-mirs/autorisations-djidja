"""Lecture et écriture des dates, en français."""
from __future__ import annotations

import datetime as dt
import re

JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre")

_AVEC_SEPARATEURS = re.compile(r"^(\d{1,2})\s*[/\-. ]\s*(\d{1,2})\s*[/\-. ]\s*(\d{4})$")
_HUIT_CHIFFRES = re.compile(r"^(\d{2})(\d{2})(\d{4})$")


def lire_date(brut: str) -> dt.date:
    """Lit une date JJ/MM/AAAA.

    Le séparateur peut être `/`, `-`, `.` ou une espace ; il peut aussi manquer
    (`JJMMAAAA`). Lève ValueError si l'écriture ou la date est incorrecte.
    """
    texte = " ".join((brut or "").split())
    m = _AVEC_SEPARATEURS.fullmatch(texte) or _HUIT_CHIFFRES.fullmatch(texte)
    if not m:
        raise ValueError("date attendue au format JJ/MM/AAAA")
    jour, mois, annee = map(int, m.groups())
    if not 1900 <= annee <= 2199:
        raise ValueError("année improbable : vérifiez les 4 chiffres de l'année")
    try:
        return dt.date(annee, mois, jour)
    except ValueError:
        raise ValueError("cette date n'existe pas") from None


def date_courte(d: dt.date) -> str:
    """« 24/12/2026 »."""
    return d.strftime("%d/%m/%Y")


def date_longue(d: dt.date, avec_jour: bool) -> str:
    """« 1er janvier 2027 » ou « mercredi 24 décembre 2026 »."""
    jour = "1er" if d.day == 1 else str(d.day)
    texte = f"{jour} {MOIS[d.month - 1]} {d.year}"
    return f"{JOURS[d.weekday()]} {texte}" if avec_jour else texte
