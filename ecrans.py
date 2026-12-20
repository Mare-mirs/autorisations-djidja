"""Écrans secondaires (fenêtres plein écran) : répertoire, documents, aperçu, menu, code."""
from __future__ import annotations

from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.utils import get_color_from_hex as hexc

import noms_benin
import outils
from widgets3d import (GRIS, ROUGE, TEXTE, Btn3D, Chip3D, Inset, Raised, clair, etiquette, sombre)

FOND = hexc("#E8EEF5")
CATEGORIES = (("nom", "Noms"), ("prenoms", "Prénoms"), ("arrondissement", "Arrondissements"),
              ("village", "Villages"), ("etablissement", "Établissements"), ("nature", "Manifestations"))


class Ecran(ModalView):
    """Fenêtre plein écran avec barre de titre colorée et bouton FERMER."""

    def __init__(self, titre, accent, fermable=True, **kw):
        super().__init__(size_hint=(1, 1), background="", background_color=[0, 0, 0, 0],
                         auto_dismiss=False, **kw)
        fond = BoxLayout(orientation="vertical")
        with fond.canvas.before:
            Color(*FOND)
            rect = Rectangle(pos=fond.pos, size=fond.size)
        fond.bind(pos=lambda i, v: setattr(rect, "pos", v), size=lambda i, v: setattr(rect, "size", v))
        barre = Raised(size_hint_y=None, height=dp(66), face_color=accent, radius=0, depth=dp(5),
                       padding=[dp(18), dp(8), dp(12), dp(8)], spacing=dp(10))
        t = Label(text=titre, bold=True, font_size=sp(20), color=[1, 1, 1, 1], halign="left", valign="middle")
        t.bind(size=lambda i, s: setattr(i, "text_size", s))
        barre.add_widget(t)
        if fermable:
            b = Btn3D(text="FERMER", size_hint_x=None, width=dp(96), font_size_sp=12,
                      face_color=sombre(accent, .75), radius=dp(12), depth=dp(4))
            b.bind(on_release=lambda *_: self.dismiss())
            barre.add_widget(b)
        fond.add_widget(barre)
        self.corps = BoxLayout(orientation="vertical", padding=[dp(14), dp(22), dp(14), dp(10)], spacing=dp(14))
        fond.add_widget(self.corps)
        self.add_widget(fond)
        self.accent = accent


def champ_recherche(accent, hint, on_text):
    inset = Inset(accent=accent, size_hint_y=None, height=dp(52))
    ti = TextInput(multiline=False, hint_text=hint, font_size=sp(16), background_normal="", background_active="",
                   background_color=(0, 0, 0, 0), foreground_color=TEXTE, hint_text_color=GRIS,
                   cursor_color=accent, padding=[dp(14), dp(14), dp(14), dp(8)], unfocus_on_touch=False)
    ti.bind(focus=lambda i, v: setattr(inset, "focused", v), text=lambda i, v: on_text(v))
    inset.add_widget(ti)
    return inset, ti


class Ligne(ButtonBehavior, BoxLayout):
    """Ligne de liste légère (fond blanc arrondi)."""

    def __init__(self, texte, sous_texte="", **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(56))
        kw.setdefault("padding", [dp(14), dp(4)])
        kw.setdefault("spacing", dp(8))
        super().__init__(**kw)
        with self.canvas.before:
            self._c = Color(1, 1, 1, 1)
            self._r = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(12)])
        self.bind(pos=lambda i, v: setattr(self._r, "pos", v), size=lambda i, v: setattr(self._r, "size", v),
                  state=lambda i, s: setattr(self._c, "rgba", (.88, .93, 1, 1) if s == "down" else (1, 1, 1, 1)))
        col = BoxLayout(orientation="vertical")
        for txt, taille, gras, coul in ((texte, 16, True, TEXTE), (sous_texte, 11, False, GRIS)):
            if txt:
                l = Label(text=txt, bold=gras, font_size=sp(taille), color=coul, halign="left", valign="middle")
                l.bind(size=lambda i, s: setattr(i, "text_size", s))
                col.add_widget(l)
        self.add_widget(col)


