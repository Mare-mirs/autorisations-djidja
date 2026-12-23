"""Widgets au style 3D (relief, ombres, boutons qui s'enfoncent) + champs de saisie.

Principe : chaque élément « en relief » dessine une ombre, une tranche foncée
(le bord, sous l'élément) et une face claire. Au toucher, la face s'enfonce.
La tranche et l'ombre sont dessinées SOUS le widget : prévoir un espacement >= 8dp.
"""
from __future__ import annotations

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
from kivy.utils import get_color_from_hex as hexc

import noms_benin

TEXTE = hexc("#1C1917")
GRIS = hexc("#A8A29E")
VERT = [.04, .48, .29, 1]
ROUGE = hexc("#DC2626")


class ImeSafeTextInput(TextInput):
    """Prevent Kivy 2.2.1 from duplicating Android IME composing text."""

    def _remove_ime_composition(self):
        composition = self._ime_composition
        cursor = self._ime_cursor
        if composition and cursor is not None:
            end = self.cursor_index(cursor)
            start = end - len(composition)
            if start >= 0 and self.text[start:end] == composition:
                cursor_index = self.cursor_index()
                self.text = self.text[:start] + self.text[end:]
                if cursor_index >= end:
                    cursor_index -= len(composition)
                elif cursor_index > start:
                    cursor_index = start
                self.cursor = self.get_cursor_from_index(cursor_index)
        self._ime_composition = ""
        self._ime_cursor = None

    def keyboard_on_textinput(self, window, text):
        self._remove_ime_composition()
        return super().keyboard_on_textinput(window, text)

    def _unbind_keyboard(self):
        super()._unbind_keyboard()
        self._remove_ime_composition()


def sombre(c, k=0.68):
    return [c[0] * k, c[1] * k, c[2] * k, 1]


def clair(c, k=0.85):
    """Mélange avec du blanc (k=1 -> blanc)."""
    return [c[0] + (1 - c[0]) * k, c[1] + (1 - c[1]) * k, c[2] + (1 - c[2]) * k, 1]


def etiquette(texte, taille=13, couleur=TEXTE, gras=True, halign="left", hauteur=None):
    lbl = Label(text=texte, bold=gras, color=couleur, font_size=sp(taille), halign=halign,
                valign="middle", size_hint_y=None)
    lbl.bind(size=lambda i, s: setattr(i, "text_size", (s[0], None)))
    lbl.bind(texture_size=lambda i, t: setattr(i, "height", max(hauteur or 0, t[1] + dp(4))))
    return lbl


# --------------------------------------------------------------------------
# Relief
# --------------------------------------------------------------------------
class Raised(BoxLayout):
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
            self.bind(**{p: self._draw})
        self._draw()

    def _draw(self, *_):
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
                RoundedRectangle(pos=(x - g, y - d - g - dp(1.5)), size=(w + 2 * g, h + 2 * g), radius=[r + g])
            if d > 0:
                Color(*edge)
                RoundedRectangle(pos=(x, y - d), size=(w, h), radius=[r])
            Color(*face)
            RoundedRectangle(pos=(x, y - off), size=(w, h), radius=[r])
            Color(1, 1, 1, .10)
            RoundedRectangle(pos=(x, y - off + h * .55), size=(w, h * .45), radius=[r, r, 0, 0])
            if w - r * 1.4 > 0 and r > 0:
                Color(1, 1, 1, .32)
                RoundedRectangle(pos=(x + r * .7, y - off + h - dp(3)), size=(w - r * 1.4, dp(1.6)), radius=[dp(1)])
            if self.border_width > 0 and self.border_color[3] > 0:
                Color(*self.border_color)
                Line(rounded_rectangle=(x, y - off, w, h, r), width=self.border_width)


