"""Outils métier de l'interface : aperçu, alertes, numérotation, sauvegarde, code.

Aucune dépendance à Kivy : testable seul.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import zipfile
from pathlib import Path

import moteur
import noms_benin
from config import DOSSIER_SORTIES, PLATFORM, RACINE
from modeles import CLE_SIGNATAIRE, SIGNATAIRES, TYPES
from stockage import lister_enregistrements

CLE_DATE = {"retrait": "date_retrait", "inhumation": "date_inhumation", "manifestation": "date_manifestation"}
LIBELLE_DATE = {"retrait": "retrait du corps", "inhumation": "inhumation", "manifestation": "manifestation"}


def _fr(d: dt.date) -> str:
    return d.strftime("%d/%m/%Y")


def types_inclus(type_key: str, inclure) -> list:
    return [c for c in TYPES if c in (inclure or [])] if type_key == "ensemble" else [type_key]


def _n(s: str) -> str:
    return noms_benin.normaliser(s)


# --------------------------------------------------------------------------
# Aperçu + alertes
# --------------------------------------------------------------------------
def apercu(type_key: str, saisie: dict, inclure=None, dossier: Path | None = None):
    """Retourne (blocs, alertes). Lève moteur.ErreurSaisie si la saisie est invalide.

    bloc = {"titre", "numero", "paragraphes", "date", "signataire"}
    """
    blocs, dates, v_sig = [], {}, None
    cles = types_inclus(type_key, inclure)
    if not cles:
        raise moteur.ErreurSaisie("inclure", "Choisissez au moins une autorisation à générer.")
    for cle in cles:
        auto = TYPES[cle]
        s = moteur._saisie_pour(cle, saisie) if type_key == "ensemble" else saisie
        try:
            v = moteur.valider(auto, s)
        except moteur.ErreurSaisie as e:
            if type_key == "ensemble":
                cle_form = {"numero": f"numero_{cle}", "signataire": CLE_SIGNATAIRE[cle]}.get(e.cle, e.cle)
                raise moteur.ErreurSaisie(cle_form, str(e)) from None
            raise
        ctx = moteur._contexte(auto, v)
        paras = ["".join(t for t, _ in moteur._segments(m, ctx)) for m in auto.paragraphes]
        sig = SIGNATAIRES[v["signataire"]]
        blocs.append({
            "titre": auto.titre,
            "numero": v["numero"] or "(à écrire à la main)",
            "paragraphes": paras,
            "date": ctx["date_signature"],
            "signataire": " — ".join(list(sig.lignes) + [sig.nom]),
        })
        dates[cle] = v.get(CLE_DATE[cle])
        v_sig = v["date_signature"]
    return blocs, alertes(type_key, saisie, cles, dates, v_sig, dossier)


def alertes(type_key, saisie, cles, dates, date_sig, dossier=None) -> list:
    res = []
    r, i = dates.get("retrait"), dates.get("inhumation")
    if r and i and r > i:
        res.append(f"Le retrait du corps ({_fr(r)}) est après l'inhumation ({_fr(i)}).")
    for cle, d in dates.items():
        if d and date_sig and date_sig > d:
            res.append(f"La date de signature ({_fr(date_sig)}) est après la date de la {LIBELLE_DATE[cle]} ({_fr(d)}).")
    if date_sig and abs((date_sig - dt.date.today()).days) > 30:
        res.append(f"La date de signature ({_fr(date_sig)}) est éloignée d'aujourd'hui.")
    res += doublons(type_key, saisie, cles, dossier)
    return res


def doublons(type_key, saisie, cles, dossier=None) -> list:
    nom, pre = _n(saisie.get("nom", "")), _n(saisie.get("prenoms", ""))
    if not nom:
        return []
    trouves = []
    for rec in lister_enregistrements(dossier or DOSSIER_SORTIES, limite=500):
        s = rec.get("saisie") or {}
        if _n(s.get("nom", "")) != nom or _n(s.get("prenoms", "")) != pre:
            continue
        deja = [rec.get("type")] if rec.get("type") != "ensemble" else list(rec.get("inclure") or [])
        for cle in cles:
            champ = CLE_DATE[cle]
            if cle in deja and (s.get(champ) or "").strip() and (s.get(champ) or "").strip() == (saisie.get(champ) or "").strip():
                trouves.append(f"Un document « {LIBELLE_DATE[cle]} » existe déjà pour ce demandeur à cette date ({Path(rec['_docx_path']).name}).")
    return list(dict.fromkeys(trouves))


# --------------------------------------------------------------------------
# Numérotation automatique
# --------------------------------------------------------------------------
def prochain_numero(cle: str, annee: int | None = None, dossier: Path | None = None) -> int:
    """Dernier N° d'ordre numérique de l'année pour cette autorisation, + 1."""
    annee = annee or dt.date.today().year
    plus_grand = 0
    for rec in lister_enregistrements(dossier or DOSSIER_SORTIES, limite=1000):
        if not str(rec.get("cree_le", "")).startswith(str(annee)):
            continue
        s = rec.get("saisie") or {}
        if rec.get("type") == cle:
            brut = s.get("numero", "")
        elif rec.get("type") == "ensemble" and cle in (rec.get("inclure") or []):
            brut = s.get(f"numero_{cle}", "")
        else:
            continue
        brut = str(brut).strip()
        if re.fullmatch(r"\d{1,6}", brut):
            plus_grand = max(plus_grand, int(brut))
    return plus_grand + 1


# --------------------------------------------------------------------------
# Historique : présentation + duplication
# --------------------------------------------------------------------------
def resume(rec: dict) -> tuple[str, str]:
    s = rec.get("saisie") or {}
    qui = (noms_benin.mettre_en_forme("nom", s.get("nom", "")) + " "
           + noms_benin.mettre_en_forme("prenoms", s.get("prenoms", ""))).strip() or "(sans nom)"
    cree = str(rec.get("cree_le", ""))[:10]
    try:
        cree = _fr(dt.date.fromisoformat(cree))
    except ValueError:
        pass
    return qui, f"{cree}  ·  {Path(rec['_docx_path']).name}"


def pour_duplication(saisie: dict) -> dict:
    """Copie utilisable pour un nouveau document : N° vidés, signature = aujourd'hui."""
    s = {k: v for k, v in saisie.items() if not k.startswith("numero")}
    s["date_signature"] = _fr(dt.date.today())
    return s


