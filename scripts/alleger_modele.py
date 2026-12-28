"""Allège le modèle Word `ressources/entete.docx` sans en changer le rendu.

Le modèle d'origine contient, pour chaque forme dessinée, une prévisualisation
héritée des anciens formats Word (`o:gfxdata`) : plus de 430 Ko de données que
les versions récentes de Word n'utilisent plus, mais que chaque document
généré hérite. Ce script les retire, dédoublonne les images et remet les
propriétés du document au nom de la mairie.

À lancer à la main après une modification du modèle dans Word :
    python scripts/alleger_modele.py
"""
from __future__ import annotations

import hashlib
import re
import shutil
import sys
import zipfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
MODELE = RACINE / "ressources" / "entete.docx"


def alléger(chemin: Path) -> None:
    original = chemin.with_suffix(".docx.original")
    if not original.exists():
        shutil.copy2(chemin, original)
    avant = chemin.stat().st_size
    avec = zipfile.ZipFile(original)
    parties = {n: avec.read(n) for n in avec.namelist()}
    avec.close()

    # 1. Prévisualisations héritées (o:gfxdata) : retirées du document et du pied de page.
    for nom in list(parties):
        if re.fullmatch(r"word/(document|footer\d*|header\d*)\.xml", nom):
            xml = parties[nom].decode("utf-8")
            xml, n = re.subn(r'\s*o:gfxdata="[^"]*"', "", xml)
            if n:
                print(f"  {nom} : {n} prévisualisation(s) retirée(s)")
            parties[nom] = xml.encode("utf-8")

    # 2. Images en double : une seule copie par contenu, relations mises à jour.
    empreintes: dict[str, str] = {}
    doublons: dict[str, str] = {}
    for nom in sorted(parties):
        if nom.startswith("word/media/"):
            h = hashlib.sha256(parties[nom]).hexdigest()
            if h in empreintes:
                doublons[nom] = empreintes[h]
                del parties[nom]
            else:
                empreintes[h] = nom
    if doublons:
        rels = parties["word/_rels/document.xml.rels"].decode("utf-8")
        for ancien, nouveau in doublons.items():
            rels = rels.replace(f'Target="media/{Path(ancien).name}"',
                                f'Target="media/{Path(nouveau).name}"')
            print(f"  {Path(ancien).name} = {Path(nouveau).name} (dédoublonné)")
        parties["word/_rels/document.xml.rels"] = rels.encode("utf-8")
        # Certaines copies ne sont plus référencées : on retire leur type si inutile.
        contenu = parties["[Content_Types].xml"].decode("utf-8")
        for ancien in doublons:
            ext = Path(ancien).suffix.lstrip(".")
            nouveau_ext = Path(doublons[ancien]).suffix.lstrip(".")
            if ext != nouveau_ext and f'Extension="{ext}"' in contenu:
                reste = any(n.endswith(f".{ext}") for n in parties)
                if not reste:
                    contenu = re.sub(r'<Default[^>]*Extension="' + ext + r'"[^>]*/>', "", contenu)
        parties["[Content_Types].xml"] = contenu.encode("utf-8")

    # 3. Propriétés du document : pas de donnée personnelle dans un dépôt public.
    coredns = "{http://schemas.openxmlformats.org/package/2006/metadata/core-properties}"
    dc = "{http://purl.org/dc/elements/1.1/}"
    import xml.etree.ElementTree as ET
    racine = ET.fromstring(parties["docProps/core.xml"])
    for balise, valeur in ((dc + "creator", "Mairie de Djidja"),
                           (coredns + "lastModifiedBy", "Mairie de Djidja")):
        el = racine.find(balise)
        if el is not None:
            el.text = valeur
    parties["docProps/core.xml"] = ET.tostring(racine, xml_declaration=True, encoding="UTF-8")

    # 4. Réécriture du paquet.
    with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED) as z:
        for nom, data in parties.items():
            z.writestr(nom, data)
    après = chemin.stat().st_size
    print(f"  {avant // 1024} Ko -> {après // 1024} Ko")

    # 5. Contrôle : le modèle reste lisible par python-docx.
    from docx import Document
    Document(str(chemin))
    print("  contrôle : le modèle reste lisible par python-docx")


if __name__ == "__main__":
    if not MODELE.is_file():
        sys.exit(f"Modèle introuvable : {MODELE}")
    print(f"Allègement de {MODELE.name} :")
    alléger(MODELE)
