"""Écrans secondaires (fenêtres plein écran) : répertoire, documents, aperçu, menu, code."""
from __future__ import annotations

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.core.image import Image as CoreImage
from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle
from kivy.graphics.texture import Texture
from kivy.properties import NumericProperty
from kivy.metrics import dp, sp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.utils import get_color_from_hex as hexc

import noms_benin
import outils
from widgets3d import (GRIS, ROUGE, TEXTE, Btn3D, Chip3D, ImeSafeTextInput, Inset, Raised, clair, etiquette,
                       sombre)

FOND = hexc("#F4F0E6")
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
    ti = ImeSafeTextInput(multiline=False, hint_text=hint, font_size=sp(16), background_normal="",
                          background_active="", background_color=(0, 0, 0, 0), foreground_color=TEXTE,
                          hint_text_color=GRIS, cursor_color=accent,
                          padding=[dp(14), dp(14), dp(14), dp(8)], unfocus_on_touch=False,
                          input_type="null", keyboard_suggestions=False)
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
            couleur = hexc(libelles.get("_couleur_" + str(rec.get("type")), "#0B7A4B"))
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
    corr = Btn3D(text="CORRIGER", size_hint_x=.36, face_color=hexc("#78716C"), font_size_sp=14)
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
    ti = ImeSafeTextInput(multiline=False, password=True, input_type="number", font_size=sp(24), halign="center",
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
        an = Btn3D(text="ANNULER", face_color=hexc("#78716C"), size_hint_y=None, height=dp(46), font_size_sp=12)
        an.bind(on_release=lambda *_: mv.dismiss())
        carte.add_widget(an)
        mv.height = dp(400)
    mv.add_widget(carte)
    mv.open()
    ti.focus = True
    return mv


# --------------------------------------------------------------------------
# Accueil animé : logo de la mairie + message de bienvenue
# --------------------------------------------------------------------------
class Accueil(ModalView):
    """Page de bienvenue affichée avant l'interface (touchez pour passer)."""
    echelle = NumericProperty(.55)
    apparition = NumericProperty(0)
    flot = NumericProperty(0)
    onde = NumericProperty(0)
    t1 = NumericProperty(0)
    t2 = NumericProperty(0)
    t3 = NumericProperty(0)
    clignote = NumericProperty(.35)

    # (texte, taille sp, couleur, gras, hauteur relative, propriété d'apparition, épaisseur 3D, couleur de tranche)
    TEXTES = (
        ("BIENVENUE", 42, "#FCD116", True, .485, "t1", 7, "#8A5A00"),
        ("à la Mairie de Djidja", 24, "#FFFFFF", True, .420, "t2", 4, "#0A2F1D"),
        ("Commune de Djidja  ·  Département du Zou", 13, "#CFE8DA", True, .335, "t3", 2, "#06251A"),
        ("Autorisations de retrait de corps,", 13, "#FFFFFF", False, .275, "t3", 1, "#06251A"),
        ("d'inhumation et de manifestation", 13, "#FFFFFF", False, .245, "t3", 1, "#06251A"),
        ("Touchez l'écran pour continuer", 12, "#FFFFFF", False, .075, "clignote", 1, "#06251A"),
    )

    def __init__(self, logo, on_fin=None, **kw):
        super().__init__(size_hint=(1, 1), background="", background_color=[0, 0, 0, 0],
                         overlay_color=[0, 0, 0, 0], auto_dismiss=False, **kw)
        self._on_fin = on_fin
        self._ferme = False
        self._tex = CoreImage(logo).texture
        sc = self._scene = FloatLayout()

        degrade = Texture.create(size=(1, 2), colorfmt="rgb")
        degrade.blit_buffer(bytes((5, 38, 24, 20, 104, 66)), colorfmt="rgb", bufferfmt="ubyte")
        degrade.mag_filter = degrade.min_filter = "linear"
        degrade.wrap = "clamp_to_edge"
        with sc.canvas.before:
            Color(1, 1, 1, 1)
            self._fond = Rectangle(texture=degrade)
            Color(1, 1, 1, .045)
            self._cercle1 = Ellipse()
            self._cercle2 = Ellipse()
            Color(*hexc("#008751"))
            self._h1 = Rectangle()
            self._b1 = Rectangle()
            Color(*hexc("#FCD116"))
            self._h2 = Rectangle()
            self._b2 = Rectangle()
            Color(*hexc("#E8112D"))
            self._h3 = Rectangle()
            self._b3 = Rectangle()
            self._c_onde1 = Color(.99, .82, .09, 0)
            self._onde1 = Line(circle=(0, 0, 1), width=dp(2))
            self._c_onde2 = Color(.99, .82, .09, 0)
            self._onde2 = Line(circle=(0, 0, 1), width=dp(1.4))
            self._c_ombre = Color(0, 0, 0, 0)
            self._ombre = Ellipse()
            self._c_logo = Color(1, 1, 1, 0)
            self._logo = Rectangle(texture=self._tex)
            self._c_trait = Color(.99, .82, .09, 0)
            self._trait = Rectangle()

        # Relief 3D : des copies décalées (la tranche) sous le texte de face
        self._labels = []
        for txt, taille, coul, gras, y, prop, relief, tranche in self.TEXTES:
            couches = []
            for i in range(relief, -1, -1):
                lbl = Label(text=txt, bold=gras, font_size=sp(taille), color=hexc(tranche if i else coul),
                            halign="center", valign="middle", size_hint=(None, None),
                            height=dp(taille * 2.2), opacity=0)
                lbl.bind(width=lambda w_, w: setattr(w_, "text_size", (w - dp(24), None)))
                couches.append((i, lbl))
                sc.add_widget(lbl)
            self._labels.append((couches, y, prop))

        self.add_widget(sc)
        self.bind(echelle=self._maj, apparition=self._maj, flot=self._maj, onde=self._maj,
                  t1=self._maj, t2=self._maj, t3=self._maj, clignote=self._maj)
        sc.bind(pos=self._maj, size=self._maj)
        self._maj()

    def _maj(self, *_):
        sc = self._scene
        W, H = sc.size
        x0, y0 = sc.pos
        if W <= 2 or H <= 2:
            return
        self._fond.pos, self._fond.size = (x0, y0), (W, H)
        d1, d2 = W * 1.1, W * .8
        self._cercle1.pos, self._cercle1.size = (x0 - W * .45, y0 + H * .58), (d1, d1)
        self._cercle2.pos, self._cercle2.size = (x0 + W * .35, y0 - W * .25), (d2, d2)
        bande = dp(7)
        for rect, i, haut in ((self._h1, 0, True), (self._h2, 1, True), (self._h3, 2, True),
                              (self._b1, 0, False), (self._b2, 1, False), (self._b3, 2, False)):
            rect.pos = (x0 + i * W / 3, y0 + H - bande if haut else y0)
            rect.size = (W / 3 + 1, bande)

        hl = min(H * .20, dp(160))
        wl = hl * self._tex.width / self._tex.height
        e, a = self.echelle, min(1, self.apparition)
        cx, cy = x0 + W / 2, y0 + H * .68 + self.flot
        w, h = wl * e, hl * e
        self._logo.pos, self._logo.size = (cx - w / 2, cy - h / 2), (w, h)
        self._c_logo.a = a
        # ombre portée sous le logo (rétrécit quand il « monte »)
        k = 1 - .18 * self.flot / dp(10)
        self._ombre.size = (wl * .72 * k * e, dp(16) * k)
        self._ombre.pos = (cx - self._ombre.size[0] / 2, y0 + H * .68 - hl / 2 * e - dp(30))
        self._c_ombre.a = .38 * a * k
        # ondes dorées autour du logo
        o2 = (self.onde + .5) % 1
        for cercle, coul, o in ((self._onde1, self._c_onde1, self.onde), (self._onde2, self._c_onde2, o2)):
            r = hl * .56 * (1 + .45 * o)
            cercle.circle = (cx, y0 + H * .68, r)
            coul.a = .5 * (1 - o) * a
        # trait doré sous « BIENVENUE »
        lt = W * .30 * max(0, min(1, self.t2))
        self._trait.pos, self._trait.size = (x0 + W / 2 - lt / 2, y0 + H * .385), (lt, dp(2.5))
        self._c_trait.a = max(0, min(1, self.t2))

        for couches, base, prop in self._labels:
            t = getattr(self, prop)
            mobile = prop != "clignote"
            glisse = (1 - t) * H * .05 if mobile else 0   # t dépasse 1 avec out_back : petit rebond
            balance = self.flot * .35 if prop in ("t1", "t2") else 0
            for i, lbl in couches:
                lbl.width = W
                lbl.opacity = max(0, min(1, t))
                lbl.center = (x0 + W / 2 + dp(i * .6), y0 + H * base - glisse + balance - dp(i))

    def demarrer(self):
        flot = Animation(flot=dp(10), d=1.5, t="in_out_sine") + Animation(flot=0, d=1.5, t="in_out_sine")
        flot.repeat = True
        onde = Animation(onde=1, d=2.4, t="out_quad")
        onde.repeat = True
        clig = Animation(clignote=1, d=.9) + Animation(clignote=.35, d=.9)
        clig.repeat = True
        Animation(echelle=1, d=1.0, t="out_back").start(self)
        Animation(apparition=1, d=.6, t="out_cubic").start(self)
        Clock.schedule_once(lambda dt: Animation(t1=1, d=.8, t="out_back").start(self), .55)
        Clock.schedule_once(lambda dt: Animation(t2=1, d=.8, t="out_back").start(self), .85)
        Clock.schedule_once(lambda dt: Animation(t3=1, d=.8, t="out_cubic").start(self), 1.15)
        Clock.schedule_once(lambda dt: (flot.start(self), onde.start(self), clig.start(self)), .9)
        Clock.schedule_once(self._fermer, 5.5)

    def _fermer(self, *_):
        if self._ferme:
            return
        self._ferme = True
        Clock.unschedule(self._fermer)
        Animation.cancel_all(self)
        sortie = Animation(opacity=0, d=.5, t="in_quad")
        sortie.bind(on_complete=self._fin)
        sortie.start(self)

    def _fin(self, *_):
        self.dismiss(force=True)
        if self._on_fin:
            try:
                self._on_fin()
            except Exception:
                import traceback
                traceback.print_exc()

    def on_touch_down(self, touch):
        self._fermer()
        return True


def ouvrir_accueil(logo, on_fin=None):
    ecran = Accueil(logo, on_fin=on_fin)
    ecran.open()
    ecran.demarrer()
    return ecran
