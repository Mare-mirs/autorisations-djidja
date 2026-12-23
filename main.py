from __future__ import annotations
"""Autorisations Mairie de Djidja — interface 3D (Kivy/KivyMD).

UI uniquement. La logique métier reste dans modeles.py / moteur.py / stockage.py / partage.py.
Nouveautés : widgets3d.py (style relief), noms_benin.py (suggestions de noms), brouillon automatique.
"""
import time
from datetime import datetime
from pathlib import Path

from kivy.clock import Clock
from kivy.core.window import Window
from kivy.lang import Builder
from kivy.metrics import dp, sp
from kivy.properties import ColorProperty, StringProperty
from kivy.storage.jsonstore import JsonStore
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget
from kivy.utils import get_color_from_hex as hexc

from kivymd.app import MDApp
from kivymd.uix.button import MDFlatButton
from kivymd.uix.dialog import MDDialog
from kivymd.uix.filemanager import MDFileManager
from kivymd.uix.pickers import MDDatePicker
from kivymd.uix.snackbar import Snackbar

import ecrans
import moteur
import noms_benin
import outils
from config import PLATFORM
from modeles import AUTORISATIONS, ENSEMBLE, TYPES
from partage import choisir_sauvegarde, partager_docx, partager_fichier
from widgets3d import (Btn3D, Chip3D, ChoiceField3D, Raised, TextField3D, Tuile3D,  # noqa: F401  (Raised/Btn3D utilisés dans ui.kv)
                       clair, etiquette, sombre)

# type -> (couleur, libellé, icône)
TYPES_UI = {
    "retrait": ("#D9480F", "Retrait de corps", "coffin"),
    "inhumation": ("#0B7A4B", "Permis d'inhumation", "grave-stone"),
    "manifestation": ("#C2255C", "Manifestation", "party-popper"),
    "ensemble": ("#6D28D9", "Les trois ensemble", "layers-triple"),
}

# Couleur de chaque rubrique du formulaire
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


