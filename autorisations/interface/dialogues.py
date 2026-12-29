"""Boîtes de dialogue et fenêtres de l'application, toutes au style de la mairie.

Remplace les composants KivyMD (dialogue, snack-bar, sélecteur de date en
anglais…) par des fenêtres maison : même relief que le reste de l'interface,
textes français, calendrier en français.
"""
from __future__ import annotations

import datetime as dt

from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView

from autorisations import securite
from autorisations.dates import MOIS
from autorisations.interface.style import ENCRE, ERREUR, FOND, GRIS, INFO, VERT_FONCE, clair, sombre
from autorisations.interface.widgets3d import (
    Btn3D,
    Chip3D,
    ImeSafeTextInput,
    Inset,
    Raised,
    etiquette,
    icone_bouton,
)


class Dialogue(ModalView):
    """Fenêtre de message : titre, texte et boutons ([(libellé, action, couleur)]).

    Une action `None` ferme simplement la fenêtre. Les actions reçoivent la
    fenêtre en argument ; elles s'occupent de la fermer si besoin.
    """

    def __init__(self, titre, texte="", boutons=None, accent=VERT_FONCE, **kw):
        super().__init__(size_hint=(.92, None), auto_dismiss=True, background="",
                         background_color=[0, 0, 0, 0], overlay_color=[0, 0, 0, .55], **kw)
        carte = Raised(orientation="vertical", auto_height=True, size_hint=(1, None),
                       padding=[dp(18), dp(16), dp(18), dp(12)],
                       spacing=dp(12), radius=dp(22), depth=dp(0))
        carte.add_widget(etiquette(titre, 18, sombre(accent, .8)))
        if texte:
            lbl = etiquette(texte, 14, ENCRE, False)
            lbl.bind(width=lambda i, w: setattr(i, "text_size", (w, None)))
            carte.add_widget(lbl)
        boutons = boutons or [("OK", None, accent)]
        n = len(boutons)
        # Deux boutons (ou un seul) tiennent sur une ligne ; au-delà (menu),
        # il faut empiler : sinon les libellés sont écrasés dans des colonnes
        # minuscules sur un écran de téléphone.
        vertical = n > 2
        if vertical:
            ligne = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8))
            ligne.height = n * dp(50) + (n - 1) * dp(8)
        else:
            ligne = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(10))
        for libelle, action, couleur in boutons:
            if vertical:
                b = Btn3D(text=libelle, font_size_sp=14, face_color=couleur, size_hint_y=None,
                          height=dp(50), halign="left", padding=[dp(16), dp(4)])
            else:
                b = Btn3D(text=libelle, font_size_sp=14, face_color=couleur, size_hint_x=1 / n)
            b.bind(on_release=lambda w, f=action, v=self: (v.dismiss(), f(v) if f else None))
            ligne.add_widget(b)
        carte.add_widget(ligne)
        self.add_widget(carte)
        # La fenêtre épouse la hauteur de la carte (calculée après mise en page)
        carte.bind(height=self._epouser)
        Clock.schedule_once(lambda _dt: self._epouser(carte, carte.height), 0)

    def _epouser(self, carte, hauteur):
        if hauteur:
            # `ModalView.window` n'existe qu'à partir de Kivy 2.3 : on passe
            # directement par Window pour rester compatible avec Kivy 2.2.1
            # (version utilisée dans l'APK Android).
            self.height = min(hauteur + dp(2), Window.height * .92)


class Bulle:
    """Message bref affiché en bas de l'écran (remplace le snack-bar)."""

    _vue = None

    @classmethod
    def montrer(cls, texte, couleur=INFO):
        cls._fermer()
        # Un ModalView est toujours recentré par Kivy : pour placer le message
        # en bas de l'écran, on ajoute un calque transparent non modal par-dessus
        # la fenêtre (les touchers le traversent : il ne consomme aucun clic).
        from kivy.uix.anchorlayout import AnchorLayout
        vue = AnchorLayout(anchor_x="center", anchor_y="bottom", size_hint=(1, 1),
                           padding=[0, 0, 0, dp(16)])
        carte = Raised(size_hint=(.94, None), height=dp(58), face_color=clair(couleur, .15),
                       radius=dp(16), depth=dp(4), padding=[dp(16), dp(10)])
        lbl = Label(text=texte, bold=True, color=[1, 1, 1, 1], font_size=sp(14),
                    halign="center", valign="middle")
        lbl.bind(size=lambda i, s: setattr(i, "text_size", s))
        carte.add_widget(lbl)
        vue.add_widget(carte)
        Window.add_widget(vue)
        cls._vue = vue
        Clock.schedule_once(lambda _dt: cls._fermer(vue), 3.0)

    @classmethod
    def _fermer(cls, vue=None):
        cible = cls._vue if vue is None else vue
        if cible is None:
            return
        if cls._vue is cible:
            cls._vue = None
        try:
            Window.remove_widget(cible)
        except Exception:
            pass


