from __future__ import annotations
"""Version Android - interface Kivy/KivyMD.

UI uniquement. La logique métier est dans:
- modeles.py  (textes/champs/signataires)
- moteur.py   (validation + génération Word + meta JSON)
- stockage.py (lecture meta / copies)
- partage.py  (partage Android)
"""

from pathlib import Path

from kivy.lang import Builder
from kivy.metrics import dp
from kivy.properties import StringProperty
from kivy.storage.jsonstore import JsonStore

from kivymd.app import MDApp
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard
from kivymd.uix.button import MDFlatButton
from kivymd.uix.dialog import MDDialog
from kivymd.uix.filemanager import MDFileManager
from kivymd.uix.label import MDLabel
from kivymd.uix.menu import MDDropdownMenu
from kivymd.uix.pickers import MDDatePicker
from kivymd.uix.snackbar import Snackbar
from kivymd.uix.textfield import MDTextField

import moteur
from modeles import AUTORISATIONS, ENSEMBLE, TYPES
from partage import partager_docx


INTERFACES = {
    "djidja": {
        "label": "Vert Djidja",
        "background": "#f4f5f7",
        "primary": "#0f4d2e",
        "action": "#0f6e4f",
        "surface": "#ffffff",
        "text": "#1d2b22",
        "muted": "#68756d",
        "accent": "#0f6e4f",
        "hero": "#0f4d2e",
        "hero_kicker": "#d8f3df",
        "hero_text": "#ffffff",
        "hero_muted": "#e7f3ea",
        "highlight": "#FCD116",
        "highlight_surface": "#fff8df",
        "border": "#d5e0d7",
        "sections": ("#0f6e4f", "#1d4ed8", "#b45309", "#7c3aed", "#0e7490", "#008751"),
        "dark": False,
    },
    "benin": {
        "label": "Tricolore Bénin",
        "background": "#f4f7f5",
        "primary": "#006b40",
        "action": "#008751",
        "surface": "#ffffff",
        "text": "#1d2b22",
        "muted": "#68756d",
        "accent": "#008751",
        "hero": "#006b40",
        "hero_kicker": "#d5f2e3",
        "hero_text": "#ffffff",
        "hero_muted": "#e7f3ea",
        "highlight": "#FCD116",
        "highlight_surface": "#fff8df",
        "border": "#d5e0d7",
        "sections": ("#008751", "#FCD116", "#E8112D", "#008751", "#E8112D", "#FCD116"),
        "dark": False,
    },
    "dore": {
        "label": "Doré",
        "background": "#fffbeb",
        "primary": "#78350f",
        "action": "#b45309",
        "surface": "#ffffff",
        "text": "#422006",
        "muted": "#8a6b45",
        "accent": "#92400e",
        "hero": "#78350f",
        "hero_kicker": "#fde68a",
        "hero_text": "#ffffff",
        "hero_muted": "#fef3c7",
        "highlight": "#FCD116",
        "highlight_surface": "#fef3c7",
        "border": "#ead9b5",
        "sections": ("#b45309", "#ca8a04", "#0f6e4f", "#b45309", "#1d4ed8", "#ca8a04"),
        "dark": False,
    },
    "nuit": {
        "label": "Nuit",
        "background": "#0b1220",
        "primary": "#101a2b",
        "action": "#34d399",
        "surface": "#151e2e",
        "text": "#e5eaf3",
        "muted": "#a7b3c8",
        "accent": "#6ee7b7",
        "hero": "#101a2b",
        "hero_kicker": "#a7f3d0",
        "hero_text": "#ffffff",
        "hero_muted": "#d1fae5",
        "highlight": "#facc15",
        "highlight_surface": "#3a2a1b",
        "border": "#263147",
        "sections": ("#34d399", "#60a5fa", "#fb923c", "#a78bfa", "#22d3ee", "#facc15"),
        "dark": True,
    },
}


