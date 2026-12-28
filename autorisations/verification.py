"""Vérifications avant génération : alertes à afficher, doublons, numérotation."""
from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

from autorisations import config
from autorisations.dates import date_courte, lire_date
from autorisations.modeles import AUTORISATIONS, CLE_DATE
from autorisations.moteur import DocumentPret
from autorisations.noms_benin import normaliser
from autorisations.stockage import lister_enregistrements, nom_document

# Comment nommer la date de chaque autorisation dans une phrase
MENTION_DATE = {
    "retrait": "du retrait du corps",
    "inhumation": "de l'inhumation",
    "manifestation": "de la manifestation",
}
LIBELLE_DATE = {"retrait": "retrait du corps", "inhumation": "inhumation", "manifestation": "manifestation"}


def apercu(pret: DocumentPret, dossier: Path | None = None) -> tuple[list[dict], list[str]]:
    """(blocs à afficher, alertes) du document `pret`."""
    blocs = [{
        "titre": p.titre,
        "numero": p.numero or "(à écrire à la main)",
        "paragraphes": p.paragraphes,
        "date": p.date_signature,
        "signataire": p.signataire,
    } for p in pret.parties]
    return blocs, alertes(pret, dossier)


def alertes(pret: DocumentPret, dossier: Path | None = None) -> list[str]:
    """Points à vérifier avant de générer (jamais bloquants)."""
    res = []
    dates = {p.cle: p.valeurs.get(CLE_DATE[p.cle]) for p in pret.parties}
    signature = pret.parties[0].valeurs["date_signature"]
    retrait, inhumation = dates.get("retrait"), dates.get("inhumation")
    if isinstance(retrait, dt.date) and isinstance(inhumation, dt.date) and retrait > inhumation:
        res.append(f"Le retrait du corps ({date_courte(retrait)}) est après l'inhumation "
                   f"({date_courte(inhumation)}).")
    for cle in AUTORISATIONS:
        evenement = dates.get(cle)
        if isinstance(evenement, dt.date) and signature > evenement:
            res.append(f"La date de signature ({date_courte(signature)}) est postérieure à celle "
                       f"{MENTION_DATE[cle]} ({date_courte(evenement)}).")
    if abs((signature - dt.date.today()).days) > 30:
        res.append(f"La date de signature ({date_courte(signature)}) est éloignée de plus de "
                   "30 jours d'aujourd'hui.")
    try:
        res += doublons(pret, dossier)
    except OSError:
        pass    # dossier illisible : les doublons ne sont pas vérifiables, on continue
    return res


def _date_saisie(brut) -> dt.date | None:
    try:
        return lire_date(str(brut or ""))
    except ValueError:
        return None


def doublons(pret: DocumentPret, dossier: Path | None = None) -> list[str]:
    """Documents déjà générés pour la même personne et la même date d'événement."""
    nom = normaliser(pret.saisie.get("nom", ""))
    prenoms = normaliser(pret.saisie.get("prenoms", ""))
    if not nom:
        return []
    cherches = {p.cle: p.valeurs.get(CLE_DATE[p.cle]) for p in pret.parties}
    trouves = []
    for rec in lister_enregistrements(dossier or config.dossier_sorties(), limite=500):
        saisie = rec.get("saisie") or {}
        if normaliser(saisie.get("nom", "")) != nom or normaliser(saisie.get("prenoms", "")) != prenoms:
            continue
        deja = list(rec.get("inclure") or []) if rec.get("type") == "ensemble" else [rec.get("type")]
        for cle, date in cherches.items():
            meme_date = isinstance(date, dt.date) and _date_saisie(saisie.get(CLE_DATE[cle])) == date
            if cle in deja and meme_date:
                trouves.append(f"Un document « {LIBELLE_DATE[cle]} » existe déjà pour cette personne "
                               f"à cette date ({nom_document(rec)}).")
    return list(dict.fromkeys(trouves))


def prochain_numero(cle: str, annee: int | None = None, dossier: Path | None = None) -> int:
    """Numéro d'ordre à proposer : le plus grand déjà utilisé pour `cle` en `annee`, plus un.

    L'année retenue est celle de la date de signature de chaque document ;
    l'année de création sert de repli aux anciens enregistrements.
    """
    annee = annee or dt.date.today().year
    plus_grand = 0
    for rec in lister_enregistrements(dossier or config.dossier_sorties(), limite=2000):
        saisie = rec.get("saisie") or {}
        if rec.get("type") == cle:
            brut = saisie.get("numero", "")
        elif rec.get("type") == "ensemble" and cle in (rec.get("inclure") or []):
            brut = saisie.get(f"numero_{cle}", "")
        else:
            continue
        if _annee(rec, saisie) != annee:
            continue
        brut = str(brut).strip()
        if brut.isdigit():
            plus_grand = max(plus_grand, int(brut))
    return plus_grand + 1


def _annee(rec: dict, saisie: dict) -> int | None:
    signature = _date_saisie(saisie.get("date_signature", ""))
    if signature is not None:
        return signature.year
    m = re.match(r"^(\d{4})-", str(rec.get("cree_le", "")))
    return int(m.group(1)) if m else None
