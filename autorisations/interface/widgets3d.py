"""Widgets au style « relief » : boutons 3D, puces, champs de saisie.

Principe : chaque élément en relief dessine une ombre, une tranche foncée
(le bord, sous l'élément) et une face claire. Au toucher, la face s'enfonce.
La tranche et l'ombre sont dessinées SOUS le widget : prévoir un espacement
d'au moins 8dp autour des boutons.
"""
from __future__ import annotations

import re

from kivy.clock import Clock
from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.properties import BooleanProperty, ColorProperty, NumericProperty, StringProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from autorisations import noms_benin
from autorisations.interface.icones import Icone
from autorisations.interface.style import BORDURE, CREUX, ENCRE, ERREUR, GRIS_CLAIR, clair, sombre


class ImeSafeTextInput(TextInput):
    """Empêche Kivy 2.x de doubler le texte en cours de composition (clavier Android)."""

    def _retirer_composition(self):
        composition = self._ime_composition
        curseur = self._ime_cursor
        if composition and curseur is not None:
            fin = self.cursor_index(curseur)
            debut = fin - len(composition)
            if debut >= 0 and self.text[debut:fin] == composition:
                index = self.cursor_index()
                self.text = self.text[:debut] + self.text[fin:]
                if index >= fin:
                    index -= len(composition)
                elif index > debut:
                    index = debut
                self.cursor = self.get_cursor_from_index(index)
        self._ime_composition = ""
        self._ime_cursor = None

    def keyboard_on_textinput(self, window, text):
        self._retirer_composition()
        return super().keyboard_on_textinput(window, text)

    def _unbind_keyboard(self):
        super()._unbind_keyboard()
        self._retirer_composition()


def etiquette(texte, taille=13, couleur=ENCRE, gras=True, halign="left", hauteur=None) -> Label:
    """Label à hauteur ajustée automatiquement au texte."""
    lbl = Label(text=texte, bold=gras, color=couleur, font_size=sp(taille), halign=halign,
                valign="middle", size_hint_y=None)
    lbl.bind(size=lambda i, s: setattr(i, "text_size", (s[0], None)))
    lbl.bind(texture_size=lambda i, t: setattr(i, "height", max(hauteur or 0, t[1] + dp(4))))
    return lbl


# --------------------------------------------------------------------------
# Relief
# --------------------------------------------------------------------------
class Raised(BoxLayout):
    """Conteneur en relief (carte, bouton, barre de titre)."""

    face_color = ColorProperty([1, 1, 1, 1])
    edge_color = ColorProperty([0, 0, 0, 0])      # alpha 0 => tranche calculée
    border_color = ColorProperty([0, 0, 0, 0])
    border_width = NumericProperty(0)
    depth = NumericProperty(dp(5))
    radius = NumericProperty(dp(18))
    sunk = BooleanProperty(False)

    def __init__(self, auto_height=False, **kw):
        super().__init__(**kw)
        if auto_height:
            self.size_hint_y = None
            self.bind(minimum_height=self.setter("height"))
        for p in ("pos", "size", "face_color", "edge_color", "border_color", "border_width",
                  "depth", "radius", "sunk"):
            self.bind(**{p: self._dessiner})
        self._dessiner()

    def _dessiner(self, *_):
        c = self.canvas.before
        c.clear()
        x, y = self.pos
        w, h = self.size
        if w <= 2 or h <= 2:
            return
        d = self.depth
        r = max(0, min(self.radius, h / 2, w / 2))
        off = d * 0.8 if self.sunk else 0
        face = self.face_color
        edge = self.edge_color if self.edge_color[3] > 0 else sombre(face)
        with c:
            k = 0.5 if self.sunk else 1
            for g, a in ((dp(7), .04), (dp(4.5), .05), (dp(2.5), .07)):
                Color(0.06, 0.09, 0.16, a * k)
                RoundedRectangle(pos=(x - g, y - d - g - dp(1.5)), size=(w + 2 * g, h + 2 * g),
                                 radius=[r + g])
            if d > 0:
                Color(*edge)
                RoundedRectangle(pos=(x, y - d), size=(w, h), radius=[r])
            Color(*face)
            RoundedRectangle(pos=(x, y - off), size=(w, h), radius=[r])
            Color(1, 1, 1, .10)
            RoundedRectangle(pos=(x, y - off + h * .55), size=(w, h * .45), radius=[r, r, 0, 0])
            if w - r * 1.4 > 0 and r > 0:
                Color(1, 1, 1, .32)
                RoundedRectangle(pos=(x + r * .7, y - off + h - dp(3)), size=(w - r * 1.4, dp(1.6)),
                                 radius=[dp(1)])
            if self.border_width > 0 and self.border_color[3] > 0:
                Color(*self.border_color)
                Line(rounded_rectangle=(x, y - off, w, h, r), width=self.border_width)


