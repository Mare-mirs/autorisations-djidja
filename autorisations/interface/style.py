"""Palette et couleurs de l'application.

Une seule source de vérité : les widgets et les écrans cherchent leurs
couleurs ici (plus de valeurs hexadécimales dispersées dans le code).
"""
from __future__ import annotations

from kivy.utils import get_color_from_hex as _hex

# Couleurs de la mairie et du drapeau béninois
VERT_FONCE = _hex("#0B7A4B")        # accent principal
VERT_DRAPEAU = _hex("#008751")
OR = _hex("#FCD116")
ROUGE_DRAPEAU = _hex("#E8112D")

# Interface
FOND = _hex("#F4F0E6")              # ivoire
ENCRE = _hex("#1C1917")             # texte principal
GRIS = _hex("#78716C")              # texte secondaire
GRIS_CLAIR = _hex("#A8A29E")
BORDURE = _hex("#D6CFC0")
CREUX = _hex("#F6F1E7")             # fond des zones de saisie
ERREUR = _hex("#DC2626")
ALERTE_FOND = _hex("#FFF7ED")
ALERTE_BORD = _hex("#FB923C")
ALERTE_TITRE = _hex("#C2410C")
ALERTE_TEXTE = _hex("#7C2D12")
SUCCESS = _hex("#0F766E")
INFO = _hex("#0F766E")


def sombre(c, k=0.68) -> list:
    """Assombrit une couleur (la tranche des éléments en relief)."""
    return [c[0] * k, c[1] * k, c[2] * k, 1]


def clair(c, k=0.85) -> list:
    """Mélange une couleur avec du blanc (k=1 -> blanc)."""
    return [c[0] + (1 - c[0]) * k, c[1] + (1 - c[1]) * k, c[2] + (1 - c[2]) * k, 1]