class Btn3D(ButtonBehavior, Raised):
    text = StringProperty("")
    text_color = ColorProperty([1, 1, 1, 1])
    font_size_sp = NumericProperty(15)
    halign = StringProperty("center")

    def __init__(self, with_label=True, **kw):
        kw.setdefault("padding", [dp(10), dp(6)])
        kw.setdefault("depth", dp(5))
        kw.setdefault("radius", dp(16))
        super().__init__(**kw)
        self._lbl = None
        if with_label:
            self._lbl = Label(text=self.text, bold=True, color=self.text_color,
                              font_size=sp(self.font_size_sp), halign=self.halign, valign="middle")
            self._lbl.bind(size=lambda i, s: setattr(i, "text_size", (s[0], s[1])))
            self.add_widget(self._lbl)
            self.bind(text=self._sync, text_color=self._sync, font_size_sp=self._sync, halign=self._sync)
            self._sync()
        self._pad_base = list(self.padding)
        self.bind(state=self._pressed)

    def _sync(self, *_):
        self._lbl.text = self.text
        self._lbl.color = self.text_color
        self._lbl.font_size = sp(self.font_size_sp)
        self._lbl.halign = self.halign

    def _pressed(self, _inst, etat):
        self.sunk = etat == "down"
        # le contenu « s'enfonce » avec la face (on déplace le padding, pas le Label)
        p = self._pad_base
        dec = dp(4)
        if self.sunk:
            self.padding = [p[0], p[1] + dec, p[2], max(0, p[3] - dec)]
        else:
            self.padding = list(p)


class Chip3D(Btn3D):
    """Bouton à deux états : choisi (couleur pleine) / non choisi (blanc bordé)."""
    selected = BooleanProperty(False)
    accent = ColorProperty([.04, .48, .29, 1])

    def __init__(self, **kw):
        super().__init__(**kw)
        self.bind(selected=self._apply, accent=self._apply)
        self._apply()

    def _apply(self, *_):
        if self.selected:
            self.face_color = self.accent
            self.edge_color = sombre(self.accent)
            self.text_color = [1, 1, 1, 1]
            self.border_width = 0
        else:
            self.face_color = [1, 1, 1, 1]
            self.edge_color = hexc("#D6CFC0")
            self.text_color = hexc("#44403C")
            self.border_color = clair(self.accent, .45)
            self.border_width = dp(1.4)


class Tuile3D(Chip3D):
    """Grande tuile avec icône (choix du type de document)."""

    def __init__(self, icone, titre, **kw):
        kw.setdefault("orientation", "vertical")
        super().__init__(with_label=False, **kw)
        from kivymd.uix.label import MDIcon
        self._icone = MDIcon(icon=icone, theme_text_color="Custom", text_color=self.text_color,
                             font_size=dp(36), size_hint=(None, .55), width=dp(40), pos_hint={"center_x": .5})
        self._titre = Label(text=titre, bold=True, color=self.text_color, font_size=sp(14),
                            halign="center", valign="middle", size_hint_y=.45)
        self._titre.bind(size=lambda i, s: setattr(i, "text_size", s))
        self.add_widget(self._icone)
        self.add_widget(self._titre)
        self.bind(text_color=self._teinte, selected=self._teinte)
        self._teinte()

    def _teinte(self, *_):
        self._icone.text_color = self.text_color
        self._titre.color = self.text_color


def icone_btn(icone, accent, largeur=54):
    from kivymd.uix.label import MDIcon
    b = Btn3D(with_label=False, size_hint_x=None, width=dp(largeur), face_color=accent, radius=dp(14), padding=0)
    b.add_widget(Widget())
    b.add_widget(MDIcon(icon=icone, theme_text_color="Custom", text_color=[1, 1, 1, 1], font_size=dp(26),
                        pos_hint={"center_y": .5}))
    b.add_widget(Widget())
    return b