class AutorisationsApp(MDApp):
    bg = ColorProperty(hexc("#F4F0E6"))
    accent = ColorProperty(hexc("#0B7A4B"))
    logo = StringProperty(str(Path(__file__).resolve().parent / "logo_mairie.png"))
    status_text = StringProperty("")
    type_label = StringProperty("Retrait de corps")

    # ---------------- démarrage ----------------
    def build(self):
        try:
            return self._build_ui()
        except Exception:
            import traceback
            from kivy.uix.label import Label
            from kivy.uix.scrollview import ScrollView

            texte = "ERREUR AU DEMARRAGE (envoyer une capture d'ecran)\n\n" + traceback.format_exc()
            vue = ScrollView()
            label = Label(text=texte, size_hint_y=None, font_size="11sp", halign="left", valign="top", color=(1, 1, 1, 1))
            label.bind(width=lambda *_: setattr(label, "text_size", (label.width - 20, None)))
            label.bind(texture_size=lambda *_: setattr(label, "height", label.texture_size[1] + 20))
            vue.add_widget(label)
            return vue

    def _build_ui(self):
        self.title = "Autorisations Mairie Djidja"
        self.theme_cls.primary_palette = "Green"
        self.theme_cls.theme_style = "Light"
        Window.softinput_mode = "below_target"
        Window.clearcolor = hexc("#F4F0E6")

        self._fields, self._order, self._checks, self._tuiles = {}, [], {}, {}
        self._type_key = "retrait"
        self._dialog = self._file_manager = self._draft_ev = None
        self._pending_date_key = None
        self._loading = False

        dossier = Path(self.user_data_dir)
        dossier.mkdir(parents=True, exist_ok=True)
        self._settings = JsonStore(str(dossier / "preferences.json"))
        noms_benin.init(dossier / "noms_appris.json")

        root = Builder.load_file(str(Path(__file__).resolve().parent / "ui.kv"))
        self.root = root
        self._creer_tuiles()

        brouillon = None
        try:
            brouillon = self._settings.get("brouillon")
        except KeyError:
            pass
        if brouillon and brouillon.get("type") in TYPES_UI:
            self._select_type(brouillon["type"], valeurs=brouillon.get("saisie") or {},
                              inclure=brouillon.get("inclure"))
            self._set_status("Brouillon retrouvé : vous pouvez continuer.")
        else:
            self._select_type("retrait", valeurs={})
        try:
            ecrans.ouvrir_accueil(self.logo, on_fin=self._apres_accueil)
        except Exception:
            Clock.schedule_once(self._verrou_demarrage, .6)
        return root

    def _apres_accueil(self, *_):
        self._animer_entree()
        self._verrou_demarrage()

    def _animer_entree(self):
        """Petite animation d'arrivée : les tuiles et cartes apparaissent l'une après l'autre."""
        from kivy.animation import Animation
        elements = list(reversed(self.root.ids.tiles.children)) + list(reversed(self.root.ids.fields_box.children))
        for i, w in enumerate(elements):
            w.opacity = 0
            Clock.schedule_once(lambda dt, w=w: Animation(opacity=1, d=.45, t="out_cubic").start(w), .06 * i)

    # ---------------- utilitaires UI ----------------
    def _toast(self, texte):
        try:
            Snackbar(text=texte, duration=3).open()
        except Exception:
            self._set_status(texte)

    def _set_status(self, texte):
        self.status_text = texte
        if getattr(self, "_status_lbl", None):
            self._status_lbl.text = texte

    def _show_dialog(self, titre, texte, boutons=None):
        if self._dialog:
            try:
                self._dialog.dismiss()
            except Exception:
                pass
        boutons = boutons or [MDFlatButton(text="OK", on_release=lambda *_: self._dialog.dismiss())]
        self._dialog = MDDialog(title=titre, text=texte, buttons=boutons)
        self._dialog.open()

    # ---------------- choix du type ----------------
    def _creer_tuiles(self):
        grille = self.root.ids.tiles
        for cle, (couleur, libelle, icone) in TYPES_UI.items():
            t = Tuile3D(icone, libelle, accent=hexc(couleur), padding=[dp(8), dp(10)], radius=dp(20), depth=dp(6))
            t.bind(on_release=lambda w, k=cle: self._select_type(k))
            self._tuiles[cle] = t
            grille.add_widget(t)

    def _select_type(self, cle, valeurs=None, inclure=None):
        if valeurs is None:  # on garde ce qui est déjà saisi (mêmes champs d'un type à l'autre)
            valeurs = {k: v for k, v in self._collect().items() if v}
        couleur, libelle, _ = TYPES_UI[cle]
        self._loading = True
        self._type_key = cle
        self.type_label = libelle
        self.accent = hexc(couleur)
        for k, t in self._tuiles.items():
            t.selected = (k == cle)
        self._build_form(valeurs, inclure)
        self._loading = False
        self._changed()

    # ---------------- formulaire ----------------
    def _groupes(self):
        if self._type_key == "ensemble":
            return [(titre, list(champs)) for titre, champs in ENSEMBLE]
        champs = TYPES[self._type_key].champs
        regroupes = {}
        for c in champs:
            regroupes.setdefault(RUBRIQUE_DE.get(c.cle, "Détails"), []).append(c)
        return [(t, regroupes[t]) for t in ORDRE_RUBRIQUES if t in regroupes]

    def _build_form(self, valeurs, inclure):
        box = self.root.ids.fields_box
        box.clear_widgets()
        self._fields, self._order, self._checks = {}, [], {}
        numero = 1

        if self._type_key == "ensemble":
            carte = Raised(orientation="vertical", auto_height=True, face_color=hexc("#F5F3FF"),
                           border_color=clair(hexc("#6D28D9"), .5), border_width=dp(1.2),
                           padding=[dp(14)] * 4, spacing=dp(12), radius=dp(20), depth=dp(6))
            carte.add_widget(etiquette("Autorisations à générer", 14, sombre(hexc("#6D28D9"), .85)))
            ligne = BoxLayout(size_hint_y=None, height=dp(68), spacing=dp(10), padding=[0, 0, 0, dp(8)])
            for cle in AUTORISATIONS:
                couleur = hexc(TYPES_UI[cle][0])
                actif = True if inclure is None else cle in inclure
                chip = Chip3D(text=TYPES[cle].menu, accent=couleur, font_size_sp=12, selected=actif,
                              padding=[dp(6), dp(4)], radius=dp(14), depth=dp(4))
                chip.bind(on_release=lambda w: (setattr(w, "selected", not w.selected), self._changed()))
                self._checks[cle] = chip
                ligne.add_widget(chip)
            carte.add_widget(ligne)
            box.add_widget(carte)

        for titre, champs in self._groupes():
            accent = hexc(COULEUR_RUBRIQUE.get(titre, "#0B7A4B"))
            carte = Raised(orientation="vertical", auto_height=True, face_color=clair(accent, .93),
                           border_color=clair(accent, .55), border_width=dp(1.2),
                           padding=[dp(14), dp(16), dp(14), dp(10)], spacing=dp(14), radius=dp(22), depth=dp(7))
            pastille = Raised(size_hint_y=None, height=dp(42), face_color=accent, radius=dp(14), depth=dp(4),
                              padding=[dp(14), 0])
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
                    icone, action = None, None
                    if champ.cle == "numero" or champ.cle.startswith("numero_"):
                        icone, action = "counter", self._numero_auto
                    w = TextField3D(champ, accent, valeur, on_change=self._changed, on_validate=self._suivant,
                                    on_focus=self._defiler, on_pick_date=self._open_date_picker,
                                    action_icone=icone, on_action=action)
                    self._order.append(w)
                self._fields[champ.cle] = w
                carte.add_widget(w)
            box.add_widget(carte)

        self._status_lbl = etiquette(self.status_text, 13, sombre(self.accent, .8), halign="center")
        box.add_widget(self._status_lbl)
        box.add_widget(Widget(size_hint_y=None, height=dp(300)))  # place pour le clavier

    def _suivant(self, champ):
        i = self._order.index(champ) if champ in self._order else -1
        if 0 <= i < len(self._order) - 1:
            self._order[i + 1].focus_input()
        else:
            champ.input.focus = False

    def _defiler(self, champ):
        Clock.schedule_once(lambda dt: self.root.ids.scroll.scroll_to(champ, padding=dp(140), animate=True), .3)

    # ---------------- données / brouillon ----------------
    def _collect(self):
        return {k: w.get_value() for k, w in self._fields.items()}

    def _fill(self, saisie):
        for k, v in (saisie or {}).items():
            if k in self._fields:
                self._fields[k].set_value(v)

    def _changed(self, *_):
        if self._loading:
            return
        if self._draft_ev:
            self._draft_ev.cancel()
        self._draft_ev = Clock.schedule_once(self._save_draft, 1.0)

    def _save_draft(self, *_):
        try:
            self._settings.put("brouillon", type=self._type_key, saisie=self._collect(),
                               inclure=[k for k, c in self._checks.items() if c.selected])
        except Exception:
            pass

    def on_pause(self):
        self._save_draft()
        self._pause_depuis = time.time()
        return True

    def on_resume(self):
        # Redemande le code après plus d'une minute hors de l'application
        # (pas après un simple passage par le menu de partage).
        depuis, self._pause_depuis = getattr(self, "_pause_depuis", None), None
        if depuis and time.time() - depuis > 60:
            self._verrou_demarrage()

    def on_stop(self):
        self._save_draft()

    def nouveau(self):
        def _vider(*_):
            self._dialog.dismiss()
            try:
                self._settings.delete("brouillon")
            except KeyError:
                pass
            self._select_type(self._type_key, valeurs={})
            self._set_status("Formulaire vidé.")

        self._show_dialog("Nouveau document", "Vider tous les champs ?", [
            MDFlatButton(text="ANNULER", on_release=lambda *_: self._dialog.dismiss()),
            MDFlatButton(text="VIDER", on_release=_vider),
        ])

    # ---------------- dates ----------------
    def _open_date_picker(self, cle):
        self._pending_date_key = cle
        kw = {}
        try:
            d = datetime.strptime(self._fields[cle].get_value(), "%d/%m/%Y")
            kw = dict(year=d.year, month=d.month, day=d.day)
        except Exception:
            pass
        try:
            picker = MDDatePicker(**kw)
        except Exception:
            picker = MDDatePicker()
        picker.bind(on_save=self._on_date_save)
        picker.open()

    def _on_date_save(self, instance, value, date_range):
        cle = self._pending_date_key
        if cle in self._fields:
            self._fields[cle].set_value(value.strftime("%d/%m/%Y"))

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
            blocs, alertes = outils.apercu(self._type_key, self._collect(), self._inclure())
        except moteur.ErreurSaisie as e:
            self._erreur_saisie(e)
            return
        except Exception as e:
            self._show_dialog("Erreur", f"Aperçu impossible :\n{e}")
            return
        ecrans.ouvrir_apercu(self.accent, blocs, alertes, self._generer_reel)

    def _erreur_saisie(self, e):
        w = self._fields.get(getattr(e, "cle", ""))
        if w:
            w.set_error(True)
            Clock.schedule_once(lambda dt: self.root.ids.scroll.scroll_to(w, padding=dp(160), animate=True), .2)
        self._show_dialog("À corriger", str(e))

    def _generer_reel(self):
        saisie = self._collect()
        try:
            dossier = moteur.DOSSIER_SORTIES
            if self._type_key == "ensemble":
                retenues = [c for c in AUTORISATIONS if c in self._inclure()]
                if not retenues:
                    self._show_dialog("Aucune autorisation", "Choisissez au moins une autorisation à générer.")
                    return
                res = moteur.generer_ensemble(saisie, inclure=retenues, avec_pdf=False, dossier=dossier)
                msg = f"Word créé ({len(retenues)} page(s)) :\n{res.docx}\n\nEnregistrement : {res.meta}"
            else:
                res = moteur.generer(self._type_key, saisie, avec_pdf=False, dossier=dossier)
                msg = f"Word créé :\n{res.docx}\n\nEnregistrement : {res.meta}"
            self._apprendre()
            self._save_draft()
            self._set_status("Document Word créé. Vous pouvez le partager ou le retrouver dans vos fichiers.")
            self._show_dialog("Document généré", msg + "\n\nLe PDF n'est pas généré sur Android dans cette version.")
            _ok, partage = partager_docx(res.docx)
            if partage:
                self._toast(partage)
        except moteur.ErreurSaisie as e:
            self._erreur_saisie(e)
        except moteur.ErreurModele as e:
            self._show_dialog("Modèle introuvable", str(e))
        except Exception as e:
            moteur._logger().exception("Erreur génération Android")
            self._show_dialog("Erreur", f"La génération a échoué :\n{e}")

    def ouvrir_document(self):
        moteur.DOSSIER_SORTIES.mkdir(parents=True, exist_ok=True)
        if not self._file_manager:
            self._file_manager = MDFileManager(exit_manager=self._close_file_manager,
                                               select_path=self._select_file, ext=[".docx", ".json"])
        self._file_manager.show(str(moteur.DOSSIER_SORTIES))

    def _close_file_manager(self, *args):
        if self._file_manager:
            self._file_manager.close()

    # ---------------- nouvelles fonctions ----------------
    def _libelles(self):
        d = {k: v[1] for k, v in TYPES_UI.items()}
        d.update({"_couleur_" + k: v[0] for k, v in TYPES_UI.items()})
        return d

    def _numero_auto(self, champ_w):
        cle = champ_w.champ.cle
        auto = self._type_key if cle == "numero" else cle[len("numero_"):]
        n = outils.prochain_numero(auto)
        champ_w.set_value(str(n))
        self._toast(f"N° d'ordre proposé : {n} (dernier de l'année + 1)")

    def ouvrir_historique(self):
        ecrans.ouvrir_historique(self.accent, moteur.DOSSIER_SORTIES, self._libelles(),
                                 self._corriger, self._dupliquer, self._partager_rec)

    def _charger_rec(self, rec, saisie):
        t = rec.get("type")
        if t not in TYPES_UI:
            self._show_dialog("Chargement impossible", f"Type inconnu: {t}")
            return
        self._select_type(t, valeurs=saisie, inclure=rec.get("inclure") or None)

    def _corriger(self, rec):
        self._charger_rec(rec, rec.get("saisie") or {})
        self._set_status("Document chargé : modifiez puis générez (un nouveau fichier sera créé).")

    def _dupliquer(self, rec):
        self._charger_rec(rec, outils.pour_duplication(rec.get("saisie") or {}))
        self._set_status("Copie prête : N° vidés, date de signature = aujourd'hui. Changez ce qui diffère.")

    def _partager_rec(self, rec):
        ok, msg = partager_docx(rec["_docx_path"])
        self._toast(msg or "Le partage n'est disponible que sur Android.")

    def ouvrir_menu(self):
        ecrans.ouvrir_menu(self.accent, [
            ("Répertoire des noms", "#0B7A4B", lambda: ecrans.ouvrir_repertoire(self.accent, "nom")),
            ("Documents générés", "#0F766E", self.ouvrir_historique),
            ("Ouvrir un fichier…", "#6D28D9", self.ouvrir_document),
            ("Sauvegarder mes données", "#D9480F", self._sauvegarder),
            ("Restaurer une sauvegarde", "#C2255C", self._restaurer),
            ("Code de verrouillage", "#78716C", self._gerer_code),
        ])

    def _sauvegarder(self):
        try:
            chemin = outils.sauvegarder(moteur.DOSSIER_SORTIES)
        except Exception as e:
            self._show_dialog("Sauvegarde impossible", str(e))
            return
        ok, message = partager_fichier(chemin, "application/zip")
        self._show_dialog("Sauvegarde créée", f"{chemin.name}\n{message or chemin}\n\n"
                          "Gardez ce fichier en lieu sûr (Drive, WhatsApp, ordinateur).")

    def _restaurer(self):
        if PLATFORM == "android":
            try:
                choisir_sauvegarde(Path(self.user_data_dir) / "restauration.zip", self._restaurer_fichier,
                                   lambda m: self._show_dialog("Restauration impossible", m))
            except Exception as e:
                self._show_dialog("Restauration impossible", str(e))
            return
        gestionnaire = MDFileManager(exit_manager=lambda *a: gestionnaire.close(), ext=[".zip"],
                                     select_path=lambda p: self._restaurer_fichier(p, gestionnaire))
        debut = outils.dossier_sauvegardes()
        gestionnaire.show(str(debut if debut.exists() else Path(self.user_data_dir)))

    def _restaurer_fichier(self, chemin, gestionnaire=None):
        if gestionnaire:
            gestionnaire.close()
        try:
            docs, noms = outils.restaurer(Path(chemin), moteur.DOSSIER_SORTIES)
        except Exception as e:
            self._show_dialog("Restauration impossible", str(e))
            return
        self._show_dialog("Restauration terminée", f"{docs} document(s) et {noms} nom(s) ajoutés.")

    # ---- code de verrouillage
    def _code_actuel(self):
        try:
            return self._settings.get("verrou").get("hash", "")
        except KeyError:
            return ""

    def _verrou_demarrage(self, *_):
        if self._code_actuel() and not getattr(self, "_verrouille", False):
            self._verrouille = True
            self._demander_code("Application verrouillée", "OUVRIR", annulable=False,
                                apres=lambda: setattr(self, "_verrouille", False))

    def _demander_code(self, titre, bouton, annulable, apres):
        def valider(code):
            if outils.hacher_code(code) == self._code_actuel():
                apres()
                return ""
            return "Code incorrect."
        ecrans.saisir_code(self.accent, titre, bouton, valider, annulable=annulable)

    def _gerer_code(self):
        if self._code_actuel():
            def retirer():
                self._settings.delete("verrou")
                self._toast("Code de verrouillage retiré.")
            self._demander_code("Retirer le code", "RETIRER", True, retirer)
        else:
            def definir(code):
                if len(code) < 4 or not code.isdigit():
                    return "Au moins 4 chiffres."
                self._settings.put("verrou", hash=outils.hacher_code(code))
                self._toast("Code activé : il sera demandé à chaque ouverture.")
                return ""
            ecrans.saisir_code(self.accent, "Choisir un code", "ACTIVER", definir,
                               consigne="4 chiffres minimum. Si vous l'oubliez, il faudra réinstaller l'app.")

    def _select_file(self, path):
        self._close_file_manager()
        try:
            meta = moteur.charger_meta(Path(path))
        except Exception as e:
            self._show_dialog("Chargement impossible", str(e))
            return
        type_doc = str(meta.get("type", ""))
        if type_doc not in TYPES_UI:
            self._show_dialog("Chargement impossible", f"Type inconnu: {type_doc}")
            return
        self._select_type(type_doc, valeurs=meta.get("saisie") or {}, inclure=meta.get("inclure") or None)
        self._set_status(f"Document chargé : {Path(path).name}. Modifiez puis générez.")


if __name__ == "__main__":
    AutorisationsApp().run()