def liste_defilante():
    box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10), padding=[0, 0, 0, dp(20)])
    box.bind(minimum_height=box.setter("height"))
    sv = ScrollView(do_scroll_x=False, bar_width=dp(4))
    sv.add_widget(box)
    return sv, box


# --------------------------------------------------------------------------
# Répertoire des noms
# --------------------------------------------------------------------------
def ouvrir_repertoire(accent, cat_initiale="nom", on_pick=None, on_change=None):
    ecran = Ecran("Répertoire des noms", accent)
    etat = {"cat": cat_initiale if cat_initiale in dict(CATEGORIES) else "nom", "q": ""}

    barre = ScrollView(size_hint_y=None, height=dp(62), do_scroll_y=False, bar_width=0)
    ligne = BoxLayout(size_hint=(None, 1), spacing=dp(10), padding=[0, 0, 0, dp(8)])
    ligne.bind(minimum_width=ligne.setter("width"))
    chips = {}
    for cle, lib in CATEGORIES:
        c = Chip3D(text=lib, accent=accent, size_hint=(None, 1), width=dp(30) + len(lib) * dp(10),
                   font_size_sp=13, depth=dp(4), radius=dp(12), selected=(cle == etat["cat"]))
        c.bind(on_release=lambda w, k=cle: (etat.__setitem__("cat", k), rafraichir()))
        chips[cle] = c
        ligne.add_widget(c)
    barre.add_widget(ligne)
    ecran.corps.add_widget(barre)

    def filtrer(q):
        etat["q"] = q
        rafraichir()

    inset, ti = champ_recherche(accent, "Rechercher ou saisir un nouveau nom", filtrer)
    ecran.corps.add_widget(inset)
    info = etiquette("", 12, GRIS)
    ecran.corps.add_widget(info)
    ajout = Btn3D(text="", size_hint_y=None, height=dp(0), opacity=0, face_color=accent, font_size_sp=14,
                  radius=dp(14), depth=dp(4))
    ecran.corps.add_widget(ajout)
    sv, box = liste_defilante()
    ecran.corps.add_widget(sv)

    def ajouter(*_):
        cat, q = etat["cat"], etat["q"].strip()
        noms_benin.apprendre(cat, q)
        if on_change:
            on_change()
        rafraichir()

    ajout.bind(on_release=ajouter)

    def supprimer(cat, v):
        noms_benin.supprimer(cat, v)
        rafraichir()

    def rafraichir():
        cat, q = etat["cat"], etat["q"].strip()
        for k, c in chips.items():
            c.selected = (k == cat)
        res = noms_benin.lister(cat, q)
        box.clear_widgets()
        total = len(noms_benin.lister(cat))
        mine = sum(1 for _, a in res if a)
        info.text = (f"{len(res)} résultat(s) sur {total}" if q else f"{total} entrées  ·  dont {mine} ajoutées par vous"
                     ) + ("  ·  touchez un nom pour l'utiliser" if on_pick else "")
        deja = {noms_benin.normaliser(v) for v, _ in res}
        peut = bool(q) and len(q) >= 2 and noms_benin.normaliser(q) not in deja
        mis = noms_benin.mettre_en_forme(cat, q) if q else ""
        ajout.text = f"AJOUTER « {mis} »"
        ajout.height = dp(50) if peut else 0
        ajout.opacity = 1 if peut else 0
        ajout.disabled = not peut
        for v, appris in res[:60]:
            l = Ligne(v, "ajouté par vous" if appris else "")
            if on_pick:
                l.bind(on_release=lambda w, val=v: (on_pick(val), ecran.dismiss()))
            if appris:
                s = Btn3D(text="SUPPRIMER", size_hint=(None, None), size=(dp(100), dp(38)), font_size_sp=11,
                          face_color=ROUGE, radius=dp(10), depth=dp(3), pos_hint={"center_y": .5})
                s.bind(on_release=lambda w, val=v: supprimer(cat, val))
                l.add_widget(s)
            box.add_widget(l)
        if len(res) > 60:
            box.add_widget(etiquette("… tapez davantage de lettres pour affiner la liste.", 12, GRIS, False, "center"))

    rafraichir()
    ecran.open()
    return ecran


