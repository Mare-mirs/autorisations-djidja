"""Documents générés et enregistrements `.json`.

Chaque document `.docx` est accompagné d'un `.json` qui mémorise la saisie :
c'est lui qui permet de rouvrir un document pour le corriger sans ressaisir.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from autorisations import config
from autorisations.dates import date_courte
from autorisations.noms_benin import mettre_en_forme


def chemin_meta(docx: Path) -> Path:
    """Enregistrement qui accompagne un document."""
    return Path(docx).with_suffix(".json")


def sauvegarder_meta(docx: Path, donnees: dict) -> Path:
    chemin = chemin_meta(docx)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(donnees, ensure_ascii=False, indent=2), encoding="utf-8")
    return chemin


def est_valide(donnees) -> bool:
    """True si `donnees` a la forme d'un enregistrement de l'application."""
    return (isinstance(donnees, dict) and isinstance(donnees.get("type"), str)
            and isinstance(donnees.get("saisie"), dict))


def charger_meta(chemin: Path | str) -> dict:
    """Lit un enregistrement ; accepte aussi le chemin du `.docx` associé.

    Lève FileNotFoundError s'il n'existe pas, ValueError s'il est illisible
    ou n'est pas un enregistrement de l'application.
    """
    p = Path(chemin)
    if p.suffix.lower() != ".json":
        p = p.with_suffix(".json")
    if not p.is_file():
        raise FileNotFoundError(
            "Aucun enregistrement trouvé pour ce fichier.\n"
            "Astuce : les documents générés avant une mise à jour n'ont pas "
            "d'enregistrement ; il faut alors ressaisir le formulaire."
        )
    try:
        donnees = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ValueError(f"Enregistrement illisible ({p.name}).") from None
    if not est_valide(donnees):
        raise ValueError("Ce fichier n'est pas un enregistrement de l'application.")
    return donnees


def lister_enregistrements(dossier: Path | None = None, limite: int = 50) -> list[dict]:
    """Enregistrements d'un dossier, du plus récent au plus ancien.

    Chacun reçoit trois clés techniques : `_meta_path`, `_docx_path` et `_mtime`.
    Les fichiers illisibles sont ignorés.
    """
    d = Path(dossier) if dossier else config.dossier_sorties()
    try:
        chemins = sorted(d.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        return []
    items = []
    for p in chemins:
        try:
            donnees = charger_meta(p)
            donnees.update(_meta_path=str(p), _docx_path=str(p.with_suffix(".docx")),
                           _mtime=p.stat().st_mtime)
        except (OSError, ValueError):
            continue
        items.append(donnees)
        if len(items) >= limite:
            break
    return items


def resume(rec: dict) -> tuple[str, str]:
    """(qui, complément) affichés dans l'historique pour un enregistrement."""
    saisie = rec.get("saisie") or {}
    qui = (mettre_en_forme("nom", saisie.get("nom", "")) + " "
           + mettre_en_forme("prenoms", saisie.get("prenoms", ""))).strip()
    cree = str(rec.get("cree_le", ""))[:10]
    try:
        cree = date_courte(dt.date.fromisoformat(cree))
    except ValueError:
        pass
    return qui or "(sans nom)", f"{cree}  ·  {nom_document(rec)}"


def nom_document(rec: dict) -> str:
    return Path(str(rec.get("docx") or rec.get("_docx_path", ""))).name


def pour_duplication(saisie: dict) -> dict:
    """Copie utilisable pour un nouveau document : numéros vidés, signature = aujourd'hui."""
    s = {k: v for k, v in (saisie or {}).items() if not k.startswith("numero")}
    s["date_signature"] = date_courte(dt.date.today())
    return s