# --------------------------------------------------------------------------
# Calendrier en français
# --------------------------------------------------------------------------
class Calendrier(ModalView):
    """Choix d'une date : grille mensuelle, navigation mois par mois."""

    def __init__(self, on_choisir, date_initiale=None, accent=VERT_FONCE):
        super().__init__(size_hint=(.94, None), height=dp(560), auto_dismiss=True, background="",
                         background_color=[0, 0, 0, 0], overlay_color=[0, 0, 0, .6])
        self.accent = accent
        self.on_choisir = on_choisir
        self.mois_affiche = date_initiale or dt.date.today()

        carte = Raised(orientation="vertical", padding=dp(14), spacing=dp(8), radius=dp(22), depth=dp(0))
        tete = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8))
        prec = icone_bouton("chevron-left", accent, largeur=48, taille=24)
        prec.bind(on_release=lambda *_: self._naviguer(-1))
        suiv = icone_bouton("chevron-right", accent, largeur=48, taille=24)
        suiv.bind(on_release=lambda *_: self._naviguer(1))
        self.libelle_mois = etiquette("", 16, sombre(accent, .85), halign="center")
        for w in (prec, self.libelle_mois, suiv):
            tete.add_widget(w)
        carte.add_widget(tete)

        jours = BoxLayout(size_hint_y=None, height=dp(30))
        for j in ("L", "M", "M", "J", "V", "S", "D"):
            jours.add_widget(etiquette(j, 12, GRIS, False, "center"))
        carte.add_widget(jours)

        self._espace = dp(3)
        self.grille = GridLayout(cols=7, size_hint_y=None, spacing=self._espace, padding=[0, 0, 0, dp(4)])
        self.grille.bind(minimum_height=self.grille.setter("height"))
        # Les cases s'adaptent à la largeur réelle du téléphone : sans cela,
        # les 7 colonnes (7 × 42 dp) débordent sur un écran de 360 dp.
        self.grille.bind(width=self._ajuster_jours)
        sv = ScrollView(do_scroll_x=False, bar_width=0)
        sv.add_widget(self.grille)
        carte.add_widget(sv)

        aujourdhui = Btn3D(text="AUJOURD'HUI", font_size_sp=13, face_color=sombre(accent, .75),
                           size_hint_y=None, height=dp(48), radius=dp(12), depth=dp(4))
        aujourdhui.bind(on_release=lambda *_: self._choisir(dt.date.today()))
        carte.add_widget(aujourdhui)
        self.add_widget(carte)
        self._dessiner()

    def _naviguer(self, delta):
        mois = self.mois_affiche.month + delta
        annee = self.mois_affiche.year
        if mois == 0:
            mois, annee = 12, annee - 1
        if mois == 13:
            mois, annee = 1, annee + 1
        self.mois_affiche = dt.date(annee, mois, 1)
        self._dessiner()

    def _dessiner(self):
        self.libelle_mois.text = f"{MOIS[self.mois_affiche.month - 1].capitalize()} {self.mois_affiche.year}"
        self.grille.clear_widgets()
        premier = dt.date(self.mois_affiche.year, self.mois_affiche.month, 1)
        # Lundi en tête
        decalage = premier.weekday()
        nb_jours = (dt.date(self.mois_affiche.year + (self.mois_affiche.month == 12),
                            self.mois_affiche.month % 12 + 1, 1) - premier).days
        for i in range(decalage):
            self.grille.add_widget(Label(size_hint=(None, None), size=(dp(40), dp(40))))
        aujourd_hui = dt.date.today()
        for jour in range(1, nb_jours + 1):
            d = dt.date(self.mois_affiche.year, self.mois_affiche.month, jour)
            week_end = d.weekday() >= 5
            coul = sombre(self.accent, .85)
            texte_coul = clair(coul, .55 if week_end else .78)
            chip = Chip3D(text=str(jour), accent=coul, font_size_sp=15,
                          size_hint=(None, None), size=(dp(40), dp(40)), radius=dp(20),
                          depth=dp(3), padding=[0, 0])
            chip.text_color = [1, 1, 1, 1]
            chip.face_color = coul if d == aujourd_hui else texte_coul
            chip.edge_color = sombre(coul, .8)
            chip.unbind(selected=chip._appliquer)
            chip.bind(on_release=lambda w, dd=d: self._choisir(dd))
            self.grille.add_widget(chip)
        self._ajuster_jours()

    def _ajuster_jours(self, *_):
        cote = max(dp(26), (self.grille.width - 6 * self._espace) / 7)
        for enfant in self.grille.children:
            enfant.size = (cote, cote)
            if isinstance(enfant, Chip3D):
                enfant.radius = cote / 2

    def _choisir(self, d):
        self.dismiss()
        self.on_choisir(d)


