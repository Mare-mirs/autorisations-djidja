"""Partage et sélection de fichiers sous Android (par l'API Java).

Pas besoin de FileProvider : à partir d'Android 10, le fichier est publié dans
« Download » (MediaStore), puis son adresse content:// est donnée au menu de
partage (WhatsApp, e-mail, Drive…). La copie reste dans Download même après
désinstallation de l'application. Sur les versions antérieures, le fichier est
copié dans Download et partagé par son chemin.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

from autorisations import config

MIME_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MIME_ZIP = "application/zip"
DOSSIER_PUBLIC = "AutorisationsMairieDjidja"
_CODE_CHOIX = 4207     # numéro de demande arbitraire, pour reconnaître la réponse du sélecteur
_recepteur = None      # récepteur d'événement Android du sélecteur de fichier en cours


def partager_fichier(chemin: Path, mime: str = MIME_DOCX) -> tuple[bool, str]:
    """Ouvre le menu de partage d'Android. Renvoie (réussi, message)."""
    chemin = Path(chemin)
    if not chemin.is_file():
        return False, "Fichier introuvable : le document a peut-être été supprimé."
    if not config.EST_ANDROID:
        return False, "Le partage n'est disponible que sur Android."

    message = ""
    try:
        from jnius import autoclass, cast  # type: ignore

        context = autoclass("org.kivy.android.PythonActivity").mActivity
        Intent = autoclass("android.content.Intent")
        String = autoclass("java.lang.String")

        if autoclass("android.os.Build$VERSION").SDK_INT >= 29:
            uri = _publier(context, chemin, mime)
        else:
            uri = _publier_ancien(context, chemin)
        message = f"Copie enregistrée dans Download/{DOSSIER_PUBLIC}."

        intent = Intent(Intent.ACTION_SEND)
        intent.setType(mime)
        intent.putExtra(Intent.EXTRA_STREAM, cast("android.os.Parcelable", uri))
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        titre = cast("java.lang.CharSequence", String(f"Partager {chemin.name}"))
        context.startActivity(Intent.createChooser(intent, titre))
        return True, message
    except Exception as e:
        if message:
            return False, message + " Le menu de partage n'a pas pu s'ouvrir."
        return False, f"Partage impossible : {e}"


def partager_docx(chemin: Path) -> tuple[bool, str]:
    return partager_fichier(chemin, MIME_DOCX)


def partager_sauvegarde(chemin: Path) -> tuple[bool, str]:
    return partager_fichier(chemin, MIME_ZIP)


def _publier(context, chemin: Path, mime: str):
    """Android 10+ : copie le fichier dans Download et renvoie son adresse."""
    from jnius import autoclass  # type: ignore

    ContentValues = autoclass("android.content.ContentValues")
    Downloads = autoclass("android.provider.MediaStore$Downloads")
    valeurs = ContentValues()
    valeurs.put("_display_name", chemin.name)
    valeurs.put("mime_type", mime)
    valeurs.put("relative_path", "Download/" + DOSSIER_PUBLIC)
    resolver = context.getContentResolver()
    uri = resolver.insert(Downloads.EXTERNAL_CONTENT_URI, valeurs)
    if uri is None:
        raise RuntimeError("impossible de créer le fichier dans Download")
    try:
        fd = resolver.openFileDescriptor(uri, "w").detachFd()
        with os.fdopen(fd, "wb") as sortie, open(chemin, "rb") as entree:
            shutil.copyfileobj(entree, sortie)
    except Exception:
        # Ne pas laisser un fichier vide visible dans Download
        try:
            resolver.delete(uri, None, None)
        except Exception:
            pass
        raise
    return uri


def _publier_ancien(context, chemin: Path):
    """Avant Android 10 : copie dans Download et partage par chemin."""
    from android.permissions import Permission, check_permission, request_permissions  # type: ignore
    from jnius import autoclass  # type: ignore

    if not check_permission(Permission.WRITE_EXTERNAL_STORAGE):
        request_permissions([Permission.WRITE_EXTERNAL_STORAGE])
        raise PermissionError("Autorisez l'accès au stockage, puis touchez de nouveau le bouton de partage.")
    copie = copier_dans_download(chemin)
    if copie is None:
        raise OSError("Copie dans Download impossible.")
    StrictMode = autoclass("android.os.StrictMode")
    Builder = autoclass("android.os.StrictMode$VmPolicy$Builder")
    StrictMode.setVmPolicy(Builder().build())
    return autoclass("android.net.Uri").fromFile(autoclass("java.io.File")(str(copie)))


def copier_dans_download(chemin: Path) -> Path | None:
    """Copie le fichier dans Download/<DOSSIER_PUBLIC> (Android), ou None si impossible."""
    try:
        destination = Path("/storage/emulated/0/Download") / DOSSIER_PUBLIC
        destination.mkdir(parents=True, exist_ok=True)
        cible = destination / Path(chemin).name
        shutil.copy2(chemin, cible)
        return cible
    except Exception:
        return None


def choisir_fichier(destination: Path, on_fichier, on_erreur) -> None:
    """Ouvre le sélecteur de fichiers d'Android et copie le fichier choisi vers `destination`.

    L'un des deux callbacks est appelé ensuite (dans le thread de l'interface) ;
    `on_erreur` reçoit le message. Un sélecteur annulé n'appelle rien.
    """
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
        if statut != -1 or data is None:    # -1 = Activity.RESULT_OK
            return
        try:
            fd = context.getContentResolver().openFileDescriptor(data.getData(), "r").detachFd()
            destination.parent.mkdir(parents=True, exist_ok=True)
            with os.fdopen(fd, "rb") as entree, open(destination, "wb") as sortie:
                shutil.copyfileobj(entree, sortie)
        except Exception as e:
            Clock.schedule_once(lambda _dt, m=str(e): on_erreur(m))
            return
        Clock.schedule_once(lambda _dt: on_fichier(destination))

    if _recepteur:
        activity.unbind(on_activity_result=_recepteur)
    _recepteur = resultat
    activity.bind(on_activity_result=resultat)
    intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
    intent.addCategory(Intent.CATEGORY_OPENABLE)
    intent.setType("*/*")
    context.startActivityForResult(intent, _CODE_CHOIX)