# --------------------------------------------------------------------------
# Documents générés (historique)
# --------------------------------------------------------------------------
def ouvrir_historique(accent, dossier, libelles, on_corriger, on_dupliquer, on_partager):
    from stockage import lister_enregistrements
    ecran = Ecran("Documents générés", accent)
    tous = lister_enregistrements(dossier, limite=500)
    inset, _ = champ_recherche(accent, "Rechercher par nom, prénom ou type", lambda q: rafraichir(q))
    ecran.corps.add_widget(inset)
    info = etiquette("", 12, GRIS)
    ecran.corps.add_widget(info)
    sv, box = liste_defilante()
    ecran.corps.add_widget(sv)

    def rafraichir(q=""):
        t = noms_benin.normaliser(q)
        box.clear_widgets()
        sel = []
        for rec in tous:
            s = rec.get("saisie") or {}
            texte = noms_benin.normaliser(" ".join([s.get("nom", ""), s.get("prenoms", ""), s.get("defunt_nom", ""),
                                                    libelles.get(rec.get("type"), "")]))
            if not t or t in texte:
                sel.append(rec)
        info.text = f"{len(sel)} document(s)" + ("" if tous else "  ·  rien de généré pour l'instant")
        for rec in sel[:40]:
            qui, sous = outils.resume(rec)
            couleur = hexc(libelles.get("_couleur_" + str(rec.get("type")), "#2563EB"))
            carte = Raised(orientation="vertical", auto_height=True, face_color=[1, 1, 1, 1], depth=dp(5),
                           radius=dp(16), padding=[dp(12), dp(10), dp(12), dp(8)], spacing=dp(8),
                           border_color=clair(couleur, .5), border_width=dp(1.2))
            carte.add_widget(etiquette(libelles.get(rec.get("type"), "Document"), 12, sombre(couleur, .85)))
            carte.add_widget(etiquette(qui, 17, TEXTE))
            carte.add_widget(etiquette(sous, 11, GRIS, False))
            boutons = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(10), padding=[0, dp(4), 0, dp(8)])
            for txt, cb, coul in (("CORRIGER", on_corriger, couleur), ("DUPLIQUER", on_dupliquer, hexc("#7C3AED")),
                                  ("PARTAGER", on_partager, hexc("#0F766E"))):
                b = Btn3D(text=txt, font_size_sp=12, face_color=coul, radius=dp(12), depth=dp(4))
                b.bind(on_release=lambda w, f=cb, r=rec: (ecran.dismiss(), f(r)) if f is not on_partager else f(r))
                boutons.add_widget(b)
            carte.add_widget(boutons)
            box.add_widget(carte)

    rafraichir()
    ecran.open()
    return ecran


# --------------------------------------------------------------------------
# Aperçu avant génération
# --------------------------------------------------------------------------
def ouvrir_apercu(accent, blocs, alertes, on_confirmer):
    ecran = Ecran("Aperçu avant génération", accent)
    sv, box = liste_defilante()
    ecran.corps.add_widget(sv)
    if alertes:
        a = Raised(orientation="vertical", auto_height=True, face_color=hexc("#FFF7ED"), depth=dp(5), radius=dp(16),
                   border_color=hexc("#FB923C"), border_width=dp(1.5), padding=[dp(14), dp(12), dp(14), dp(8)],
                   spacing=dp(6))
        a.add_widget(etiquette("À vérifier avant de continuer", 14, hexc("#C2410C")))
        for t in alertes:
            a.add_widget(etiquette("•  " + t, 13, hexc("#7C2D12"), False))
        box.add_widget(a)
    for b in blocs:
        c = Raised(orientation="vertical", auto_height=True, face_color=[1, 1, 1, 1], depth=dp(6), radius=dp(16),
                   padding=[dp(16), dp(14), dp(16), dp(10)], spacing=dp(10))
        c.add_widget(etiquette(f"N° d'ordre : {b['numero']}", 12, GRIS, False))
        c.add_widget(etiquette(b["titre"], 16, sombre(accent, .8), halign="center"))
        for p in b["paragraphes"]:
            c.add_widget(etiquette(p, 14, TEXTE, False))
        c.add_widget(etiquette(f"Djidja, le {b['date']}", 13, TEXTE, False, "right"))
        c.add_widget(etiquette(b["signataire"], 13, TEXTE, True, "right"))
        box.add_widget(c)
    barre = BoxLayout(size_hint_y=None, height=dp(76), spacing=dp(12), padding=[0, dp(8), 0, dp(14)])
    corr = Btn3D(text="CORRIGER", size_hint_x=.36, face_color=hexc("#64748B"), font_size_sp=14)
    corr.bind(on_release=lambda *_: ecran.dismiss())
    ok = Btn3D(text="CONFIRMER ET GÉNÉRER", size_hint_x=.64, face_color=accent, font_size_sp=14)
    ok.bind(on_release=lambda *_: (ecran.dismiss(), on_confirmer()))
    barre.add_widget(corr)
    barre.add_widget(ok)
    ecran.corps.add_widget(barre)
    ecran.open()
    return ecran


