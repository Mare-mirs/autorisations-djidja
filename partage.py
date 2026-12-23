from __future__ import annotations

"""Partage et import de fichiers sur Android.

Pas besoin de FileProvider : le fichier est publié dans « Download » (MediaStore,
Android 10+), puis son adresse content:// est donnée au menu de partage
(WhatsApp, e-mail, Drive...). La copie reste dans Download même après
désinstallation de l'application.
"""
import os
import shutil
from pathlib import Path

from config import PLATFORM
from stockage import copier_vers_telechargements

MIME_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
DOSSIER_PUBLIC = "AutorisationsMairieDjidja"
_CODE_CHOIX = 4207
_recepteur = None


def _publier(context, chemin: Path, mime: str):
    """Android 10+ : copie le fichier dans Download et retourne son adresse."""
    from jnius import autoclass  # type: ignore

    ContentValues = autoclass("android.content.ContentValues")
    Downloads = autoclass("android.provider.MediaStore$Downloads")
    valeurs = ContentValues()
    valeurs.put("_display_name", chemin.name)
    valeurs.put("mime_type", mime)
    valeurs.put("relative_path", "Download/" + DOSSIER_PUBLIC)
    resolver = context.getContentResolver()
    uri = resolver.insert(Downloads.EXTERNAL_CONTENT_URI, valeurs)
    fd = resolver.openFileDescriptor(uri, "w").detachFd()
    with os.fdopen(fd, "wb") as sortie, open(chemin, "rb") as entree:
        shutil.copyfileobj(entree, sortie)
    return uri


def partager_fichier(chemin: Path, mime: str = MIME_DOCX) -> tuple[bool, str]:
    """Partage un fichier sur Android. Retourne (ok, message). Desktop: ne fait rien."""
    chemin = Path(chemin)
    if PLATFORM != "android":
        return False, ""

    emplacement = ""
    try:
        from jnius import autoclass, cast  # type: ignore

        context = autoclass("org.kivy.android.PythonActivity").mActivity
        Intent = autoclass("android.content.Intent")
        String = autoclass("java.lang.String")

        if autoclass("android.os.Build$VERSION").SDK_INT >= 29:
            uri = _publier(context, chemin, mime)
        else:
            from android.permissions import Permission, check_permission, request_permissions  # type: ignore

            if not check_permission(Permission.WRITE_EXTERNAL_STORAGE):
                request_permissions([Permission.WRITE_EXTERNAL_STORAGE])
                return False, "Autorisez l'accès au stockage, puis touchez de nouveau le bouton."
            copie = copier_vers_telechargements(chemin)
            if not copie:
                return False, "Copie dans Download impossible."
            StrictMode = autoclass("android.os.StrictMode")
            Builder = autoclass("android.os.StrictMode$VmPolicy$Builder")
            StrictMode.setVmPolicy(Builder().build())
            uri = autoclass("android.net.Uri").fromFile(autoclass("java.io.File")(str(copie)))
        emplacement = f"Copie enregistrée dans Download/{DOSSIER_PUBLIC}."

        intent = Intent(Intent.ACTION_SEND)
        intent.setType(mime)
        intent.putExtra(Intent.EXTRA_STREAM, cast("android.os.Parcelable", uri))
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        titre = cast("java.lang.CharSequence", String("Partager le document"))
        context.startActivity(Intent.createChooser(intent, titre))
        return True, emplacement
    except Exception as e:
        if emplacement:
            return False, emplacement + " Le menu de partage n'a pas pu s'ouvrir."
        return False, f"Partage impossible : {e}"


def partager_docx(chemin: Path) -> tuple[bool, str]:
    return partager_fichier(chemin, MIME_DOCX)


def choisir_sauvegarde(destination: Path, on_fichier, on_erreur) -> None:
    """Ouvre le sélecteur Android et copie le .zip choisi vers `destination`."""
    global _recepteur
    from android import activity  # type: ignore
    from jnius import autoclass  # type: ignore
    from kivy.clock import Clock

    context = autoclass("org.kivy.android.PythonActivity").mActivity
    Intent = autoclass("android.content.Intent")

    def resultat(code, statut, data):
        if code != _CODE_CHOIX:
            return
        activity.unbind(on_activity_result=resultat)
        if statut != -1 or data is None:  # -1 = Activity.RESULT_OK
            return
        try:
            fd = context.getContentResolver().openFileDescriptor(data.getData(), "r").detachFd()
            destination.parent.mkdir(parents=True, exist_ok=True)
            with os.fdopen(fd, "rb") as entree, open(destination, "wb") as sortie:
                shutil.copyfileobj(entree, sortie)
        except Exception as e:
            Clock.schedule_once(lambda dt, m=str(e): on_erreur(m))
            return
        Clock.schedule_once(lambda dt: on_fichier(destination))

    if _recepteur:
        activity.unbind(on_activity_result=_recepteur)
    _recepteur = resultat
    activity.bind(on_activity_result=resultat)
    intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
    intent.addCategory(Intent.CATEGORY_OPENABLE)
    intent.setType("*/*")
    context.startActivityForResult(intent, _CODE_CHOIX)