class Inset(BoxLayout):
    """Zone de saisie « en creux » : fond clair, ombre intérieure, bord coloré au focus."""
    accent = ColorProperty([.04, .48, .29, 1])
    focused = BooleanProperty(False)
    error = BooleanProperty(False)
    radius = NumericProperty(dp(13))

    def __init__(self, **kw):
        super().__init__(**kw)
        for p in ("pos", "size", "accent", "focused", "error"):
            self.bind(**{p: self._draw})
        self._draw()

    def _draw(self, *_):
        c = self.canvas.before
        c.clear()
        x, y = self.pos
        w, h = self.size
        r = self.radius
        with c:
            Color(*hexc("#F6F1E7"))
            RoundedRectangle(pos=self.pos, size=self.size, radius=[r])
            Color(0, 0, 0, .07)
            RoundedRectangle(pos=(x, y + h - dp(6)), size=(w, dp(6)), radius=[r, r, 0, 0])
            Color(1, 1, 1, .95)
            Line(points=[x + r, y + .5, x + w - r, y + .5], width=1)
            if self.error:
                Color(*ROUGE)
                Line(rounded_rectangle=(x, y, w, h, r), width=dp(2))
            elif self.focused:
                Color(*self.accent)
                Line(rounded_rectangle=(x, y, w, h, r), width=dp(2.2))
            else:
                Color(*hexc("#D6CFC0"))
                Line(rounded_rectangle=(x, y, w, h, r), width=dp(1.2))


# --------------------------------------------------------------------------
# Champs
# --------------------------------------------------------------------------
def _chiffres(t, n):
    return "".join(ch for ch in t if ch.isdigit())[:n]


def fmt_tel(t):
    d = _chiffres(t, 15)
    return " ".join(d[i:i + 2] for i in range(0, len(d), 2))


def fmt_date(t):
    d = _chiffres(t, 8)
    out = d[:2]
    if len(d) > 2:
        out += "/" + d[2:4]
    if len(d) > 4:
        out += "/" + d[4:]
    return out


def _curseur_apres_formatage(original, formate, position):
    if position >= len(original):
        return len(formate)
    chiffres_avant = sum(c.isdigit() for c in original[:position])
    if not chiffres_avant:
        return 0
    index = 0
    for caractere in formate:
        index += 1
        if caractere.isdigit():
            chiffres_avant -= 1
            if not chiffres_avant:
                break
    if original[:position].endswith((" ", "/")) and index < len(formate) and formate[index] in " /":
        index += 1
    return index