class Btn3D(ButtonBehavior, Raised):
    """Bouton 3D : texte et/ou icône, face qui s'enfonce au toucher."""

    text = StringProperty("")
    text_color = ColorProperty([1, 1, 1, 1])
    font_size_sp = NumericProperty(15)
    icone = StringProperty("")           # nom d'icône, vide = pas d'icône
    halign = StringProperty("center")

    def __init__(self, with_label=True, **kw):
        kw.setdefault("padding", [dp(10), dp(6)])
        kw.setdefault("depth", dp(5))
        kw.setdefault("radius", dp(16))
        super().__init__(**kw)
        self._ligne = None
        if with_label:
            self._ligne = BoxLayout(spacing=0)
            self._lbl = Label(text=self.text, bold=True, color=self.text_color,
                              font_size=sp(self.font_size_sp), halign=self.halign, valign="middle")
            self._lbl.bind(size=lambda i, s: setattr(i, "text_size", (s[0], s[1])))
            self._ligne.add_widget(self._lbl)
            self._icone_w = Icone(nom=self.icone, taille=self.font_size_sp + 4,
                                  couleur=self.text_color, size_hint_x=None, width=0, opacity=0)
            self._ligne.add_widget(self._icone_w)
            self.add_widget(self._ligne)
            for p in ("text", "text_color", "font_size_sp", "halign", "icone"):
                self.bind(**{p: self._synchroniser})
            self._synchroniser()
        self._padding_base = list(self.padding)
        self.bind(state=self._appuyer)

    def _synchroniser(self, *_):
        self._lbl.text = self.text
        self._lbl.color = self.text_color
        self._lbl.font_size = sp(self.font_size_sp)
        self._lbl.halign = self.halign
        self._lbl.text_size = self._lbl.size
        actif = bool(self.icone)
        self._icone_w.nom = self.icone
        self._icone_w.couleur = self.text_color
        self._icone_w.font_size = sp(self.font_size_sp + 4)
        self._icone_w.width = dp(self.font_size_sp + 10) if actif else 0
        self._icone_w.opacity = 1 if actif else 0
        self._ligne.spacing = dp(8) if actif else 0

    def _appuyer(self, _inst, etat):
        self.sunk = etat == "down"
        p = self._padding_base
        dec = dp(4)
        if self.sunk:
            self.padding = [p[0], p[1] + dec, p[2], max(0, p[3] - dec)]
        else:
            self.padding = list(p)


class Chip3D(Btn3D):
    """Puce à deux états : choisie (couleur pleine) / non choisie (blanche bordée)."""

    selected = BooleanProperty(False)
    accent = ColorProperty([.04, .48, .29, 1])

    def __init__(self, **kw):
        super().__init__(**kw)
        self.bind(selected=self._appliquer, accent=self._appliquer)
        self._appliquer()

    def _appliquer(self, *_):
        if self.selected:
            self.face_color = self.accent
            self.edge_color = sombre(self.accent)
            self.text_color = [1, 1, 1, 1]
            self.border_width = 0
        else:
            self.face_color = [1, 1, 1, 1]
            self.edge_color = BORDURE
            self.text_color = ENCRE
            self.border_color = clair(self.accent, .45)
            self.border_width = dp(1.4)


class Tuile3D(Chip3D):
    """Grande tuile avec icône (choix du type de document)."""

    def __init__(self, nom_icone, titre, **kw):
        kw.setdefault("orientation", "vertical")
        super().__init__(with_label=False, **kw)
        self._icone = Icone(nom=nom_icone, taille=36, couleur=self.text_color,
                            size_hint=(None, .55), width=dp(44), pos_hint={"center_x": .5})
        self._titre = Label(text=titre, bold=True, color=self.text_color, font_size=sp(14),
                            halign="center", valign="middle", size_hint_y=.45)
        self._titre.bind(size=lambda i, s: setattr(i, "text_size", s))
        self.add_widget(self._icone)
        self.add_widget(self._titre)
        self.bind(text_color=self._teinter, selected=self._teinter)
        self._teinter()

    def _teinter(self, *_):
        self._icone.couleur = self.text_color
        self._titre.color = self.text_color


