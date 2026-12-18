from __future__ import annotations

"""Partage / ouverture de fichiers sur Android.

Séparé de l'UI pour simplifier les corrections.
"""
from pathlib import Path

from config import PLATFORM
from stockage import copier_vers_telechargements


def partager_docx(chemin: Path) -> tuple[bool, str]:
    """Partage un .docx sur Android. Retourne (ok, message).

    Sur desktop: ne fait rien.
    """
    chemin = Path(chemin)
    if PLATFORM != "android":
        return False, ""

    try:
        from jnius import autoclass, cast  # type: ignore

        PythonActivity = autoclass('org.kivy.android.PythonActivity')
        Intent = autoclass('android.content.Intent')
        File = autoclass('java.io.File')
        FileProvider = autoclass('androidx.core.content.FileProvider')

        context = PythonActivity.mActivity
        file_obj = File(str(chemin))
        authority = context.getPackageName() + '.fileprovider'
        uri = FileProvider.getUriForFile(context, authority, file_obj)

        intent = Intent(Intent.ACTION_SEND)
        intent.setType("application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        intent.putExtra(Intent.EXTRA_STREAM, uri)
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)

        chooser = Intent.createChooser(intent, cast('java.lang.CharSequence', 'Partager le document'))
        context.startActivity(chooser)
        return True, "Partage ouvert."
    except Exception:
        copie = copier_vers_telechargements(chemin)
        if copie:
            return True, f"Fichier copié dans {copie}"
        return False, "Partage Android indisponible sur cet appareil/build."
