"""Logo de la commune en filigrane, derrière le texte, au centre de chaque page."""
from __future__ import annotations

from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Cm

from autorisations import config

_ANCRE = (
    '<wp:anchor {ns} distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="0" '
    'behindDoc="1" locked="1" layoutInCell="1" allowOverlap="1"><wp:simplePos x="0" y="0"/>'
    '<wp:positionH relativeFrom="page"><wp:align>center</wp:align></wp:positionH>'
    '<wp:positionV relativeFrom="page"><wp:align>center</wp:align></wp:positionV></wp:anchor>'
)


def ajouter(paragraphe) -> None:
    """Ancre l'image pâle assets/filigrane.png à la page de ce paragraphe."""
    run = paragraphe.add_run()
    run.add_picture(str(config.ressource("filigrane.png")), width=Cm(11))
    enligne = run._r.xpath(".//wp:inline")[0]
    ancre = parse_xml(_ANCRE.format(ns=nsdecls("wp")))
    parties = {e.tag.split("}")[1]: e for e in enligne}
    for nom in ("extent", "effectExtent", None, "docPr", "cNvGraphicFramePr", "graphic"):
        if nom is None:
            ancre.append(parse_xml(f"<wp:wrapNone {nsdecls('wp')}/>"))
        elif nom in parties:
            ancre.append(parties[nom])
    enligne.getparent().replace(enligne, ancre)