def icone_bouton(nom_icone, accent, largeur=54, taille=26) -> Btn3D:
    """Bouton carré avec une seule icône (calendrier, compteur…)."""
    b = Btn3D(with_label=False, size_hint_x=None, width=dp(largeur), face_color=accent,
              radius=dp(14), padding=0)
    b.add_widget(Widget())
    b.add_widget(Icone(nom=nom_icone, taille=taille, pos_hint={"center_y": .5}))
    b.add_widget(Widget())
    return b


class Inset(BoxLayout):
    """Zone de saisie « en creux » : fond clair, bord coloré au focus, rouge en erreur."""

    accent = ColorProperty([.04, .48, .29, 1])
    focused = BooleanProperty(False)
    error = BooleanProperty(False)
    radius = NumericProperty(dp(13))

    def __init__(self, **kw):
        super().__init__(**kw)
        for p in ("pos", "size", "accent", "focused", "error"):
            self.bind(**{p: self._dessiner})
        self._dessiner()

    def _dessiner(self, *_):
        c = self.canvas.before
        c.clear()
        x, y = self.pos
        w, h = self.size
        r = self.radius
        with c:
            Color(*CREUX)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[r])
            Color(0, 0, 0, .07)
            RoundedRectangle(pos=(x, y + h - dp(6)), size=(w, dp(6)), radius=[r, r, 0, 0])
            Color(1, 1, 1, .95)
            Line(points=[x + r, y + .5, x + w - r, y + .5], width=1)
            if self.error:
                Color(*ERREUR)
                Line(rounded_rectangle=(x, y, w, h, r), width=dp(2))
            elif self.focused:
                Color(*self.accent)
                Line(rounded_rectangle=(x, y, w, h, r), width=dp(2.2))
            else:
                Color(*BORDURE)
                Line(rounded_rectangle=(x, y, w, h, r), width=dp(1.2))


# --------------------------------------------------------------------------
# Mise en forme des saisies
# --------------------------------------------------------------------------
def _chiffres(t, n):
    return "".join(ch for ch in t if ch.isdigit())[:n]


def fmt_tel(t):
    d = _chiffres(t, 15)
    return " ".join(d[i:i + 2] for i in range(0, len(d), 2))


def fmt_date(t):
    """Saisie de date assistée : « 24122026 » devient « 24/12/2026 » au fil de la frappe."""
    d = _chiffres(t, 8)
    out = d[:2]
    if len(d) > 2:
        out += "/" + d[2:4]
    if len(d) > 4:
        out += "/" + d[4:]
    return out


def mettre_en_forme_saisie(genre, texte):
    """Mise en forme UNE FOIS la saisie terminée (au blur).

    Une saisie inattendue est laissée telle quelle : la validation la signalera.
    """
    t = texte.strip()
    if genre == "telephone":
        local = re.sub(r"^(\+|00)\s*229", "", t)
        if local != t and len(_chiffres(local, 20)) == 10:
            t = local
        if re.fullmatch(r"[\d .-]+", t) and len(_chiffres(t, 20)) <= 15:
            return fmt_tel(t)
    elif genre == "date" and re.fullmatch(r"\d{8}", t):
        return fmt_date(t)
    return texte