class AdaptiveCard(MDCard):
    """MDCard dont la hauteur suit son contenu (adaptive_height n'existe pas sur MDCard)."""

    def __init__(self, **kwargs):
        kwargs.pop("adaptive_height", None)
        super().__init__(**kwargs)
        self.size_hint_y = None
        self.height = self.minimum_height
        self.bind(minimum_height=self.setter("height"))


class FieldRow(MDBoxLayout):
    """Une ligne de formulaire (libellé + champ + action optionnelle)."""

    def __init__(self, champ, value="", on_pick_date=None, on_pick_choice=None, **kwargs):
        super().__init__(orientation="vertical", adaptive_height=True, spacing="5dp", **kwargs)
        self.champ = champ

        label = champ.libelle
        if champ.genre == "date":
            label += "  ·  JJ/MM/AAAA"
        if champ.facultatif:
            label += "  ·  FACULTATIF"

        self.add_widget(
            MDLabel(
                text=label,
                adaptive_height=True,
                bold=True,
                font_size="13sp",
                theme_text_color="Custom",
                text_color=MDApp.get_running_app().text_color,
            )
        )

        row = MDBoxLayout(orientation="horizontal", adaptive_height=True, spacing="8dp")
        app = MDApp.get_running_app()
        self.input = MDTextField(text=value, hint_text=champ.aide or "", mode="rectangle")
        self.input.font_size = "15sp"
        self.input.text_color_normal = app.text_color
        self.input.text_color_focus = app.text_color
        self.input.hint_text_color = app.muted_color
        self.input.line_color_normal = app.border_color
        self.input.line_color_focus = app.action_color
        self.input.helper_text = champ.aide or ""
        self.input.helper_text_mode = "on_focus"
        row.add_widget(self.input)

        if champ.genre == "date":
            from kivymd.uix.button import MDIconButton

            row.add_widget(
                MDIconButton(
                    icon="calendar",
                    theme_icon_color="Custom",
                    icon_color=app.action_color,
                    on_release=lambda *_: on_pick_date(champ.cle),
                )
            )
        if champ.genre == "choix":
            from kivymd.uix.button import MDIconButton

            row.add_widget(
                MDIconButton(
                    icon="menu-down",
                    theme_icon_color="Custom",
                    icon_color=app.action_color,
                    on_release=lambda *_: on_pick_choice(champ.cle),
                )
            )

        self.add_widget(row)

    def get_value(self) -> str:
        return self.input.text

    def set_value(self, value) -> None:
        self.input.text = "" if value is None else str(value)