def ouvrir_calendrier(on_choisir, date_initiale=None, accent=VERT_FONCE):
    """Ouvre le calendrier ; callback appelé avec la date choisie."""
    mv = Calendrier(on_choisir, date_initiale, accent)
    mv.open()
    return mv


# --------------------------------------------------------------------------
# Saisie d'un code de verrouillage
# --------------------------------------------------------------------------
class SaisieCode(ModalView):
    """Fenêtre de saisie du code : voile opaque, délai croissant après les erreurs.

    `valider(code)` renvoie "" si le code est accepté, sinon le message d'erreur.
    """
    NB_TENTATIVES = securite.TENTATIVES_AVANT_ATTENTE

    def __init__(self, titre, accent, bouton, valider, annulable=True, consigne=""):
        super().__init__(size_hint=(1, 1), auto_dismiss=False, background="",
                         background_color=[0, 0, 0, 0], overlay_color=[0, 0, 0, .96])
        carte = Raised(orientation="vertical", auto_height=True, size_hint=(.92, None), radius=dp(22),
                       depth=dp(0), padding=[dp(18), dp(16), dp(18), dp(12)], spacing=dp(12),
                       pos_hint={"center_x": .5, "center_y": .5})
        carte.add_widget(etiquette(titre, 18, sombre(accent, .8), halign="center"))
        if consigne:
            lbl = etiquette(consigne, 12, GRIS, False, "center")
            lbl.bind(width=lambda i, w: setattr(i, "text_size", (w, None)))
            carte.add_widget(lbl)
        inset = Inset(accent=accent, size_hint_y=None, height=dp(56))
        ti = ImeSafeTextInput(multiline=False, password=True, input_type="number", font_size=sp(24),
                              halign="center", background_normal="", background_active="",
                              background_color=(0, 0, 0, 0), foreground_color=ENCRE,
                              cursor_color=accent, padding=[dp(14), dp(12), dp(14), 0],
                              hint_text="••••", hint_text_color=GRIS, unfocus_on_touch=False)
        ti.bind(focus=lambda i, v: setattr(inset, "focused", v))
        inset.add_widget(ti)
        carte.add_widget(inset)
        msg = etiquette("", 13, ERREUR, halign="center")
        carte.add_widget(msg)

        self._ratees = 0
        self._verrouille = False

        def go(*_):
            if self._verrouille:
                return
            erreur = valider(ti.text.strip())
            ti.text = ""
            if not erreur:
                self.dismiss()
                return
            self._ratees += 1
            attente = securite.attente(self._ratees)
            msg.text = erreur if not attente else f"{erreur}\nNouvel essai possible dans {attente} s."
            inset.error = True
            if attente:
                self._attendre(attente, msg, bouton_w)

        ti.bind(on_text_validate=go)
        bouton_w = Btn3D(text=bouton, face_color=accent, size_hint_y=None, height=dp(54))
        bouton_w.bind(on_release=go)
        carte.add_widget(bouton_w)
        if annulable:
            an = Btn3D(text="ANNULER", face_color=sombre(FOND, .55), size_hint_y=None, height=dp(46),
                       font_size_sp=12, text_color=ENCRE)
            an.bind(on_release=lambda *_: self.dismiss())
            carte.add_widget(an)
        self.add_widget(carte)
        self.open()
        ti.focus = True

    def _attendre(self, secondes, msg, bouton_w):
        """Rend la fenêtre inactive pendant `secondes`, avec compte à rebours."""
        self._verrouille = True
        bouton_w.disabled = True
        restant = [secondes]

        def tic(_dt):
            restant[0] -= 1
            if restant[0] <= 0:
                self._verrouille = False
                bouton_w.disabled = False
                msg.text = ""
            else:
                msg.text = f"Attendez {restant[0]} s avant de réessayer."
                Clock.schedule_once(tic, 1)

        Clock.schedule_once(tic, 1)


