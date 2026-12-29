"""Icônes de l'interface.

L'application embarque une police Material Design Icons réduite aux seuls
dessins utilisés (assets/fonts/materiel-icones.ttf, ~4 Ko). Pour ajouter une
icône : ajouter son nom à `scripts/creer_police_icones.py`, relancer le script,
puis compléter `CODES` ci-dessous avec la valeur affichée.
"""
from __future__ import annotations

from kivy.core.text import LabelBase
from kivy.metrics import dp
from kivy.properties import ColorProperty, StringProperty
from kivy.uix.label import Label

from autorisations import config

POLICE = "MaterielIcones"

CODES = {
    'coffin': 0xf0b7f,
    'grave-stone': 0xf0ba2,
    'party-popper': 0xf1056,
    'layers-triple': 0xf0f58,
    'calendar-month': 0xf0e17,
    'counter': 0xf0199,
    'menu-down': 0xf035d,
    'close': 0xf0156,
    'check-bold': 0xf0e1e,
    'pencil': 0xf03eb,
    'content-copy': 0xf018f,
    'share-variant': 0xf0497,
    'broom': 0xf00e2,
    'refresh': 0xf0450,
    'folder-open': 0xf0770,
    'content-save': 0xf0193,
    'backup-restore': 0xf006f,
    'lock': 0xf033e,
    'lock-open': 0xf033f,
    'book-open-variant': 0xf14f7,
    'magnify': 0xf0349,
    'delete-outline': 0xf09e7,
    'eye-outline': 0xf06d0,
    'file-document-outline': 0xf09ee,
    'phone': 0xf03f2,
    'alert': 0xf0026,
    'information-outline': 0xf02fd,
    'chevron-left': 0xf0141,
    'chevron-right': 0xf0142,
}

_enregistree = False


def enregistrer_police() -> None:
    """Déclare la police d'icônes auprès de Kivy (à faire une seule fois)."""
    global _enregistree
    if _enregistree:
        return
    LabelBase.register(name=POLICE, fn_regular=str(config.ressource("fonts/materiel-icones.ttf")))
    _enregistree = True


class Icone(Label):
    """Un pictogramme Material Design (s'utilise comme un Label)."""

    nom = StringProperty("information-outline")
    couleur = ColorProperty([1, 1, 1, 1])

    def __init__(self, nom="information-outline", taille=24, couleur=(1, 1, 1, 1), **kw):
        enregistrer_police()
        kw.setdefault("halign", "center")
        kw.setdefault("valign", "middle")
        kw.setdefault("font_name", POLICE)
        kw.setdefault("font_size", dp(taille))
        super().__init__(nom=nom, couleur=couleur, **kw)
        self.bind(nom=self._maj, couleur=self._maj, font_size=self._maj)
        self._maj()

    def _maj(self, *_):
        code = CODES.get(self.nom)
        self.text = chr(code) if code else ""
        self.color = self.couleur


def icone(nom, taille=24, couleur=(1, 1, 1, 1)) -> Icone:
    """Raccourci de construction."""
    return Icone(nom=nom, taille=taille, couleur=couleur)
