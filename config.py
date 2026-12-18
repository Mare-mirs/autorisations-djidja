from __future__ import annotations

"""Chemins et détection de plateforme (Android / desktop).

Centralise les emplacements pour éviter de dupliquer la logique dans le moteur/UI.
"""
import sys
from pathlib import Path


def detect_platform() -> str:
    """Retourne la plateforme: 'android', 'win', 'linux', 'macosx', etc."""
    try:
        from kivy.utils import platform as kivy_platform  # type: ignore
        return str(kivy_platform)
    except Exception:
        return sys.platform


PLATFORM = detect_platform()


def racine_app() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    # Kivy/Buildozer: dossier de l'app = dossier du main.py / module
    return Path(__file__).resolve().parent


RACINE = racine_app()
_MEIPASS = Path(getattr(sys, "_MEIPASS", RACINE))


def trouver_ressource(nom: str) -> Path:
    """Trouve une ressource embarquée (PyInstaller) ou locale."""
    candidats = [
        _MEIPASS / "ressources" / nom,
        RACINE / "ressources" / nom,
        RACINE / nom,
        Path(__file__).resolve().parent / "ressources" / nom,
    ]
    for chemin in candidats:
        if chemin.exists():
            return chemin
    return candidats[-1]


def dossier_sorties_defaut() -> Path:
    """Dossier de sortie par défaut.

    Android: stockage privé de l'app (fiable, pas de permission runtime).
    Desktop: dossier `sorties` à côté de l'application.
    """
    if PLATFORM == "android":
        try:
            from android.storage import app_storage_path  # type: ignore
            base = Path(app_storage_path())
            return base / "sorties"
        except Exception:
            return RACINE / "sorties"
    return RACINE / "sorties"


ENTETE = trouver_ressource("entete.docx")
DOSSIER_SORTIES = dossier_sorties_defaut()
# Android: le dossier de l'app est en lecture seule, le journal va dans le stockage privé.
LOG_FICHIER = (DOSSIER_SORTIES / "erreur.log") if PLATFORM == "android" else (RACINE / "erreur.log")