# --------------------------------------------------------------------------
# Champs du formulaire
# --------------------------------------------------------------------------
class TextField3D(BoxLayout):
    """Libellé + zone de saisie + bouton d'action + puces de suggestions.

    Selon le genre du champ : bouton calendrier (date), bouton compteur
    (numéro d'ordre), suggestions de noms pendant la frappe.
    """

    def __init__(self, champ, accent, value="", on_change=None, on_validate=None,
                 on_focus=None, on_pick_date=None, on_numero_auto=None, **kw):
        super().__init__(orientation="vertical", size_hint_y=None, spacing=dp(6), **kw)
        self.bind(minimum_height=self.setter("height"))
        self.champ, self.accent = champ, accent
        self._on_change, self._on_validate, self._on_focus = on_change, on_validate, on_focus
        self.cat = noms_benin.categorie(champ)
        g = champ.genre

        titre = champ.libelle + ("   (facultatif)" if champ.facultatif else "")
        self.titre = etiquette(titre, 13, sombre(accent, .85))
        self.add_widget(self.titre)

        row = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(10))
        self.inset = Inset(accent=accent)
        if g == "telephone":
            value = fmt_tel(value)
        elif g == "date":
            value = fmt_date(value)
        self.input = ImeSafeTextInput(
            text=value or "", multiline=False, write_tab=False, hint_text=champ.aide or "",
            font_size=sp(17), background_normal="", background_active="", background_color=(0, 0, 0, 0),
            foreground_color=ENCRE, hint_text_color=GRIS_CLAIR, cursor_color=accent,
            selection_color=[accent[0], accent[1], accent[2], .3],
            padding=[dp(14), dp(14), dp(14), dp(8)], text_validate_unfocus=False, unfocus_on_touch=False,
            input_type="tel" if g == "telephone" else "number" if g in ("date", "numero") else "null",
            keyboard_suggestions=False,
        )
        self.inset.add_widget(self.input)
        row.add_widget(self.inset)
        if g == "date" and on_pick_date:
            b = icone_bouton("calendar-month", accent)
            b.bind(on_release=lambda *_: on_pick_date(champ.cle))
            row.add_widget(b)
        elif g == "numero" and on_numero_auto:
            b = icone_bouton("counter", accent)
            b.bind(on_release=lambda *_: on_numero_auto(self))
            row.add_widget(b)
        self.add_widget(row)

        self.bar = ScrollView(size_hint_y=None, height=0, opacity=0, do_scroll_y=False, bar_width=0)
        self.bar_box = BoxLayout(size_hint=(None, None), height=dp(48), spacing=dp(10),
                                 padding=[0, 0, 0, dp(10)])
        self.bar_box.bind(minimum_width=self.bar_box.setter("width"))
        self.bar.add_widget(self.bar_box)
        self.add_widget(self.bar)

        self.input.bind(text=self._texte, focus=self._focus, on_text_validate=self._valider)
        self.input.bind(height=self._centrer)
        Clock.schedule_once(self._centrer, 0)

    # -- API commune des champs
    def get_value(self):
        return mettre_en_forme_saisie(self.champ.genre, self.input.text)

    def set_value(self, v):
        self.input.text = "" if v is None else str(v)

    def set_error(self, on=True):
        self.inset.error = on
        self.titre.color = ERREUR if on else sombre(self.accent, .85)

    def focus_input(self):
        self.input.focus = True

    # -- interne
    def _centrer(self, *_):
        ti = self.input
        haut = max(dp(6), (ti.height - ti.line_height) / 2)
        ti.padding = [dp(14), haut, dp(14), 0]

    def _texte(self, inst, text):
        self.inset.error = False
        self.titre.color = sombre(self.accent, .85)
        self._suggerer()
        if self._on_change:
            self._on_change()

    def _focus(self, _inst, val):
        self.inset.focused = val
        if val:
            self._suggerer()
            if self._on_focus:
                self._on_focus(self)
        else:
            self._masquer()
            forme = mettre_en_forme_saisie(self.champ.genre, self.input.text)
            if forme != self.input.text:
                self.input.text = forme

    def _valider(self, *_):
        if self._on_validate:
            Clock.schedule_once(lambda _dt: self._on_validate(self), 0.05)

    def _curseur_fin(self, *_):
        self.input.cursor = self.input.get_cursor_from_index(len(self.input.text))

    def _jeton(self):
        t = self.input.text
        return t.split(" ")[-1] if self.cat in ("nom", "prenoms") else t

    def _masquer(self):
        self.bar_box.clear_widgets()
        self.bar.height = 0
        self.bar.opacity = 0

    def _suggerer(self):
        if not self.cat or not self.input.focus:
            return
        self.bar_box.clear_widgets()
        sugg = noms_benin.suggerer(self.cat, self._jeton())
        if not sugg:
            self._masquer()
            return
        for s in sugg:
            chip = Chip3D(text=s, accent=self.accent, size_hint=(None, 1), font_size_sp=15,
                          width=dp(30) + len(s) * dp(9.5), depth=dp(3), radius=dp(12),
                          padding=[dp(6), dp(4)])
            chip.face_color = clair(self.accent, .88)
            chip.border_color = clair(self.accent, .4)
            chip.text_color = sombre(self.accent, .8)
            chip.unbind(selected=chip._appliquer)
            chip.bind(on_release=lambda w, v=s: self._choisir(v))
            self.bar_box.add_widget(chip)
        self.bar.scroll_x = 0
        self.bar.height = dp(48)
        self.bar.opacity = 1

    def _choisir(self, valeur):
        if self.cat in ("nom", "prenoms"):
            parts = self.input.text.split(" ")
            parts[-1] = noms_benin.mettre_en_forme(self.cat, valeur)
            nouveau = " ".join(parts) + (" " if self.cat == "prenoms" else "")
        else:
            nouveau = valeur
        self.input.text = nouveau
        self.input.focus = True
        self._curseur_fin()
        Clock.schedule_once(self._curseur_fin, 0)
        self._suggerer()