# --------------------------------------------------------------------------
# Menu
# --------------------------------------------------------------------------
def ouvrir_menu(accent, entrees):
    """entrees : [(texte, couleur_hex, callback)]"""
    mv = ModalView(size_hint=(.9, None), height=dp(90 + 74 * len(entrees)), background="",
                   background_color=[0, 0, 0, 0], overlay_color=[0, 0, 0, .55])
    carte = Raised(orientation="vertical", padding=[dp(16), dp(16), dp(16), dp(10)], spacing=dp(14), radius=dp(22),
                   depth=dp(0))
    carte.add_widget(etiquette("Menu", 18, sombre(accent, .8)))
    for texte, couleur, cb in entrees:
        b = Btn3D(text=texte, face_color=hexc(couleur), font_size_sp=14, size_hint_y=None, height=dp(56),
                  halign="left", padding=[dp(18), dp(6)])
        b.bind(on_release=lambda w, f=cb: (mv.dismiss(), f()))
        carte.add_widget(b)
    mv.add_widget(carte)
    mv.open()
    return mv


# --------------------------------------------------------------------------
# Saisie d'un code (verrouillage)
# --------------------------------------------------------------------------
def saisir_code(accent, titre, texte_bouton, valider, annulable=True, consigne=""):
    """valider(code) -> "" si accepté, sinon message d'erreur affiché."""
    mv = ModalView(size_hint=(.9, None), height=dp(330), auto_dismiss=False, background="",
                   background_color=[0, 0, 0, 0], overlay_color=[0, 0, 0, .7])
    carte = Raised(orientation="vertical", padding=[dp(18), dp(16), dp(18), dp(10)], spacing=dp(12), radius=dp(22),
                   depth=dp(0))
    carte.add_widget(etiquette(titre, 18, sombre(accent, .8), halign="center"))
    if consigne:
        carte.add_widget(etiquette(consigne, 12, GRIS, False, "center"))
    inset = Inset(accent=accent, size_hint_y=None, height=dp(56))
    ti = TextInput(multiline=False, password=True, input_type="number", font_size=sp(24), halign="center",
                   background_normal="", background_active="", background_color=(0, 0, 0, 0),
                   foreground_color=TEXTE, cursor_color=accent, padding=[dp(14), dp(12), dp(14), 0],
                   hint_text="••••", hint_text_color=GRIS, unfocus_on_touch=False)
    ti.bind(focus=lambda i, v: setattr(inset, "focused", v))
    inset.add_widget(ti)
    carte.add_widget(inset)
    msg = etiquette("", 13, ROUGE, halign="center")
    carte.add_widget(msg)

    def go(*_):
        err = valider(ti.text.strip())
        if err:
            msg.text = err
            inset.error = True
            ti.text = ""
        else:
            mv.dismiss()

    ti.bind(on_text_validate=go)
    ok = Btn3D(text=texte_bouton, face_color=accent, size_hint_y=None, height=dp(54))
    ok.bind(on_release=go)
    carte.add_widget(ok)
    if annulable:
        an = Btn3D(text="ANNULER", face_color=hexc("#64748B"), size_hint_y=None, height=dp(46), font_size_sp=12)
        an.bind(on_release=lambda *_: mv.dismiss())
        carte.add_widget(an)
        mv.height = dp(400)
    mv.add_widget(carte)
    mv.open()
    ti.focus = True
    return mv
