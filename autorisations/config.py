"""Chemins de l'application et détection de la plateforme.

Tout ce qui lit ou écrit un fichier passe par ici : ressources embarquées
(modèle Word, images), documents produits, sauvegardes et journal. Aucun autre
module ne construit de chemin tout seul.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Dossier de main.py : racine du projet sur un ordinateur, racine de
# l'application dans l'APK.
RACINE = Path(__file__).resolve().parent.parent
DOSSIER_RESSOURCES = RACINE / "ressources"
DOSSIER_IMAGES = RACINE / "assets"


def detecter_plateforme() -> str:
    """Plateforme de Kivy ('android', 'win', 'linux'…) ou, sans Kivy, celle de Python."""
    try:
        from kivy.utils import platform as plateforme_kivy  # type: ignore
        return str(plateforme_kivy)
    except Exception:
        return sys.platform


PLATFORM = detecter_plateforme()
EST_ANDROID = PLATFORM == "android"


def ressource(nom: str) -> Path:
    """Chemin d'une ressource embarquée (`ressources/` puis `assets/`).

    Si le fichier manque, renvoie l'emplacement attendu : c'est à l'appelant
    d'afficher une erreur claire.
    """
    for dossier in (DOSSIER_RESSOURCES, DOSSIER_IMAGES):
        chemin = dossier / nom
        if chemin.is_file():
            return chemin
    return DOSSIER_RESSOURCES / nom


def _stockage_prive_android() -> Path | None:
    """Stockage privé de l'application sous Android, ou None s'il est indisponible."""
    try:
        from android.storage import app_storage_path  # type: ignore
        return Path(app_storage_path())
    except Exception:
        return None


_sorties_forcees: Path | None = None


def dossier_sorties() -> Path:
    """Documents générés et leurs enregistrements `.json`.

    La variable d'environnement `AUTORISATIONS_SORTIES` les place ailleurs :
    les tests l'utilisent pour ne rien écrire dans le projet.
    """
    if _sorties_forcees is not None:
        return _sorties_forcees
    if os.environ.get("AUTORISATIONS_SORTIES"):
        return Path(os.environ["AUTORISATIONS_SORTIES"])
    if EST_ANDROID:
        prive = _stockage_prive_android()
        if prive is not None:
            return prive / "sorties"
    return RACINE / "sorties"


def dossier_sauvegardes() -> Path:
    """Archives `.zip` créées par « Sauvegarder mes données »."""
    if EST_ANDROID:
        return dossier_sorties().parent / "sauvegardes"
    return RACINE / "sauvegardes"


def fichier_journal() -> Path:
    """Journal des erreurs (`erreur.log`), à côté des documents."""
    if EST_ANDROID:
        return dossier_sorties() / "erreur.log"
    return dossier_sorties().parent / "erreur.log"


def forcer_dossier_sorties(chemin: Path | None) -> None:
    """Impose le dossier des documents (les tests écrivent ainsi hors du dossier réel)."""
    global _sorties_forcees
    _sorties_forcees = Path(chemin) if chemin is not None else None