# --------------------------------------------------------------------------
# Sélecteur de fichiers (ordinateur)
# --------------------------------------------------------------------------
class FenetreFichiers(ModalView):
    """Petit explorateur de fichiers : dossiers parcourables, extensions filtrées.

    Utilisé sur ordinateur ; sur Android, le sélecteur du système est utilisé
    (voir partage.choisir_fichier).
    """

    def __init__(self, extensions, on_fichier, debut=None, titre="Choisir un fichier"):
        super().__init__(size_hint=(.94, .88), background="", background_color=[0, 0, 0, 0],
                         overlay_color=[0, 0, 0, .6])
        from pathlib import Path
        self.extensions = tuple(e.lower() for e in extensions)
        self.on_fichier = on_fichier
        self.chemin = Path(debut or Path.home())

        carte = Raised(orientation="vertical", padding=dp(14), spacing=dp(10), radius=dp(22), depth=dp(0))
        tete = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10))
        remonter = icone_bouton("chevron-left", VERT_FONCE, taille=24)
        remonter.bind(on_release=lambda *_: self._aller(self.chemin.parent))
        self.libelle = etiquette(titre, 15, sombre(VERT_FONCE, .8))
        tete.add_widget(remonter)
        tete.add_widget(self.libelle)
        carte.add_widget(tete)
        self.chemin_lbl = etiquette("", 11, GRIS, False)
        carte.add_widget(self.chemin_lbl)

        self.liste = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
        self.liste.bind(minimum_height=self.liste.setter("height"))
        sv = ScrollView(do_scroll_x=False, bar_width=dp(4))
        sv.add_widget(self.liste)
        carte.add_widget(sv)
        fermer = Btn3D(text="FERMER", size_hint_y=None, height=dp(48), font_size_sp=12,
                       face_color=sombre(FOND, .55), text_color=ENCRE, radius=dp(12), depth=dp(4))
        fermer.bind(on_release=lambda *_: self.dismiss())
        carte.add_widget(fermer)
        self.add_widget(carte)
        self._rafraichir()

    def _aller(self, chemin):
        from pathlib import Path
        chemin = Path(chemin)
        if chemin.is_dir():
            self.chemin = chemin
            self._rafraichir()

    def _rafraichir(self):
        self.chemin_lbl.text = str(self.chemin)
        self.liste.clear_widgets()
        try:
            entrees = sorted(self.chemin.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
        except OSError:
            self.liste.add_widget(etiquette("Dossier inaccessible.", 13, ERREUR, False))
            return
        for p in entrees:
            if p.is_dir():
                self._ligne(p.name, sombre(VERT_FONCE, .8), lambda w, pp=p: self._aller(pp))
            elif p.suffix.lower() in self.extensions:
                self._ligne(p.name, sombre(INFO, .8), lambda w, pp=p: (self.dismiss(), self.on_fichier(pp)))

    def _ligne(self, texte, couleur, action):
        b = Btn3D(text=texte, halign="left", font_size_sp=14, size_hint_y=None, height=dp(50),
                  face_color=clair(couleur, .9), text_color=sombre(couleur, .8),
                  radius=dp(12), depth=dp(3), padding=[dp(12), dp(4)])
        b.bind(on_release=action)
        self.liste.add_widget(b)
