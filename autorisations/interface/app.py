"""Interface principale de l'application (Kivy, Android et ordinateur).

L'interface ne contient aucune logique métier : elle collecte la saisie, la
passe à `autorisations.moteur` et affiche ce qu'il renvoie.
"""
from __future__ import annotations

import time
import traceback
from datetime import datetime
from pathlib import Path

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp, sp
from kivy.properties import ColorProperty, StringProperty
from kivy.storage.jsonstore import JsonStore
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget
from kivy.utils import get_color_from_hex

from autorisations import config, moteur, noms_benin, sauvegarde, securite, stockage, verification
from autorisations.dates import date_courte
from autorisations.interface import dialogues, ecrans, icones
from autorisations.interface.style import ENCRE, ERREUR, FOND, GRIS, INFO, VERT_FONCE, clair, sombre
from autorisations.interface.widgets3d import (
    Btn3D,
    Chip3D,
    ChoiceField3D,
    Raised,
    TextField3D,
    Tuile3D,
    etiquette,
)

# Couleur, libellé et icône de chaque type de document
TYPES_UI = {
    "retrait": ("#D9480F", "Retrait de corps", "coffin"),
    "inhumation": ("#0B7A4B", "Permis d'inhumation", "grave-stone"),
    "manifestation": ("#C2255C", "Manifestation", "party-popper"),
    "ensemble": ("#6D28D9", "Les trois ensemble", "layers-triple"),
}
HEX = {k: v[0] for k, v in TYPES_UI.items()}
LIBELLE = {k: v[1] for k, v in TYPES_UI.items()}
ICONE = {k: v[2] for k, v in TYPES_UI.items()}

COULEUR_RUBRIQUE = {
    "Le demandeur": "#0B7A4B", "Le défunt": "#6D28D9", "Le lieu": "#B7791F", "Détails": "#D9480F",
    "Les dates": "#C2255C", "Signature": "#0F766E", "Numéros d'ordre": "#CA8A04",
}
RUBRIQUE_DE = {
    "civilite": "Le demandeur", "nom": "Le demandeur", "prenoms": "Le demandeur", "telephone": "Le demandeur",
    "lien": "Le défunt", "defunt_nom": "Le défunt", "defunt_prenoms": "Le défunt",
    "village": "Le lieu", "arrondissement": "Le lieu",
    "etablissement": "Détails", "nature": "Détails", "motif": "Détails",
    "date_retrait": "Les dates", "date_inhumation": "Les dates", "date_manifestation": "Les dates",
    "numero": "Signature", "date_signature": "Signature", "signataire": "Signature",
}
ORDRE_RUBRIQUES = ("Le demandeur", "Le défunt", "Détails", "Le lieu", "Les dates", "Signature")


