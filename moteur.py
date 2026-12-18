from __future__ import annotations
"""Moteur de génération (Android/desktop).

Responsabilités:
- valider/normaliser les saisies
- construire le document Word depuis `ressources/entete.docx`
- sauvegarder le .docx + .json (pour rechargement/correction)
- ne PAS convertir en PDF sur Android
"""
import copy
import datetime as dt
import logging
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

from docx import Document
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

from config import DOSSIER_SORTIES, ENTETE, LOG_FICHIER, PLATFORM, RACINE
from modeles import CLE_SIGNATAIRE, SIGNATAIRES, TYPES, Autorisation, Champ
from stockage import charger_meta, lister_enregistrements, sauvegarder_meta


def _logger() -> logging.Logger:
    logger = logging.getLogger("generateur_autorisations_android")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    try:
        DOSSIER_SORTIES.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(LOG_FICHIER, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
    except Exception:
        logger.addHandler(logging.NullHandler())
    return logger


JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre")


class ErreurSaisie(ValueError):
    def __init__(self, cle: str, message: str):
        super().__init__(message)
        self.cle = cle


class ErreurModele(FileNotFoundError):
    pass


def date_longue(d: dt.date, avec_jour: bool) -> str:
    jour = "1er" if d.day == 1 else str(d.day)
    texte = f"{jour} {MOIS[d.month - 1]} {d.year}"
    return f"{JOURS[d.weekday()]} {texte}" if avec_jour else texte


def _lire_date(brut: str) -> dt.date:
    m = re.fullmatch(r"(\d{1,2})\s*[/\-. ]\s*(\d{1,2})\s*[/\-. ]\s*(\d{4})", brut)
    if not m:
        raise ValueError("date attendue au format JJ/MM/AAAA")
    jour, mois, annee = map(int, m.groups())
    try:
        return dt.date(annee, mois, jour)
    except ValueError:
        raise ValueError("cette date n'existe pas") from None


def _formater_telephone(brut: str) -> str:
    chiffres = re.sub(r"\D", "", brut)
    if len(chiffres) == 10:
        return " ".join(chiffres[i:i + 2] for i in range(0, 10, 2))
    if 8 <= len(chiffres) <= 15:
        return " ".join(chiffres[i:i + 2] for i in range(0, len(chiffres), 2))
    raise ValueError("numéro invalide (8 à 15 chiffres attendus)")


def _casse_prenoms(brut: str) -> str:
    return brut.title() if brut.isupper() or brut.islower() else brut


def valeur_par_defaut(champ: Champ) -> str:
    if champ.genre == "date" and champ.defaut == "aujourdhui":
        return dt.date.today().strftime("%d/%m/%Y")
    if champ.genre == "choix" and not champ.defaut and champ.options:
        return champ.options[0]
    return champ.defaut


def _nettoyer(champ: Champ, brut: str):
    brut = " ".join((brut or "").split())
    if not brut:
        if champ.facultatif:
            return ""
        raise ValueError("ce champ est obligatoire")
    if len(brut) > 120:
        raise ValueError("valeur trop longue (120 caractères max.)")
    if champ.genre == "nom":
        if not re.search(r"[A-Za-zÀ-ÖØ-öø-ÿ]", brut):
            raise ValueError("nom invalide")
        return brut.upper()
    if champ.genre == "prenoms":
        if not re.search(r"[A-Za-zÀ-ÖØ-öø-ÿ]", brut):
            raise ValueError("prénom invalide")
        return _casse_prenoms(brut)
    if champ.genre == "telephone":
        return _formater_telephone(brut)
    if champ.genre == "date":
        return _lire_date(brut)
    if champ.genre == "choix":
        for option in champ.options:
            if option.casefold() == brut.casefold():
                return option
        raise ValueError("choisir une valeur de la liste")
    return brut


def valider_champ(champ: Champ, brut: str):
    try:
        return _nettoyer(champ, brut)
    except ValueError as e:
        raise ErreurSaisie(champ.cle, f"{champ.libelle} : {e}") from None


def valider(auto: Autorisation, saisie: dict) -> dict:
    return {c.cle: valider_champ(c, saisie.get(c.cle, "")) for c in auto.champs}


def _contexte(auto: Autorisation, v: dict) -> dict:
    feminin = v["civilite"] != "Monsieur"
    ctx = {
        **{k: x for k, x in v.items() if not isinstance(x, dt.date)},
        "autorite": auto.autorite,
        "nom_complet": f"{v['nom']} {v['prenoms']}",
        "interesse": "L’intéressée" if feminin else "L’intéressé",
        "fem": "e" if feminin else "",
        **auto.deriver(v),
    }
    for cle, valeur in v.items():
        if isinstance(valeur, dt.date):
            ctx[cle] = date_longue(valeur, avec_jour=(cle != "date_signature"))
    return ctx


# --- Construction Word (XML) ---
_POLICE = ('<w:rFonts w:ascii="Times New Roman" w:eastAsia="Times New Roman" '
           'w:hAnsi="Times New Roman" w:cs="Times New Roman"/>')


def _run(texte: str, taille: int, gras=False, italique=False) -> str:
    props = (_POLICE + ("<w:b/><w:bCs/>" if gras else "") + ("<w:i/><w:iCs/>" if italique else "")
             + f'<w:sz w:val="{taille}"/><w:szCs w:val="{taille}"/><w:lang w:eastAsia="fr-FR"/>')
    return (f'<w:r><w:rPr>{props}</w:rPr>'
            f'<w:t xml:space="preserve">{escape(texte)}</w:t></w:r>')


def _tab(taille: int, italique=False) -> str:
    props = (_POLICE + ("<w:i/><w:iCs/>" if italique else "")
             + f'<w:sz w:val="{taille}"/><w:szCs w:val="{taille}"/>')
    return f"<w:r><w:rPr>{props}</w:rPr><w:tab/></w:r>"


def _paragraphe(ppr: str, runs: str = "") -> object:
    return parse_xml(f'<w:p {nsdecls("w")}><w:pPr>{ppr}</w:pPr>{runs}</w:p>')


def _segments(modele: str, ctx: dict):
    for i, morceau in enumerate(modele.split("**")):
        if morceau:
            yield morceau.format(**ctx), i % 2 == 1


def _vide(taille=26, interligne=240, gauche=0, centre=False) -> object:
    ind = f'<w:ind w:left="{gauche}"/>' if gauche else ""
    jc = '<w:jc w:val="center"/>' if centre else ""
    return _paragraphe(
        f'<w:spacing w:after="0" w:line="{interligne}" w:lineRule="auto"/>{ind}{jc}'
        f'<w:rPr>{_POLICE}<w:sz w:val="{taille}"/><w:szCs w:val="{taille}"/></w:rPr>')


def _elements(auto: Autorisation, v: dict, ctx: dict) -> list:
    sig = SIGNATAIRES[v["signataire"]]
    numero = v["numero"] or " " * 8
    els = []

    els.append(_paragraphe(
        '<w:spacing w:after="0" w:line="240" w:lineRule="auto"/><w:jc w:val="both"/>',
        _run(f"N°12E/{numero}{auto.reference}", 28)))
    els.append(_vide(28, 276))
    els.append(_paragraphe(
        '<w:pStyle w:val="Titre"/><w:jc w:val="center"/>',
        _run(auto.titre, 40, gras=True)))
    els.append(_vide(4, 276, centre=True))

    for modele in auto.paragraphes:
        runs = "".join(_run(t, 28, gras=g) for t, g in _segments(modele, ctx))
        els.append(_paragraphe(
            '<w:pStyle w:val="Sansinterligne"/>'
            '<w:spacing w:before="240" w:after="240" w:line="276" w:lineRule="auto"/>'
            '<w:ind w:firstLine="709"/><w:jc w:val="both"/>', runs))

    els.append(_paragraphe(
        '<w:spacing w:after="120" w:line="240" w:lineRule="auto"/>'
        '<w:ind w:left="3062" w:firstLine="1191"/>',
        _run(f"Djidja, le {ctx['date_signature']}", 26)))
    for ligne in sig.lignes:
        els.append(_paragraphe(
            '<w:spacing w:after="0" w:line="240" w:lineRule="auto"/><w:ind w:left="5664"/>'
            '<w:contextualSpacing/>', _run(ligne, 26, italique=True)))
    for _ in range(3 if sig.lignes else 4):
        els.append(_vide(26, 240))
    els.append(_paragraphe(
        '<w:spacing w:after="0" w:line="240" w:lineRule="auto"/>'
        '<w:ind w:left="3540" w:firstLine="708"/><w:contextualSpacing/><w:jc w:val="center"/>',
        _run(sig.nom, 26, gras=True)))

    els.append(_paragraphe(
        '<w:pStyle w:val="Sansinterligne"/>', _run("Ampliations :", 20, gras=True)))
    for modele in auto.ampliations:
        els.append(_paragraphe(
            '<w:pStyle w:val="Sansinterligne"/>'
            '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>'
            '<w:tabs><w:tab w:val="right" w:leader="dot" w:pos="3700"/></w:tabs>'
            '<w:ind w:left="142" w:hanging="142"/>',
            _run(modele.format(**ctx), 20, italique=True) + _tab(20, True)
            + _run("01", 20, italique=True)))
    return els


def _slug(texte: str) -> str:
    texte = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", texte).strip("-") or "document"


def _chemin_libre(base: Path) -> Path:
    chemin, n = base, 2
    while chemin.exists():
        chemin = base.with_name(f"{base.stem}_{n}{base.suffix}")
        n += 1
    return chemin


def verifier_modele() -> None:
    if not ENTETE.exists():
        raise ErreurModele(
            f"Le modèle d'en-tête est introuvable : {ENTETE}. "
            "Placez le fichier ressources/entete.docx dans l'application."
        )


def _charger_document() -> Document:
    verifier_modele()
    return Document(str(ENTETE))


@dataclass
class Resultat:
    docx: Path
    pdf: Path | None
    pdf_demande: bool
    pdf_erreur: str | None = None
    meta: Path | None = None


def generer(type_cle: str, saisie: dict, avec_pdf: bool = True,
            dossier: Path | None = None) -> Resultat:
    dossier = Path(dossier) if dossier else DOSSIER_SORTIES
    auto = TYPES[type_cle]
    v = valider(auto, saisie)
    ctx = _contexte(auto, v)

    doc = _charger_document()
    fin = doc.element.body.sectPr
    for el in _elements(auto, v, ctx):
        fin.addprevious(el)
    doc.core_properties.title = auto.titre
    doc.core_properties.author = "Mairie de Djidja"

    dossier.mkdir(parents=True, exist_ok=True)
    nom = f"{auto.prefixe_fichier}_{_slug(ctx['nom_complet'])}_{v['date_signature']:%Y-%m-%d}.docx"
    chemin = _chemin_libre(dossier / nom)
    doc.save(str(chemin))

    pdf, pdf_erreur = (None, "Conversion PDF non disponible sur Android dans cette version.") if (avec_pdf and PLATFORM == "android") else (None, None)
    meta = {
        "version": 1,
        "type": type_cle,
        "inclure": [type_cle],
        "saisie": dict(saisie),
        "docx": chemin.name,
        "pdf": pdf.name if pdf else None,
        "cree_le": dt.datetime.now().isoformat(timespec="seconds"),
    }
    meta_path = sauvegarder_meta(chemin, meta)
    _logger().info("Document généré: %s (pdf=%s)", chemin, bool(pdf))
    return Resultat(chemin, pdf, avec_pdf, pdf_erreur, meta_path)


# Ensemble
_ATTRIBUTS_UNIQUES = {"paraId", "textId", "anchorId", "editId"}


def _page_suivante(modele, compteur: list):
    el = copy.deepcopy(modele)
    for sous in el.iter():
        if not isinstance(sous.tag, str):
            continue
        for attribut in list(sous.attrib):
            if attribut.rsplit("}", 1)[-1] in _ATTRIBUTS_UNIQUES:
                del sous.attrib[attribut]
        if sous.tag.rsplit("}", 1)[-1] == "docPr":
            compteur[0] += 1
            sous.set("id", str(compteur[0]))
    ppr = el.find(f'{{{el.nsmap["w"]}}}pPr')
    if ppr is None:
        ppr = parse_xml(f'<w:pPr {nsdecls("w")}/>')
        el.insert(0, ppr)
    saut = parse_xml(f'<w:pageBreakBefore {nsdecls("w")}/>')
    style = ppr.find(f'{{{el.nsmap["w"]}}}pStyle')
    ppr.insert(0 if style is None else 1, saut)
    return el


def _saisie_pour(cle: str, saisie: dict) -> dict:
    s = dict(saisie)
    s["numero"] = saisie.get(f"numero_{cle}", "")
    s["signataire"] = saisie.get(CLE_SIGNATAIRE[cle], "")
    if cle == "inhumation" and not (saisie.get("date_inhumation") or "").strip():
        s["date_inhumation"] = saisie.get("date_retrait", "")
    return s


def generer_ensemble(saisie: dict, inclure=("retrait", "inhumation", "manifestation"),
                     avec_pdf: bool = True, dossier: Path | None = None) -> Resultat:
    dossier = Path(dossier) if dossier else DOSSIER_SORTIES
    inclure = tuple(cle for cle in inclure if cle in TYPES)
    if not inclure:
        raise ErreurSaisie("inclure", "Sélectionnez au moins une autorisation à générer.")

    doc = _charger_document()
    corps = doc.element.body
    fin = corps.sectPr
    entetes = list(corps)[2:4]
    compteur = [1000]
    premier = None

    for rang, cle in enumerate(inclure):
        auto = TYPES[cle]
        try:
            v = valider(auto, _saisie_pour(cle, saisie))
        except ErreurSaisie as e:
            cle_form = {"numero": f"numero_{cle}",
                        "signataire": CLE_SIGNATAIRE[cle]}.get(e.cle, e.cle)
            raise ErreurSaisie(cle_form, str(e)) from None
        ctx = _contexte(auto, v)
        premier = premier or (ctx, v)
        if rang:
            if len(entetes) >= 2:
                for i, modele in enumerate(entetes):
                    el = _page_suivante(modele, compteur)
                    if i:
                        pb = el.pPr.find(f'{{{el.nsmap["w"]}}}pageBreakBefore')
                        if pb is not None:
                            el.pPr.remove(pb)
                    fin.addprevious(el)
            else:
                fin.addprevious(_paragraphe('<w:rPr></w:rPr><w:sectPr/>'))
        for el in _elements(auto, v, ctx):
            fin.addprevious(el)

    if premier is None:
        raise ErreurSaisie("inclure", "Aucune autorisation valide à générer.")

    ctx, v = premier
    doc.core_properties.title = "Autorisations"
    doc.core_properties.author = "Mairie de Djidja"
    dossier.mkdir(parents=True, exist_ok=True)
    nom = f"Autorisations_{_slug(ctx['nom_complet'])}_{v['date_signature']:%Y-%m-%d}.docx"
    chemin = _chemin_libre(dossier / nom)
    doc.save(str(chemin))

    pdf, pdf_erreur = (None, "Conversion PDF non disponible sur Android dans cette version.") if (avec_pdf and PLATFORM == "android") else (None, None)
    meta = {
        "version": 1,
        "type": "ensemble",
        "inclure": list(inclure),
        "saisie": dict(saisie),
        "docx": chemin.name,
        "pdf": pdf.name if pdf else None,
        "cree_le": dt.datetime.now().isoformat(timespec="seconds"),
    }
    meta_path = sauvegarder_meta(chemin, meta)
    _logger().info("Document ensemble généré: %s (types=%s pdf=%s)", chemin, ",".join(inclure), bool(pdf))
    return Resultat(chemin, pdf, avec_pdf, pdf_erreur, meta_path)
