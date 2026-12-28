"""Sauvegarde et restauration des données : documents, enregistrements, noms appris."""
from __future__ import annotations

import datetime as dt
import json
import zipfile
from pathlib import Path

from autorisations import __version__, config
from autorisations.noms_benin import donnees_apprises, fusionner

MANIFESTE = "manifeste.json"
NOMS_APPRIS = "noms_appris.json"


def sauvegarder(dossier_sorties: Path, destination: Path | None = None) -> Path:
    """Archive `.zip` des documents, de leurs enregistrements et des noms appris."""
    dossier_destination = Path(destination) if destination else config.dossier_sauvegardes()
    dossier_destination.mkdir(parents=True, exist_ok=True)
    chemin = dossier_destination / f"Sauvegarde_Djidja_{dt.datetime.now():%Y-%m-%d_%H%M%S}.zip"
    documents = sorted(p for p in Path(dossier_sorties).glob("*")
                       if p.is_file() and p.suffix.lower() in (".docx", ".json"))
    with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED) as z:
        for p in documents:
            z.write(p, f"documents/{p.name}")
        z.writestr(NOMS_APPRIS, json.dumps(donnees_apprises(), ensure_ascii=False))
        z.writestr(MANIFESTE, json.dumps({
            "application": __version__,
            "cree_le": dt.datetime.now().isoformat(timespec="seconds"),
            "documents": len(documents),
        }, ensure_ascii=False, indent=2))
    return chemin


def restaurer(chemin: Path, dossier_sorties: Path) -> tuple[int, int]:
    """Restaure une archive : documents (sans écraser l'existant) et noms appris.

    Renvoie (fichiers de document ajoutés, noms ajoutés).
    """
    dossier_sorties = Path(dossier_sorties)
    dossier_sorties.mkdir(parents=True, exist_ok=True)
    documents = noms = 0
    with zipfile.ZipFile(chemin) as z:
        for info in z.infolist():
            # Seul le nom du fichier est repris : un chemin malveillant dans
            # l'archive ne peut rien écrire hors du dossier des documents.
            nom = Path(info.filename).name
            if info.filename.startswith("documents/") and nom and Path(nom).suffix.lower() in (".docx", ".json"):
                cible = dossier_sorties / nom
                if not cible.exists():
                    cible.write_bytes(z.read(info))
                    documents += 1
            elif info.filename == NOMS_APPRIS:
                try:
                    noms = fusionner(json.loads(z.read(info).decode("utf-8")))
                except ValueError:
                    noms = 0
    return documents, noms