class AutorisationsApp(App):
    bg = ColorProperty(FOND)
    accent = ColorProperty(VERT_FONCE)
    logo = StringProperty(str(config.DOSSIER_IMAGES / "logo_mairie.png"))
    status_text = StringProperty("")
    type_label = StringProperty("Retrait de corps")

    # ---------------- démarrage ----------------
    def build(self):
        try:
            return self._construire()
        except Exception:
            traceback.print_exc()
            moteur.journal().exception("Erreur au démarrage")
            return self._ecran_erreur(traceback.format_exc())

    def _construire(self):
        self.title = "Autorisations Mairie de Djidja"
        Window.softinput_mode = "below_target"
        Window.clearcolor = FOND
        icones.enregistrer_police()

        self._fields, self._ordre, self._checks, self._tuiles = {}, [], {}, {}
        self._type_key = "retrait"
        self._verrouille = False
        self._pause_depuis = None
        self._suspendre_brouillon = False
        self._dialogue = None
        self._code_temporaire = None

        dossier = Path(self.user_data_dir)
        dossier.mkdir(parents=True, exist_ok=True)
        self._preferences = JsonStore(str(dossier / "preferences.json"))
        self._cache = dossier
        noms_benin.init(dossier / "noms_appris.json")

        root = self._construire_ecran_principal()
        self.bind(accent=self._maj_accent)

        brouillon = None
        try:
            brouillon = self._preferences.get("brouillon")
        except KeyError:
            pass
        if brouillon and brouillon.get("type") in TYPES_UI and (brouillon.get("saisie") or {}):
            self._select_type(brouillon["type"], valeurs=brouillon.get("saisie") or {},
                              inclure=brouillon.get("inclure"))
            self._set_status("Brouillon retrouvé : vous pouvez continuer.")
        else:
            self._select_type("retrait", valeurs={})

        # L'accueil est ouvert apres le premier tour de boucle : pendant
        # `build()`, la fenetre principale n'est pas encore attachee et
        # l'accueil se retrouverait dessine DERRIERE elle (invisible).
        Clock.schedule_once(self._ouvrir_accueil, 0)
        return root

    def _ouvrir_accueil(self, *_):
        try:
            ecrans.ouvrir_accueil(self.logo, on_fin=self._apres_accueil)
        except Exception:
            traceback.print_exc()
            Clock.schedule_once(self._verrou_demarrage, .6)

    def _ecran_erreur(self, texte_erreur):
        """Écran de repli si l'interface ne démarre pas (texte à copier et envoyer)."""
        racine = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
        racine.add_widget(Label(text="ERREUR AU DÉMARRAGE", bold=True, color=(1, .3, .3, 1),
                                size_hint_y=None, height=dp(40), font_size=sp(18)))
        racine.add_widget(Label(text="Envoyer une capture d'écran de ce texte.", color=(0, 0, 0, 1),
                                size_hint_y=None, height=dp(26)))
        vue = ScrollView()
        lbl = Label(text=texte_erreur, size_hint_y=None, font_size="11sp", halign="left",
                    valign="top", color=(0, 0, 0, 1))
        lbl.bind(width=lambda *_: setattr(lbl, "text_size", (lbl.width - 20, None)))
        lbl.bind(texture_size=lambda *_: setattr(lbl, "height", lbl.texture_size[1] + 20))
        vue.add_widget(lbl)
        racine.add_widget(vue)
        return racine

    def _apres_accueil(self, *_):
        self._animer_entree()
        self._verrou_demarrage()

    def _animer_entree(self):
        """Les tuiles et cartes apparaissent l'une après l'autre."""
        from kivy.animation import Animation
        elements = list(reversed(self._tiles.children)) + list(reversed(self._fields_box.children))
        for i, w in enumerate(elements):
            w.opacity = 0
            Clock.schedule_once(lambda dt, w=w: Animation(opacity=1, d=.45, t="out_cubic").start(w), .06 * i)

    # ---------------- écran principal ----------------
    def _construire_ecran_principal(self):
        racine = BoxLayout(orientation="vertical")
        with racine.canvas.before:
            from kivy.graphics import Color, Rectangle
            Color(*self.bg)
            self._fond_rect = Rectangle(pos=racine.pos, size=racine.size)
        racine.bind(pos=lambda i, v: setattr(self._fond_rect, "pos", v),
                    size=lambda i, v: setattr(self._fond_rect, "size", v))

        racine.add_widget(self._bande_drapeau())
        racine.add_widget(self._barre_titre())

        # Corps défilant : tuiles + formulaire
        scroll = ScrollView(do_scroll_x=False, bar_width=dp(4), bar_color=self.accent)
        corps = BoxLayout(orientation="vertical", size_hint_y=None,
                          padding=[dp(14), dp(26), dp(14), dp(14)], spacing=dp(22))
        corps.bind(minimum_height=corps.setter("height"))
        corps.add_widget(etiquette("1  ·  CHOISISSEZ LE DOCUMENT", 13, sombre(FOND, .5), hauteur=dp(22)))
        self._tiles = GridLayout(cols=2, size_hint_y=None, row_default_height=dp(108),
                                 row_force_default=True, spacing=dp(18), padding=[0, 0, 0, dp(6)])
        self._tiles.bind(minimum_height=self._tiles.setter("height"))
        corps.add_widget(self._tiles)
        self._fields_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(24))
        self._fields_box.bind(minimum_height=self._fields_box.setter("height"))
        corps.add_widget(self._fields_box)
        scroll.add_widget(corps)
        racine.add_widget(scroll)
        self._scroll = scroll

        racine.add_widget(self._barre_actions())
        for cle in TYPES_UI:
            t = Tuile3D(ICONE[cle], LIBELLE[cle], accent=self._hex(HEX[cle]),
                        padding=[dp(8), dp(10)], radius=dp(20), depth=dp(6))
            t.bind(on_release=lambda w, k=cle: self._select_type(k))
            self._tuiles[cle] = t
            self._tiles.add_widget(t)
        return racine

    def _bande_drapeau(self):
        """Bande tricolore (drapeau du Bénin)."""
        bande = BoxLayout(size_hint_y=None, height=dp(5))
        with bande.canvas.before:
            from kivy.graphics import Color, Rectangle
            for coul in ("#008751", "#FCD116", "#E8112D"):
                Color(*self._hex(coul))
            self._rects_drapeau = [Rectangle() for _ in range(3)]
        bande.bind(pos=self._dessiner_drapeau, size=self._dessiner_drapeau)
        return bande

    def _dessiner_drapeau(self, i, s):
        x, y = i.pos
        w, h = i.size
        for k, rect in enumerate(self._rects_drapeau):
            rect.pos = (x + k * w / 3, y)
            rect.size = (w / 3 + 1, h)

    def _barre_titre(self):
        tete = Raised(size_hint_y=None, height=dp(104), padding=[dp(14), dp(8), dp(12), dp(8)],
                      spacing=dp(8), face_color=self.accent, radius=0, depth=dp(6))
        tete.add_widget(Image(source=self.logo, size_hint=(None, None), size=(dp(54), dp(72)),
                              pos_hint={"center_y": .5}, allow_stretch=True, keep_ratio=True))
        titres = BoxLayout(orientation="vertical", size_hint=(1, None), height=dp(80),
                           pos_hint={"center_y": .5}, spacing=0)
        lignes = (
            ("MAIRIE DE DJIDJA", 10, [1, 1, 1, .9], dp(15)),
            ("SERVICE ADMINISTRATIF", 8.5, [1, 1, 1, .72], dp(12)),
            ("Autorisations", 22, [1, 1, 1, 1], dp(33)),
            (self.type_label, 12, self._hex("#FCD116"), dp(20)),
        )
        for i, (texte, taille, coul, hauteur) in enumerate(lignes):
            label = Label(text=texte, font_size=sp(taille), bold=True, color=coul,
                          halign="left", valign="middle", size_hint_y=None, height=hauteur)
            label.bind(size=lambda i, s: setattr(i, "text_size", (s[0], None)))
            titres.add_widget(label)
            if i == 3:
                self._lbl_type = label
        tete.add_widget(titres)
        menu = Btn3D(text="MENU", size_hint=(None, None), size=(dp(68), dp(44)),
                     pos_hint={"center_y": .5}, font_size_sp=11.5, radius=dp(12),
                     padding=[dp(4), dp(4)], face_color=[1, 1, 1, .22])
        menu.bind(on_release=lambda *_: self.ouvrir_menu())
        tete.add_widget(menu)
        self._tete = tete
        return tete

    def _maj_accent(self, *_):
        if getattr(self, "_tete", None) is not None:
            self._tete.face_color = self.accent
        if getattr(self, "_btn_generer", None) is not None:
            self._btn_generer.face_color = self.accent

    def _barre_actions(self):
        pied = BoxLayout(size_hint_y=None, height=dp(82), padding=[dp(10), dp(10), dp(10), dp(16)],
                         spacing=dp(8))
        with pied.canvas.before:
            from kivy.graphics import Color, Rectangle
            Color(1, 1, 1, 1)
            self._pied_rect = Rectangle(pos=pied.pos, size=pied.size)
            Color(0, 0, 0, .10)
            self._pied_ligne = Rectangle(pos=(0, 0), size=(0, dp(1)))
        pied.bind(pos=self._dessiner_pied, size=self._dessiner_pied)
        nouveau = Btn3D(text="NOUVEAU", size_hint_x=.27, font_size_sp=11.5, padding=[dp(4), dp(6)],
                        face_color=sombre(FOND, .5), text_color=ENCRE)
        nouveau.bind(on_release=lambda *_: self.nouveau())
        self._btn_generer = Btn3D(text="GÉNÉRER", size_hint_x=.46, font_size_sp=13.5,
                                  padding=[dp(4), dp(6)], face_color=self.accent)
        self._btn_generer.bind(on_release=lambda *_: self.generer())
        documents = Btn3D(text="DOCUMENTS", size_hint_x=.27, font_size_sp=10.5, padding=[dp(4), dp(6)],
                          face_color=INFO)
        documents.bind(on_release=lambda *_: self.ouvrir_historique())
        for b in (nouveau, self._btn_generer, documents):
            pied.add_widget(b)
        return pied

    def _dessiner_pied(self, i, s):
        self._pied_rect.pos = i.pos
        self._pied_rect.size = i.size
        self._pied_ligne.pos = (i.x, i.top)
        self._pied_ligne.size = (i.width, dp(1))

    @staticmethod
    def _hex(coul):
        return get_color_from_hex(coul)

    # ---------------- utilitaires ----------------
    def _bulle(self, texte):
        dialogues.Bulle.montrer(texte)

    def _set_status(self, texte):
        self.status_text = texte
        if getattr(self, "_status_lbl", None):
            self._status_lbl.text = texte

    def _montrer_dialogue(self, titre, texte="", boutons=None, accent=None):
        if self._dialogue:
            try:
                self._dialogue.dismiss()
            except Exception:
                pass
        self._dialogue = dialogues.Dialogue(titre, texte, boutons, accent=accent or self.accent)
        self._dialogue.open()
        return self._dialogue

    # ---------------- choix du type ----------------
    def _select_type(self, cle, valeurs=None, inclure=None):
        if valeurs is None:
            # On garde ce qui est saisi ; les N° d'ordre, propres à chaque
            # type d'autorisation, ne suivent pas.
            valeurs = {k: v for k, v in self._collect().items() if v and not k.startswith("numero")}
        self._type_key = cle
        self.type_label = LIBELLE[cle]
        if getattr(self, "_lbl_type", None) is not None:
            self._lbl_type.text = LIBELLE[cle]
        self.accent = self._hex(HEX[cle])
        for k, t in self._tuiles.items():
            t.selected = (k == cle)
        self._construire_formulaire(valeurs, inclure)
        if getattr(self, "_scroll", None) is not None:
            self._scroll.scroll_y = 1
        self._changed()

    # ---------------- formulaire ----------------
    def _groupes(self):
        from autorisations import modeles
        if self._type_key == "ensemble":
            return [(titre, list(champs)) for titre, champs in modeles.ENSEMBLE]
        regroupes = {}
        for c in modeles.TYPES[self._type_key].champs:
            regroupes.setdefault(RUBRIQUE_DE.get(c.cle, "Détails"), []).append(c)
        return [(t, regroupes[t]) for t in ORDRE_RUBRIQUES if t in regroupes]

    def _construire_formulaire(self, valeurs, inclure):
        box = self._fields_box
        box.clear_widgets()
        self._fields, self._ordre, self._checks = {}, [], {}
        numero = 1

        if self._type_key == "ensemble":
            carte = Raised(orientation="vertical", auto_height=True,
                           face_color=clair(self._hex("#6D28D9"), .95),
                           border_color=clair(self._hex("#6D28D9"), .5), border_width=dp(1.2),
                           padding=[dp(14)] * 4, spacing=dp(12), radius=dp(20), depth=dp(6))
            carte.add_widget(etiquette("Autorisations à générer", 14, sombre(self._hex("#6D28D9"), .85)))
            ligne = BoxLayout(size_hint_y=None, height=dp(68), spacing=dp(10), padding=[0, 0, 0, dp(8)])
            for cle in ("retrait", "inhumation", "manifestation"):
                actif = True if inclure is None else cle in inclure
                chip = Chip3D(text=LIBELLE[cle], accent=self._hex(HEX[cle]), font_size_sp=12,
                              selected=actif, padding=[dp(6), dp(4)], radius=dp(14), depth=dp(4))
                chip.bind(on_release=lambda w: (setattr(w, "selected", not w.selected), self._changed()))
                self._checks[cle] = chip
                ligne.add_widget(chip)
            carte.add_widget(ligne)
            box.add_widget(carte)

        for titre, champs in self._groupes():
            accent = self._hex(COULEUR_RUBRIQUE.get(titre, "#0B7A4B"))
            carte = Raised(orientation="vertical", auto_height=True, face_color=clair(accent, .93),
                           border_color=clair(accent, .55), border_width=dp(1.2),
                           padding=[dp(14), dp(16), dp(14), dp(10)], spacing=dp(14), radius=dp(22), depth=dp(7))
            pastille = Raised(size_hint_y=None, height=dp(42), face_color=accent, radius=dp(14),
                              depth=dp(4), padding=[dp(14), 0])
            lbl = Label(text=f"{numero + 1:02d}  ·  {titre.upper()}", bold=True, font_size=sp(14),
                        color=[1, 1, 1, 1], halign="left", valign="middle")
            lbl.bind(size=lambda i, s: setattr(i, "text_size", s))
            pastille.add_widget(lbl)
            carte.add_widget(pastille)
            numero += 1
            for champ in champs:
                valeur = valeurs[champ.cle] if champ.cle in valeurs else moteur.valeur_par_defaut(champ)
                if champ.genre == "choix":
                    w = ChoiceField3D(champ, accent, valeur, on_change=self._changed)
                else:
                    w = TextField3D(champ, accent, valeur, on_change=self._changed,
                                    on_validate=self._suivant, on_focus=self._defiler,
                                    on_pick_date=self._ouvrir_calendrier,
                                    on_numero_auto=self._numero_auto)
                    self._ordre.append(w)
                self._fields[champ.cle] = w
                carte.add_widget(w)
            box.add_widget(carte)

        self._status_lbl = etiquette(self.status_text, 13, sombre(self.accent, .8), halign="center")
        box.add_widget(self._status_lbl)
        box.add_widget(Widget(size_hint_y=None, height=dp(300)))    # place pour le clavier

    def _suivant(self, champ):
        i = self._ordre.index(champ) if champ in self._ordre else -1
        if 0 <= i < len(self._ordre) - 1:
            self._ordre[i + 1].focus_input()
        else:
            champ.input.focus = False

    def _defiler(self, champ):
        Clock.schedule_once(lambda dt: self._scroll.scroll_to(champ, padding=dp(140), animate=True), .3)

    # ---------------- données / brouillon ----------------
    def _collect(self):
        return {k: w.get_value() for k, w in self._fields.items()}

    def _changed(self, *_):
        if self._suspendre_brouillon:
            return
        if getattr(self, "_brouillon_ev", None):
            self._brouillon_ev.cancel()
        self._brouillon_ev = Clock.schedule_once(self._sauver_brouillon, 1.0)

    def _sauver_brouillon(self, *_):
        try:
            self._preferences.put("brouillon", type=self._type_key, saisie=self._collect(),
                                  inclure=[k for k, c in self._checks.items() if c.selected])
        except Exception:
            pass

    def on_pause(self):
        self._sauver_brouillon()
        self._pause_depuis = time.time()
        return True

    def on_resume(self):
        # Redemande le code après plus d'une minute hors de l'application
        # (pas après un simple passage par le menu de partage).
        depuis, self._pause_depuis = getattr(self, "_pause_depuis", None), None
        if depuis and time.time() - depuis > 60:
            self._verrou_demarrage()

    def on_stop(self):
        self._sauver_brouillon()

    def nouveau(self):
        def vider(*_):
            self._suspendre_brouillon = True
            self._select_type(self._type_key, valeurs={})
            self._suspendre_brouillon = False
            if getattr(self, "_brouillon_ev", None):
                self._brouillon_ev.cancel()
            try:
                self._preferences.delete("brouillon")
            except KeyError:
                pass
            self._set_status("Formulaire vidé.")

        self._montrer_dialogue("Nouveau document", "Vider tous les champs ?", [
            ("ANNULER", None, sombre(FOND, .5)),
            ("VIDER", lambda v: vider(), ERREUR),
        ])

    # ---------------- dates ----------------
    def _ouvrir_calendrier(self, cle):
        deja = None
        try:
            deja = datetime.strptime(self._fields[cle].get_value(), "%d/%m/%Y").date()
        except ValueError:
            pass
        dialogues.ouvrir_calendrier(
            lambda d: self._fields[cle].set_value(date_courte(d)),
            date_initiale=deja, accent=self.accent)

    # ---------------- actions ----------------
    def _apprendre(self):
        for w in self._fields.values():
            cat = noms_benin.categorie(w.champ)
            valeur = w.get_value().strip()
            if not cat or not valeur:
                continue
            if cat in ("nom", "prenoms"):
                for mot in valeur.split():
                    noms_benin.apprendre(cat, mot)
            else:
                noms_benin.apprendre(cat, valeur)

    def _inclure(self):
        return [k for k, c in self._checks.items() if c.selected]

    def generer(self):
        """Valide, affiche l'aperçu (avec alertes), puis génère après confirmation."""
        for w in self._fields.values():
            w.set_error(False)
            if hasattr(w, "input"):
                w.input.focus = False
        try:
            pret = moteur.preparer(self._type_key, self._collect(), self._inclure())
        except moteur.ErreursSaisie as e:
            self._signaler_erreurs(e)
            return
        except Exception as e:
            self._montrer_dialogue("Erreur", f"Aperçu impossible :\n{e}")
            return
        blocs, alertes = verification.apercu(pret)
        ecrans.ouvrir_apercu(self.accent, blocs, alertes, on_confirmer=lambda: self._generer_reel(pret))

    def _signaler_erreurs(self, e: moteur.ErreursSaisie):
        """Marque chaque champ en cause et liste tout dans une même fenêtre."""
        premier = None
        for erreur in e.erreurs:
            w = self._fields.get(erreur.cle)
            if w:
                w.set_error(True)
                premier = premier or w
        if premier:
            Clock.schedule_once(lambda dt: self._scroll.scroll_to(premier, padding=dp(160), animate=True), .2)
        self._montrer_dialogue("À corriger", "\n".join(str(er) for er in e.erreurs))

    def _generer_reel(self, pret):
        try:
            res = moteur.generer(pret)
        except moteur.ErreurModele as e:
            self._montrer_dialogue("Modèle introuvable", str(e))
            return
        except Exception as e:
            moteur.journal().exception("Erreur de génération")
            self._montrer_dialogue("Erreur", f"La génération a échoué :\n{e}")
            return
        self._apprendre()
        self._sauver_brouillon()
        self._set_status("Document Word créé. Ouvrez DOCUMENTS pour le partager ou le corriger.")
        self._montrer_dialogue(
            "Document généré", f"{res.docx.name}\n\nEnregistrement : {res.meta.name}", [
                ("FERMER", None, sombre(FOND, .5)),
                ("PARTAGER", lambda v: self._partager(res.docx), self.accent),
            ])

    def _partager(self, chemin):
        from autorisations import partage
        ok, message = partage.partager_docx(chemin)
        if ok:
            self._bulle(message)
        else:
            self._montrer_dialogue("Partage impossible", message)

    def _numero_auto(self, champ_w):
        cle = champ_w.champ.cle
        auto = self._type_key if cle == "numero" else cle[len("numero_"):]
        n = verification.prochain_numero(auto)
        champ_w.set_value(str(n))
        self._bulle(f"N° d'ordre proposé : {n} (dernier de l'année + 1)")

    def ouvrir_historique(self, *_):
        recs = stockage.lister_enregistrements(config.dossier_sorties(), limite=500)
        libelles = {k: (LIBELLE[k], HEX[k]) for k in TYPES_UI}
        ecrans.ouvrir_historique(self.accent, recs, libelles, self._corriger, self._dupliquer,
                                 self._partager_rec)

    def _charger_rec(self, rec, saisie):
        t = rec.get("type")
        if t not in TYPES_UI:
            self._montrer_dialogue("Chargement impossible", f"Type inconnu : {t}")
            return
        self._select_type(t, valeurs=saisie, inclure=rec.get("inclure") or None)

    def _corriger(self, rec):
        self._charger_rec(rec, rec.get("saisie") or {})
        self._set_status("Document chargé : modifiez puis générez (un nouveau fichier sera créé).")

    def _dupliquer(self, rec):
        self._charger_rec(rec, stockage.pour_duplication(rec.get("saisie") or {}))
        self._set_status("Copie prête : N° vidés, date de signature = aujourd'hui. Changez ce qui diffère.")

    def _partager_rec(self, rec):
        chemin = rec.get("_docx_path", "")
        if not Path(chemin).is_file():
            self._montrer_dialogue("Partage impossible",
                                   "Le document n'est plus à son emplacement :\n" + stockage.nom_document(rec))
            return
        self._partager(chemin)

    def ouvrir_menu(self):
        dialogues.Dialogue("Menu", "", [
            ("Répertoire des noms", self._menu_repertoire, VERT_FONCE),
            ("Documents générés", self.ouvrir_historique, INFO),
            ("Ouvrir un fichier…", self._ouvrir_document, "#6D28D9"),
            ("Sauvegarder mes données", self._sauvegarder, "#D9480F"),
            ("Restaurer une sauvegarde", self._restaurer, "#C2255C"),
            ("Appareils et QR code", self._menu_appareils, INFO),
            ("Code de verrouillage", self._gerer_code, GRIS),
            ("FERMER", None, sombre(FOND, .5)),
        ], accent=self.accent).open()

    # ---------------- appareils autorisés (QR code) ----------------
    def _menu_appareils(self, *_):
        from autorisations import appareils
        if appareils.est_responsable():
            etat = "Cet appareil est le RESPONSABLE."
            boutons = [
                ("Valider un appareil", self._ouvrir_fichier_appareil, VERT_FONCE),
                ("Partager la clé principale (publique)", self._partager_cle_principale, INFO),
                ("Copie de secours", self._saisir_secours, "#D9480F"),
            ]
        else:
            etat = ("Cet appareil est validé." if appareils.certificat()
                    else "Cet appareil n'est pas encore validé.")
            boutons = [
                ("Demander la validation", self._demander_validation, VERT_FONCE),
                ("Ouvrir la validation reçue", self._ouvrir_fichier_appareil, INFO),
                ("Devenir responsable", self._confirmer_responsable, "#6D28D9"),
                ("Restaurer la copie de secours", self._ouvrir_fichier_appareil, "#D9480F"),
            ]
        boutons.append(("FERMER", None, GRIS))
        self._montrer_dialogue("Appareils et QR code",
                               f"{etat}\nCode de cet appareil : {appareils.mon_code()}", boutons)

    def _partager_texte(self, chemin):
        from autorisations import partage
        ok, message = partage.partager_fichier(chemin, "text/plain")
        if not ok:
            self._montrer_dialogue("Partage impossible", f"{message}\n\nFichier : {chemin}")

    def _demander_validation(self, *_):
        from autorisations import appareils
        self._partager_texte(appareils.creer_demande())

    def _confirmer_responsable(self, *_):
        self._montrer_dialogue(
            "Devenir responsable ?",
            "Un seul téléphone doit être responsable : celui qui valide les autres.",
            [("ANNULER", None, GRIS), ("CONFIRMER", self._devenir_responsable, VERT_FONCE)])

    def _devenir_responsable(self, *_):
        from autorisations import appareils
        appareils.devenir_responsable()
        self._montrer_dialogue(
            "Vous êtes le responsable",
            "Faites maintenant une copie de secours, puis envoyez la clé principale "
            "publique pour la page de vérification.",
            [("PLUS TARD", None, GRIS), ("COPIE DE SECOURS", self._saisir_secours, VERT_FONCE)])

    def _partager_cle_principale(self, *_):
        from autorisations import appareils
        self._partager_texte(appareils.publier_cle_principale())

    def _saisir_secours(self, *_):
        dialogues.SaisieCode(
            "Code de la copie de secours", self.accent, "CRÉER", self._creer_secours,
            consigne="10 chiffres minimum. Notez-le : sans lui, la copie est inutilisable.")

    def _creer_secours(self, code):
        from autorisations import appareils
        try:
            chemin = appareils.creer_secours(code)
        except appareils.ErreurAppareil as e:
            return str(e)
        Clock.schedule_once(lambda _dt: self._partager_texte(chemin), 0)
        return ""

    def _ouvrir_fichier_appareil(self, *_):
        from autorisations import partage
        if config.EST_ANDROID:
            partage.choisir_fichier(self._cache / "appareil.txt", self._lire_fichier_appareil,
                                    self._echec_ouverture)
            return
        dialogues.FenetreFichiers([".txt"], self._lire_fichier_appareil,
                                  debut=config.dossier_sorties(), titre="Choisir le fichier reçu").open()

    def _lire_fichier_appareil(self, chemin):
        from autorisations import appareils
        try:
            genre, contenu = appareils.lire_fichier(Path(chemin))
            if genre == "demande":
                if not appareils.est_responsable():
                    raise appareils.ErreurAppareil("Seul le téléphone responsable peut valider.")
                self._montrer_dialogue(
                    "Autoriser cet appareil ?",
                    f"Code : {appareils.code_appareil(contenu[0])}\n\nDemandez ce code à la personne "
                    "et validez seulement s'il est identique.",
                    [("REFUSER", None, GRIS),
                     ("AUTORISER", lambda *_: self._autoriser(contenu[0]), VERT_FONCE)])
            elif genre == "validation":
                appareils.importer_validation(*contenu)
                self._montrer_dialogue("Appareil validé",
                                       "Les prochains documents seront reconnus.")
            else:
                dialogues.SaisieCode(
                    "Code de la copie de secours", self.accent, "RESTAURER",
                    lambda code: self._restaurer_secours(contenu, code))
        except appareils.ErreurAppareil as e:
            self._montrer_dialogue("Impossible", str(e))

    def _autoriser(self, cle):
        from autorisations import appareils
        self._partager_texte(appareils.valider(cle))

    def _restaurer_secours(self, contenu, code):
        from autorisations import appareils
        try:
            appareils.restaurer_secours(contenu, code)
        except appareils.ErreurAppareil as e:
            return str(e)
        Clock.schedule_once(
            lambda _dt: self._montrer_dialogue("Restauré", "Cet appareil est le responsable."), 0)
        return ""

    def _menu_repertoire(self, *_):
        ecrans.ouvrir_repertoire(self.accent, "nom", on_changement=self._changed)

    # ---------------- ouverture de fichier ----------------
    def _ouvrir_document(self, *_):
        from autorisations import partage
        sorties = config.dossier_sorties()
        sorties.mkdir(parents=True, exist_ok=True)
        if config.EST_ANDROID:
            partage.choisir_fichier(self._cache / "document-ouvert", self._document_android,
                                    self._echec_ouverture)
            return
        dialogues.FenetreFichiers([".docx", ".json"], self._ouvrir_chemin, debut=sorties,
                                  titre="Choisir un document ou son enregistrement").open()

    def _document_android(self, destination):
        """Fichier copié depuis le sélecteur Android : on en déduit l'extension
        (docx = archive « PK », json = texte « { ») pour retrouver l'enregistrement."""
        dest = Path(destination)
        try:
            entete = dest.read_bytes()[:2]
        except OSError as e:
            self._echec_ouverture(str(e))
            return
        cible = dest.with_suffix(".docx" if entete == b"PK" else ".json")
        if cible != dest:
            dest.replace(cible)
        self._ouvrir_chemin(cible)

    def _echec_ouverture(self, message):
        self._montrer_dialogue("Ouverture impossible", message)

    def _ouvrir_chemin(self, chemin):
        try:
            meta = stockage.charger_meta(Path(chemin))
        except (OSError, ValueError) as e:
            self._echec_ouverture(str(e))
            return
        type_doc = str(meta.get("type", ""))
        if type_doc not in TYPES_UI:
            self._echec_ouverture(f"Type inconnu : {type_doc}")
            return
        self._select_type(type_doc, valeurs=meta.get("saisie") or {}, inclure=meta.get("inclure") or None)
        self._set_status(f"Document chargé : {Path(chemin).name}. Modifiez puis générez.")

    # ---------------- sauvegarde / restauration ----------------
    def _sauvegarder(self, *_):
        try:
            chemin = sauvegarde.sauvegarder(config.dossier_sorties())
        except OSError as e:
            self._montrer_dialogue("Sauvegarde impossible", str(e))
            return
        if config.EST_ANDROID:
            self._montrer_dialogue(
                "Sauvegarde créée", f"{chemin.name}\n\nPartagez-la et gardez-la en lieu sûr "
                "(Drive, WhatsApp, ordinateur).", [
                    ("FERMER", None, sombre(FOND, .5)),
                    ("PARTAGER", lambda v: self._partager_zip(chemin), self.accent),
                ])
        else:
            self._montrer_dialogue("Sauvegarde créée", f"{chemin}\n\nConservez ce fichier en lieu sûr.")

    def _partager_zip(self, chemin):
        from autorisations import partage
        ok, message = partage.partager_sauvegarde(chemin)
        if ok:
            self._bulle(message)
        else:
            self._montrer_dialogue("Partage impossible", message)

    def _restaurer(self, *_):
        from autorisations import partage
        if config.EST_ANDROID:
            partage.choisir_fichier(self._cache / "restauration.zip", self._restaurer_fichier,
                                    lambda m: self._montrer_dialogue("Restauration impossible", m))
            return
        debut = config.dossier_sauvegardes()
        dialogues.FenetreFichiers([".zip"], self._restaurer_fichier,
                                  debut=debut if debut.is_dir() else self._cache,
                                  titre="Choisir une sauvegarde (.zip)").open()

    def _restaurer_fichier(self, chemin):
        try:
            docs, noms = sauvegarde.restaurer(Path(chemin), config.dossier_sorties())
        except (OSError, ValueError) as e:
            self._montrer_dialogue("Restauration impossible", str(e))
            return
        self._montrer_dialogue("Restauration terminée",
                               f"{docs} fichier(s) de document ajouté(s)\n{noms} nom(s) ajouté(s).")

    # ---------------- code de verrouillage ----------------
    def _enregistrement_verrou(self):
        try:
            return self._preferences.get("verrou")
        except KeyError:
            return None

    def _verrou_demarrage(self, *_):
        if self._enregistrement_verrou() and not self._verrouille:
            self._verrouille = True
            dialogues.SaisieCode("Application verrouillée", self.accent, "OUVRIR", self._verifier_code,
                                 annulable=False, consigne="Tapez votre code pour accéder à l'application.")

    def _verifier_code(self, code):
        if not securite.verifier_code(code, self._enregistrement_verrou()):
            return "Code incorrect."
        return ""

    def _gerer_code(self, *_):
        if self._enregistrement_verrou():
            dialogues.SaisieCode("Retirer le code", self.accent, "RETIRER", self._retirer_code)
        else:
            dialogues.SaisieCode(
                "Choisir un code", self.accent, "SUIVANT", self._premier_code,
                consigne="4 chiffres minimum. Il sera demandé à chaque ouverture de l'application.")

    def _premier_code(self, code):
        if len(code) < 4 or not code.isdigit():
            return "Au moins 4 chiffres."
        self._code_temporaire = code
        # Deuxième saisie : une faute de frappe ne doit jamais verrouiller
        # l'application avec un code inconnu.
        dialogues.SaisieCode("Confirmer le code", self.accent, "ACTIVER", self._confirmer_code,
                             consigne="Tapez à nouveau le même code, puis ACTIVER.")
        return ""

    def _confirmer_code(self, code):
        if code != self._code_temporaire:
            return "Les deux codes diffèrent : recommencez depuis le menu."
        self._preferences.put("verrou", **securite.hacher_code(code))
        self._code_temporaire = None
        Clock.schedule_once(lambda dt: self._bulle("Code activé : il sera demandé à chaque ouverture."), 0)
        return ""

    def _retirer_code(self, code):
        if self._verifier_code(code):
            return "Code incorrect."
        self._preferences.delete("verrou")
        Clock.schedule_once(lambda dt: self._bulle("Code de verrouillage retiré."), 0)
        return ""


if __name__ == "__main__":
    AutorisationsApp().run()