class ChoiceField3D(BoxLayout):
    """Champ « choix » : puces si ≤ 5 options, sinon liste en fenêtre."""

    def __init__(self, champ, accent, value="", on_change=None, **kw):
        super().__init__(orientation="vertical", size_hint_y=None, spacing=dp(8), **kw)
        self.bind(minimum_height=self.setter("height"))
        self.champ, self.accent, self._on_change = champ, accent, on_change
        opts = list(champ.options)
        self.value = value if value in opts else (opts[0] if opts else "")
        self.titre = etiquette(champ.libelle, 13, sombre(accent, .85))
        self.add_widget(self.titre)
        self._chips = {}
        if not opts:
            self.add_widget(etiquette("(aucune option définie)", 12, GRIS_CLAIR, False))
            return
        n = len(opts)
        if n <= 5:
            compact = n <= 3 and max(len(o) for o in opts) <= 14
            box = BoxLayout(orientation="horizontal" if compact else "vertical", size_hint_y=None,
                            spacing=dp(12) if not compact or n < 3 else dp(8), padding=[0, 0, 0, dp(8)])
            box.height = dp(60) if compact else n * dp(60) + (n - 1) * dp(12) + dp(8)
            for o in opts:
                chip = Chip3D(text=o, accent=accent,
                              font_size_sp=(11 if n >= 3 else 12) if compact else 13,
                              halign="center" if compact else "left",
                              padding=[dp(4) if n >= 3 else dp(14), dp(6)] if compact else [dp(14), dp(6)],
                              selected=(o == self.value))
                chip.bind(on_release=lambda w, v=o: self._set(v))
                self._chips[o] = chip
                box.add_widget(chip)
            self.add_widget(box)
        else:
            self.btn = Chip3D(text=self.value, accent=accent, halign="left", font_size_sp=16,
                              size_hint_y=None, height=dp(54), padding=[dp(16), dp(6), dp(8), dp(6)])
            self.btn.add_widget(Icone(nom="menu-down", taille=30, couleur=accent,
                                      size_hint_x=None, width=dp(36), halign="center"))
            self.btn.bind(on_release=self._ouvrir)
            self.add_widget(self.btn)
            self.add_widget(BoxLayout(size_hint_y=None, height=dp(6)))

    def get_value(self):
        return self.value

    def set_value(self, v):
        self._set(v, notify=False)

    def set_error(self, on=True):
        self.titre.color = ERREUR if on else sombre(self.accent, .85)

    def focus_input(self):
        pass

    def _set(self, v, notify=True):
        if v not in self.champ.options:
            return
        self.value = v
        for o, chip in self._chips.items():
            chip.selected = (o == v)
        if hasattr(self, "btn"):
            self.btn.text = v
        self.set_error(False)
        if notify and self._on_change:
            self._on_change()

    def _ouvrir(self, *_):
        mv = ModalView(size_hint=(.92, .82), background="", background_color=[0, 0, 0, 0],
                       overlay_color=[0, 0, 0, .6])
        carte = Raised(orientation="vertical", padding=dp(14), spacing=dp(10), radius=dp(22), depth=dp(0))
        carte.add_widget(etiquette(self.champ.libelle, 16, sombre(self.accent, .85)))
        liste = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12),
                          padding=[0, dp(4), 0, dp(12)])
        liste.bind(minimum_height=liste.setter("height"))
        for o in self.champ.options:
            chip = Chip3D(text=o, accent=self.accent, halign="left", font_size_sp=16,
                          size_hint_y=None, height=dp(52), padding=[dp(16), dp(6)],
                          selected=(o == self.value))
            chip.bind(on_release=lambda w, v=o: (self._set(v), mv.dismiss()))
            liste.add_widget(chip)
        sv = ScrollView(do_scroll_x=False, bar_width=dp(4))
        sv.add_widget(liste)
        carte.add_widget(sv)
        mv.add_widget(carte)
        mv.open()