class TextField3D(BoxLayout):
    """Libellé + zone de saisie + puces de suggestions (noms béninois, lieux…)."""

    def __init__(self, champ, accent, value="", on_change=None, on_validate=None,
                 on_focus=None, on_pick_date=None, action_icone=None, on_action=None, **kw):
        super().__init__(orientation="vertical", size_hint_y=None, spacing=dp(6), **kw)
        self.bind(minimum_height=self.setter("height"))
        self.champ, self.accent = champ, accent
        self._on_change, self._on_validate, self._on_focus = on_change, on_validate, on_focus
        self._lock = False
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
            foreground_color=TEXTE, hint_text_color=GRIS, cursor_color=accent,
            selection_color=[accent[0], accent[1], accent[2], .3],
            padding=[dp(14), dp(14), dp(14), dp(8)], text_validate_unfocus=False, unfocus_on_touch=False,
            input_type="tel" if g == "telephone" else "number" if g == "date" else "null",
            keyboard_suggestions=False,
        )
        self.inset.add_widget(self.input)
        row.add_widget(self.inset)
        if g == "date" and on_pick_date:
            b = icone_btn("calendar-month", accent)
            b.bind(on_release=lambda *_: on_pick_date(champ.cle))
            row.add_widget(b)
        elif action_icone and on_action:
            b = icone_btn(action_icone, accent)
            b.bind(on_release=lambda *_: on_action(self))
            row.add_widget(b)
        self.add_widget(row)

        self.bar = ScrollView(size_hint_y=None, height=0, opacity=0, do_scroll_y=False, bar_width=0)
        self.bar_box = BoxLayout(size_hint=(None, None), height=dp(48), spacing=dp(10),
                                 padding=[0, 0, 0, dp(10)])
        self.bar_box.bind(minimum_width=self.bar_box.setter("width"))
        self.bar.add_widget(self.bar_box)
        self.add_widget(self.bar)

        self.input.bind(text=self._text, focus=self._focus, on_text_validate=self._valider)
        self.input.bind(height=self._centrer)
        Clock.schedule_once(self._centrer, 0)

    # -- API commune
    def get_value(self):
        return self.input.text

    def set_value(self, v):
        self.input.text = "" if v is None else str(v)

    def set_error(self, on=True):
        self.inset.error = on

    def focus_input(self):
        self.input.focus = True

    # -- interne
    def _centrer(self, *_):
        ti = self.input
        haut = max(dp(6), (ti.height - ti.line_height) / 2)
        ti.padding = [dp(14), haut, dp(14), 0]

    def _text(self, inst, text):
        if self._lock:
            return
        g = self.champ.genre
        nouveau = fmt_tel(text) if g == "telephone" else fmt_date(text) if g == "date" else text
        if nouveau != text:
            position = _curseur_apres_formatage(text, nouveau, inst.cursor_index())
            self._lock = True
            inst.text = nouveau
            self._lock = False
            inst.cursor = inst.get_cursor_from_index(position)
            Clock.schedule_once(lambda dt: setattr(inst, "cursor", inst.get_cursor_from_index(position)), 0)
        self.inset.error = False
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

    def _valider(self, *_):
        if self._on_validate:
            Clock.schedule_once(lambda dt: self._on_validate(self), 0.05)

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
            chip.unbind(selected=chip._apply)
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
    """Choix : puces (≤ 5 options) ou liste en fenêtre (davantage)."""

    def __init__(self, champ, accent, value="", on_change=None, **kw):
        super().__init__(orientation="vertical", size_hint_y=None, spacing=dp(8), **kw)
        self.bind(minimum_height=self.setter("height"))
        self.champ, self.accent, self._on_change = champ, accent, on_change
        opts = list(champ.options)
        self.value = value if value in opts else (opts[0] if opts else "")
        self.titre = etiquette(champ.libelle, 13, sombre(accent, .85))
        self.add_widget(self.titre)
        self._chips = {}
        n = len(opts)
        if n <= 5:
            compact = n <= 3 and max(len(o) for o in opts) <= 14
            box = BoxLayout(orientation="horizontal" if compact else "vertical", size_hint_y=None,
                            spacing=dp(12), padding=[0, 0, 0, dp(8)])
            box.height = dp(52 + 8) if compact else n * dp(60) + (n - 1) * dp(12) + dp(8)
            for o in opts:
                chip = Chip3D(text=o, accent=accent, font_size_sp=12 if compact else 13,
                              halign="center" if compact else "left",
                              padding=[dp(14), dp(6)], selected=(o == self.value))
                chip.bind(on_release=lambda w, v=o: self._set(v))
                self._chips[o] = chip
                box.add_widget(chip)
            self.add_widget(box)
        else:
            from kivymd.uix.label import MDIcon
            self.btn = Chip3D(text=self.value, accent=accent, halign="left", font_size_sp=16,
                              size_hint_y=None, height=dp(54), padding=[dp(16), dp(6), dp(8), dp(6)])
            self.btn.add_widget(MDIcon(icon="menu-down", theme_text_color="Custom", text_color=accent,
                                       size_hint_x=None, width=dp(36), halign="center", font_size=dp(30)))
            self.btn.bind(on_release=self._ouvrir)
            self.add_widget(self.btn)
            self.add_widget(BoxLayout(size_hint_y=None, height=dp(6)))

    def get_value(self):
        return self.value

    def set_value(self, v):
        self._set(v, notify=False)

    def set_error(self, on=True):
        self.titre.color = ROUGE if on else sombre(self.accent, .85)

    def focus_input(self):
        pass

    def _set(self, v, notify=True):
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
        liste = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12), padding=[0, dp(4), 0, dp(12)])
        liste.bind(minimum_height=liste.setter("height"))
        for o in self.champ.options:
            chip = Chip3D(text=o, accent=self.accent, halign="left", font_size_sp=16, size_hint_y=None,
                          height=dp(52), padding=[dp(16), dp(6)], selected=(o == self.value))
            chip.bind(on_release=lambda w, v=o: (self._set(v), mv.dismiss()))
            liste.add_widget(chip)
        sv = ScrollView(do_scroll_x=False, bar_width=dp(4))
        sv.add_widget(liste)
        carte.add_widget(sv)
        mv.add_widget(carte)
        mv.open()