class AutorisationsApp(MDApp):
    status_text = StringProperty("Prêt.")
    type_label = StringProperty("Retrait de corps")
    background_color = StringProperty("#f4f5f7")
    primary_color = StringProperty("#0f4d2e")
    action_color = StringProperty("#0f6e4f")
    surface_color = StringProperty("#ffffff")
    text_color = StringProperty("#1d2b22")
    muted_color = StringProperty("#68756d")
    accent_color = StringProperty("#0f6e4f")
    hero_color = StringProperty("#0f4d2e")
    hero_kicker_color = StringProperty("#d8f3df")
    hero_text_color = StringProperty("#ffffff")
    hero_muted_color = StringProperty("#e7f3ea")
    highlight_color = StringProperty("#FCD116")
    highlight_surface = StringProperty("#fff8df")
    border_color = StringProperty("#d5e0d7")

    def build(self):
        try:
            return self._build_ui()
        except Exception:
            import traceback
            from kivy.uix.label import Label
            from kivy.uix.scrollview import ScrollView

            texte = "ERREUR AU DEMARRAGE (envoyer une capture d'ecran)\n\n" + traceback.format_exc()
            vue = ScrollView()
            label = Label(text=texte, size_hint_y=None, font_size="11sp", halign="left", valign="top", color=(0, 0, 0, 1))
            label.bind(width=lambda *_: setattr(label, "text_size", (label.width - 20, None)))
            label.bind(texture_size=lambda *_: setattr(label, "height", label.texture_size[1] + 20))
            vue.add_widget(label)
            return vue

    def _build_ui(self):
        self.title = "Autorisations Mairie Djidja"
        self.theme_cls.primary_palette = "Green"
        self.theme_cls.theme_style = "Light"
        self.theme_cls.material_style = "M3"

        self._fields: dict[str, FieldRow] = {}
        self._checks = {}
        self._type_key = "retrait"
        self._dialog = None
        self._menu = None
        self._interface_menu = None
        self._file_manager = None
        self._pending_date_key = None
        self._section_accents = INTERFACES["djidja"]["sections"]

        settings_dir = Path(self.user_data_dir)
        settings_dir.mkdir(parents=True, exist_ok=True)
        self._settings = JsonStore(str(settings_dir / "preferences.json"))
        try:
            interface_key = self._settings.get("interface").get("theme", "djidja")
        except KeyError:
            interface_key = "djidja"
        self._apply_interface(interface_key)

        kv_path = Path(__file__).resolve().parent / "ui.kv"
        self.root = Builder.load_file(str(kv_path))
        self._build_type_menu()
        self._build_include_checks()
        self._build_form()
        return self.root

    # ---------------- UI helpers ----------------
    def _toast(self, text: str) -> None:
        try:
            Snackbar(text=text, duration=3).open()
        except Exception:
            self._set_status(text)

    def _show_dialog(self, title: str, text: str) -> None:
        if self._dialog:
            try:
                self._dialog.dismiss()
            except Exception:
                pass
        self._dialog = MDDialog(
            title=title,
            text=text,
            buttons=[MDFlatButton(text="OK", on_release=lambda *_: self._dialog.dismiss())],
        )
        self._dialog.open()

    def _set_status(self, text: str) -> None:
        self.status_text = text
        label = self.root.ids.get("status_label")
        if label:
            label.text = text

    # ---------------- Menus / selectors ----------------
    def _apply_interface(self, key: str) -> None:
        theme = INTERFACES.get(key, INTERFACES["djidja"])
        self._interface_key = key if key in INTERFACES else "djidja"
        self.background_color = theme["background"]
        self.primary_color = theme["primary"]
        self.action_color = theme["action"]
        self.surface_color = theme["surface"]
        self.text_color = theme["text"]
        self.muted_color = theme["muted"]
        self.accent_color = theme["accent"]
        self.hero_color = theme["hero"]
        self.hero_kicker_color = theme["hero_kicker"]
        self.hero_text_color = theme["hero_text"]
        self.hero_muted_color = theme["hero_muted"]
        self.highlight_color = theme["highlight"]
        self.highlight_surface = theme["highlight_surface"]
        self.border_color = theme["border"]
        self._section_accents = theme["sections"]
        self.theme_cls.theme_style = "Dark" if theme["dark"] else "Light"

    def open_interface_menu(self) -> None:
        items = [
            {
                "text": theme["label"],
                "viewclass": "OneLineListItem",
                "on_release": lambda x=key: self._select_interface(x),
            }
            for key, theme in INTERFACES.items()
        ]
        self._interface_menu = MDDropdownMenu(
            caller=self.root.ids.interface_button,
            items=items,
            width_mult=4,
        )
        self._interface_menu.open()

    def _select_interface(self, key: str) -> None:
        values = self._collect() if self._fields else {}
        included = {cle: checkbox.active for cle, checkbox in self._checks.items()}
        if self._interface_menu:
            self._interface_menu.dismiss()
        self._apply_interface(key)
        self._settings.put("interface", theme=self._interface_key)
        self._build_include_checks()
        for cle, active in included.items():
            if cle in self._checks:
                self._checks[cle].active = active
        if values:
            self._build_form()
            self._fill(values)
        self._set_status(f"Interface activée : {INTERFACES[self._interface_key]['label']}.")

    def _build_type_menu(self) -> None:
        items = []
        for auto in TYPES.values():
            items.append(
                {
                    "text": auto.menu,
                    "viewclass": "OneLineListItem",
                    "on_release": lambda x=auto.cle, t=auto.menu: self._select_type(x, t),
                }
            )
        items.append(
            {
                "text": "Les trois ensemble",
                "viewclass": "OneLineListItem",
                "on_release": lambda x="ensemble", t="Les trois ensemble": self._select_type(x, t),
            }
        )
        self._type_menu_items = items

    def open_type_menu(self) -> None:
        self._menu = MDDropdownMenu(caller=self.root.ids.type_item, items=self._type_menu_items, width_mult=4)
        self._menu.open()

    def _select_type(self, key: str, label: str) -> None:
        self._type_key = key
        self.type_label = label
        self.root.ids.type_item.text = label
        if self._menu:
            self._menu.dismiss()
        self._build_include_checks()
        self._build_form()

    def _build_include_checks(self) -> None:
        box = self.root.ids.include_box
        box.clear_widgets()
        box.padding = 0
        self._checks = {}
        if self._type_key != "ensemble":
            return
        box.padding = [dp(12)] * 4

        box.add_widget(
            MDLabel(
                text="Autorisations à générer",
                bold=True,
                adaptive_height=True,
                font_size="14sp",
                theme_text_color="Custom",
                text_color=self.accent_color,
            )
        )
        from kivymd.uix.selectioncontrol import MDCheckbox

        for cle in AUTORISATIONS:
            row = MDBoxLayout(orientation="horizontal", adaptive_height=True, spacing="10dp")
            cb = MDCheckbox(size_hint=(None, None), size=("42dp", "42dp"), active=True)
            row.add_widget(cb)
            row.add_widget(
                MDLabel(
                    text=TYPES[cle].menu,
                    adaptive_height=True,
                    font_size="14sp",
                    theme_text_color="Custom",
                    text_color=self.text_color,
                )
            )
            box.add_widget(row)
            self._checks[cle] = cb

    def _iter_fields(self):
        if self._type_key == "ensemble":
            for titre, champs in ENSEMBLE:
                yield titre, list(champs)
        else:
            auto = TYPES[self._type_key]
            yield auto.titre, list(auto.champs)

    def _build_form(self) -> None:
        box = self.root.ids.fields_box
        box.clear_widgets()
        self._fields = {}
        for index, (titre, champs) in enumerate(self._iter_fields(), start=1):
            accent = self._section_accents[(index - 1) % len(self._section_accents)]
            card = AdaptiveCard(
                orientation="vertical",
                padding="0dp",
                radius=[16, 16, 16, 16],
                elevation=1,
                md_bg_color=self.surface_color,
            )
            stripe = MDCard(
                size_hint_y=None,
                height="4dp",
                radius=[2, 2, 0, 0],
                elevation=0,
                md_bg_color=accent,
            )
            card.add_widget(stripe)

            content = MDBoxLayout(
                orientation="vertical",
                adaptive_height=True,
                padding="15dp",
                spacing="12dp",
            )
            content.add_widget(
                MDLabel(
                    text=f"{index:02d}  ·  {titre.upper()}",
                    bold=True,
                    font_size="14sp",
                    adaptive_height=True,
                    theme_text_color="Custom",
                    text_color=accent,
                )
            )
            for champ in champs:
                row = FieldRow(
                    champ,
                    value=moteur.valeur_par_defaut(champ),
                    on_pick_date=self._open_date_picker,
                    on_pick_choice=self._open_choice_menu,
                )
                content.add_widget(row)
                self._fields[champ.cle] = row
            card.add_widget(content)
            box.add_widget(card)

    def _open_date_picker(self, key: str) -> None:
        self._pending_date_key = key
        picker = MDDatePicker()
        picker.bind(on_save=self._on_date_save, on_cancel=lambda *_: None)
        picker.open()

    def _on_date_save(self, instance, value, date_range) -> None:
        key = getattr(self, "_pending_date_key", None)
        if key and key in self._fields:
            self._fields[key].set_value(value.strftime("%d/%m/%Y"))

    def _open_choice_menu(self, key: str) -> None:
        champ = None
        for _, champs in self._iter_fields():
            for c in champs:
                if c.cle == key:
                    champ = c
                    break
        if not champ or not champ.options:
            return

        def _set_choice(v: str) -> None:
            self._fields[key].set_value(v)
            if self._menu:
                self._menu.dismiss()

        items = [{"text": opt, "viewclass": "OneLineListItem", "on_release": lambda x=opt: _set_choice(x)} for opt in champ.options]
        self._menu = MDDropdownMenu(caller=self._fields[key].input, items=items, width_mult=5)
        self._menu.open()

    # ---------------- Data ----------------
    def _collect(self) -> dict:
        return {k: row.get_value() for k, row in self._fields.items()}

    def _fill(self, saisie: dict) -> None:
        for k, v in (saisie or {}).items():
            if k in self._fields:
                self._fields[k].set_value(v)

    # ---------------- Actions ----------------
    def generer(self) -> None:
        saisie = self._collect()
        try:
            dossier = moteur.DOSSIER_SORTIES
            if self._type_key == "ensemble":
                retenues = [cle for cle in AUTORISATIONS if self._checks.get(cle) and self._checks[cle].active]
                if not retenues:
                    self._show_dialog("Aucune autorisation", "Cochez au moins une autorisation à générer.")
                    return
                res = moteur.generer_ensemble(saisie, inclure=retenues, avec_pdf=False, dossier=dossier)
                msg = f"Word créé ({len(retenues)} page(s)) :\n{res.docx}\n\nEnregistrement : {res.meta}"
            else:
                res = moteur.generer(self._type_key, saisie, avec_pdf=False, dossier=dossier)
                msg = f"Word créé :\n{res.docx}\n\nEnregistrement : {res.meta}"

            self._set_status("Document Word créé. Vous pouvez le partager ou le retrouver dans vos fichiers.")
            self._show_dialog(
                "Document généré",
                msg + "\n\nLe PDF n'est pas généré sur Android dans cette version (Word généré).",
            )
            _ok, share_msg = partager_docx(res.docx)
            if share_msg:
                self._toast(share_msg)

        except moteur.ErreurSaisie as e:
            self._show_dialog("Vérifier la saisie", str(e))
        except moteur.ErreurModele as e:
            self._show_dialog("Modèle introuvable", str(e))
        except Exception as e:
            moteur._logger().exception("Erreur génération Android")
            self._show_dialog("Erreur", f"La génération a échoué :\n{e}")

    def ouvrir_document(self) -> None:
        moteur.DOSSIER_SORTIES.mkdir(parents=True, exist_ok=True)
        start = str(moteur.DOSSIER_SORTIES)
        if not self._file_manager:
            self._file_manager = MDFileManager(
                exit_manager=self._close_file_manager,
                select_path=self._select_file,
                ext=[".docx", ".json"],
            )
        self._file_manager.show(start)

    def _close_file_manager(self, *args) -> None:
        if self._file_manager:
            self._file_manager.close()

    def _select_file(self, path: str) -> None:
        self._close_file_manager()
        try:
            meta = moteur.charger_meta(Path(path))
        except Exception as e:
            self._show_dialog("Chargement impossible", str(e))
            return

        type_doc = str(meta.get("type", ""))
        saisie = meta.get("saisie") or {}
        inclure = meta.get("inclure") or []

        if type_doc == "ensemble":
            self._select_type("ensemble", "Les trois ensemble")
            for cle in AUTORISATIONS:
                if cle in self._checks:
                    self._checks[cle].active = cle in inclure
        elif type_doc in TYPES:
            self._select_type(type_doc, TYPES[type_doc].menu)
        else:
            self._show_dialog("Chargement impossible", f"Type inconnu: {type_doc}")
            return

        self._fill(saisie)
        self._set_status(f"Document chargé : {Path(path).name}. Modifiez puis générez.")


if __name__ == "__main__":
    AutorisationsApp().run()