# --------------------------------------------------------------------------
# Sauvegarde / restauration
# --------------------------------------------------------------------------
def dossier_sauvegardes() -> Path:
    if PLATFORM == "android":
        return Path("/storage/emulated/0/Download/AutorisationsMairieDjidja")
    return RACINE / "sauvegardes"


def sauvegarder(dossier_sorties: Path, destination: Path | None = None) -> Path:
    if PLATFORM == "android":
        try:
            from android.permissions import Permission, request_permissions  # type: ignore
            request_permissions([Permission.WRITE_EXTERNAL_STORAGE])
        except Exception:
            pass
    destination = Path(destination) if destination else dossier_sauvegardes()
    destination.mkdir(parents=True, exist_ok=True)
    chemin = destination / f"Sauvegarde_Djidja_{dt.datetime.now():%Y-%m-%d_%H%M}.zip"
    with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED) as z:
        for p in Path(dossier_sorties).glob("*"):
            if p.suffix.lower() in (".docx", ".json") and p.is_file():
                z.write(p, f"documents/{p.name}")
        z.writestr("noms_appris.json", json.dumps(noms_benin.donnees_apprises(), ensure_ascii=False))
    return chemin


def restaurer(chemin: Path, dossier_sorties: Path) -> tuple[int, int]:
    """Restaure documents (sans écraser l'existant) + noms. Retourne (documents, noms)."""
    dossier_sorties = Path(dossier_sorties)
    dossier_sorties.mkdir(parents=True, exist_ok=True)
    docs = noms = 0
    with zipfile.ZipFile(chemin) as z:
        for info in z.infolist():
            nom = Path(info.filename).name
            if info.filename.startswith("documents/") and nom and Path(nom).suffix.lower() in (".docx", ".json"):
                cible = dossier_sorties / nom
                if not cible.exists():
                    cible.write_bytes(z.read(info))
                    docs += 1
            elif info.filename == "noms_appris.json":
                noms = noms_benin.fusionner(json.loads(z.read(info).decode("utf-8")))
    return docs, noms


# --------------------------------------------------------------------------
# Code de verrouillage
# --------------------------------------------------------------------------
def hacher_code(code: str) -> str:
    return hashlib.sha256(("djidja:" + code).encode("utf-8")).hexdigest()
