from __future__ import annotations

"""Stockage des documents et métadonnées (JSON).

Permet de rouvrir un document généré pour pré-remplir le formulaire sans ressaisir.
"""
import json
import shutil
from pathlib import Path

from config import DOSSIER_SORTIES, PLATFORM


def meta_path(docx: Path) -> Path:
    return Path(docx).with_suffix(".json")


def sauvegarder_meta(docx: Path, data: dict) -> Path:
    meta = meta_path(docx)
    meta.parent.mkdir(parents=True, exist_ok=True)
    meta.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def charger_meta(chemin: Path) -> dict:
    p = Path(chemin)
    if p.suffix.lower() == ".docx":
        p = meta_path(p)
    elif p.suffix.lower() == ".pdf":
        p = p.with_suffix(".json")
    elif p.suffix.lower() != ".json":
        candidat = p.with_suffix(".json")
        if candidat.exists():
            p = candidat
    if not p.exists():
        raise FileNotFoundError(
            "Aucun enregistrement trouvé pour ce fichier.\n"
            f"Fichier attendu : {p.name}\n"
            "Astuce : les fichiers générés avant cette mise à jour n'ont pas d'enregistrement."
        )
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Format d'enregistrement invalide.")
    return data


def lister_enregistrements(dossier: Path | None = None, limite: int = 50) -> list[dict]:
    d = Path(dossier) if dossier else DOSSIER_SORTIES
    d.mkdir(parents=True, exist_ok=True)
    items: list[dict] = []
    for p in sorted(d.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            data = charger_meta(p)
        except Exception:
            continue
        data["_meta_path"] = str(p)
        data["_docx_path"] = str(p.with_suffix(".docx"))
        data["_mtime"] = p.stat().st_mtime
        items.append(data)
        if len(items) >= limite:
            break
    return items


def copier_vers_telechargements(chemin: Path) -> Path | None:
    """Fallback Android: copie vers Download pour accès utilisateur.
    Peut échouer selon version/permissions; on ne lève pas d'erreur bloquante.
    """
    if PLATFORM != "android":
        return None
    try:
        shared = Path("/storage/emulated/0/Download/AutorisationsMairieDjidja")
        shared.mkdir(parents=True, exist_ok=True)
        dest = shared / Path(chemin).name
        shutil.copy2(chemin, dest)
        return dest
    except Exception:
        return None
