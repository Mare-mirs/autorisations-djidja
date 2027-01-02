"""Moteur de génération d'un document.

- `controler` valide et normalise une saisie, en signalant toutes les erreurs ;
- `preparer` calcule le texte d'un document : l'aperçu et le fichier `.docx`
  suivent ainsi exactement le même chemin ;
- `generer` construit le document Word depuis `ressources/entete.docx` et
  l'enregistre avec son `.json` (pour rouvrir et corriger).
"""
from __future__ import annotations

import copy
import datetime as dt
import logging
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from logging.handlers import RotatingFileHandler
from pathlib import Path
from xml.sax.saxutils import escape

from docx import Document
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm

from autorisations import __version__, config
from autorisations.dates import date_longue, lire_date
from autorisations.modeles import AUTORISATIONS, CLE_SIGNATAIRE, SIGNATAIRES, TYPES, Autorisation, Champ
from autorisations.noms_benin import mettre_en_forme
from autorisations.stockage import sauvegarder_meta

MODELE = "entete.docx"


# --------------------------------------------------------------------------
# Erreurs
# --------------------------------------------------------------------------
class ErreurSaisie(ValueError):
    """Un champ est mal renseigné ; `cle` est celui du formulaire."""

    def __init__(self, cle: str, message: str):
        super().__init__(message)
        self.cle = cle


class ErreursSaisie(ValueError):
    """Toutes les erreurs d'un formulaire (une ligne par champ en cause)."""

    def __init__(self, erreurs):
        uniques, vus = [], set()
        for e in erreurs:
            repere = (e.cle, str(e))
            if repere not in vus:
                vus.add(repere)
                uniques.append(e)
        super().__init__("\n".join(f"• {e}" for e in uniques))
        self.erreurs = uniques


class ErreurModele(FileNotFoundError):
    """Le modèle d'en-tête est introuvable ou illisible."""


# --------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------
_LONGUEUR_MAX = 120
# Lettres (accents compris), reliées par une espace, un tiret ou une apostrophe.
_NOM = re.compile(r"^[^\W\d_]+(?:[-'’ .][^\W\d_]+)*\.?$")


def formater_telephone(brut: str) -> str:
    """Numéro béninois à 10 chiffres (« 01 96 73 98 61 »).

    Un numéro international (préfixe `+` ou `00`) est accepté de 8 à 15 chiffres.
    """
    texte = (brut or "").strip()
    chiffres = re.sub(r"\D", "", texte)
    if texte.startswith(("+", "00")):
        if not 8 <= len(chiffres) <= 15:
            raise ValueError("numéro international invalide (8 à 15 chiffres)")
    elif len(chiffres) != 10:
        raise ValueError("numéro invalide : 10 chiffres attendus")
    return " ".join(chiffres[i:i + 2] for i in range(0, len(chiffres), 2))


def valeur_par_defaut(champ: Champ) -> str:
    """Valeur proposée à l'ouverture du formulaire."""
    if champ.genre == "date" and champ.defaut == "aujourdhui":
        return dt.date.today().strftime("%d/%m/%Y")
    if champ.genre == "choix" and not champ.defaut and champ.options:
        return champ.options[0]
    return champ.defaut


def _nettoyer(champ: Champ, brut: str):
    """Valeur retenue pour un champ, ou ValueError avec la raison du refus."""
    texte = " ".join((brut or "").split())
    if not texte:
        if champ.facultatif:
            return ""
        raise ValueError("ce champ est obligatoire")
    if len(texte) > _LONGUEUR_MAX:
        raise ValueError(f"valeur trop longue ({_LONGUEUR_MAX} caractères maximum)")
    genre = champ.genre
    if genre in ("nom", "prenoms"):
        if len(texte) < 2 or not _NOM.fullmatch(texte):
            raise ValueError(f"{'nom' if genre == 'nom' else 'prénom'} invalide "
                             "(lettres, tirets et apostrophes uniquement)")
        return mettre_en_forme(genre, texte)
    if genre == "telephone":
        return formater_telephone(texte)
    if genre == "numero":
        if not re.fullmatch(r"\d{1,6}", texte):
            raise ValueError("numéro invalide (chiffres uniquement)")
        return texte.lstrip("0") or "0"
    if genre == "date":
        return lire_date(texte)
    if genre == "choix":
        for option in champ.options:
            if option.casefold() == texte.casefold():
                return option
        raise ValueError("choisir une valeur de la liste")
    return texte


def valider_champ(champ: Champ, brut: str):
    """Valeur retenue pour un champ ; lève ErreurSaisie si elle est refusée."""
    try:
        return _nettoyer(champ, brut)
    except ValueError as e:
        raise ErreurSaisie(champ.cle, f"{champ.libelle} : {e}") from None


def controler(auto: Autorisation, saisie: dict) -> tuple[dict, list[ErreurSaisie]]:
    """Valide tous les champs d'une autorisation.

    Renvoie les valeurs retenues (une chaîne vide pour un champ refusé) et la
    liste des erreurs, de sorte qu'un formulaire signale tout en une fois.
    """
    valeurs, erreurs = {}, []
    for champ in auto.champs:
        try:
            valeurs[champ.cle] = valider_champ(champ, saisie.get(champ.cle, ""))
        except ErreurSaisie as e:
            valeurs[champ.cle] = ""
            erreurs.append(e)
    return valeurs, erreurs


def saisie_pour(cle: str, saisie: dict, ensemble: bool = False) -> dict:
    """Saisie vue par l'autorisation `cle`.

    Dans le mode « les trois ensemble », chaque autorisation prend son numéro
    et son signataire dans des champs qui lui sont propres ; une date
    d'inhumation laissée vide vaut celle du retrait du corps.
    """
    if not ensemble:
        return dict(saisie)
    s = dict(saisie)
    s["numero"] = saisie.get(f"numero_{cle}", "")
    s["signataire"] = saisie.get(CLE_SIGNATAIRE[cle], "")
    if cle == "inhumation" and not (saisie.get("date_inhumation") or "").strip():
        s["date_inhumation"] = saisie.get("date_retrait", "")
    return s


def _contexte(auto: Autorisation, valeurs: dict) -> dict:
    """Tout ce que les textes du modèle peuvent afficher."""
    feminin = valeurs["civilite"] != "Monsieur"
    ctx = {
        **{k: x for k, x in valeurs.items() if not isinstance(x, date)},
        "autorite": auto.autorite,
        "nom_complet": f"{valeurs['nom']} {valeurs['prenoms']}",
        "interesse": "L’intéressée" if feminin else "L’intéressé",
        "fem": "e" if feminin else "",
        **auto.deriver(valeurs),
    }
    for cle, valeur in valeurs.items():
        if isinstance(valeur, date):
            ctx[cle] = date_longue(valeur, avec_jour=(cle != "date_signature"))
    return ctx


# --------------------------------------------------------------------------
# Document prêt à imprimer
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Partie:
    """Une autorisation prête à imprimer : valeurs validées et texte calculé."""
    auto: Autorisation
    valeurs: dict
    contexte: dict

    @property
    def cle(self) -> str:
        return self.auto.cle

    @property
    def titre(self) -> str:
        return self.auto.titre

    @property
    def numero(self) -> str:
        return self.valeurs["numero"]

    @property
    def date_signature(self) -> str:
        return self.contexte["date_signature"]

    @property
    def signataire(self) -> str:
        sig = SIGNATAIRES[self.valeurs["signataire"]]
        return " — ".join(list(sig.lignes) + [sig.nom])

    @property
    def paragraphes(self) -> list[str]:
        return ["".join(texte for texte, _ in _segments(modele, self.contexte))
                for modele in self.auto.paragraphes]


@dataclass(frozen=True)
class DocumentPret:
    """Le document demandé : une ou plusieurs autorisations pour une même personne."""
    type_key: str
    saisie: dict
    parties: tuple[Partie, ...]

    @property
    def inclure(self) -> tuple[str, ...]:
        return tuple(p.cle for p in self.parties)

    @property
    def nom_fichier(self) -> str:
        nom = _slug(self.parties[0].contexte["nom_complet"])
        signature = self.parties[0].valeurs["date_signature"]
        if len(self.parties) == 1:
            return f"{self.parties[0].auto.prefixe_fichier}_{nom}_{signature:%Y-%m-%d}.docx"
        return f"Autorisations_{nom}_{signature:%Y-%m-%d}.docx"


def preparer(type_key: str, saisie: dict, inclure=None) -> DocumentPret:
    """Valide la saisie et calcule le texte du document.

    Lève ErreursSaisie si au moins un champ est à corriger : tous les champs
    en cause sont alors signalés.
    """
    ensemble = type_key == "ensemble"
    if ensemble:
        voulues = tuple(inclure) if inclure else AUTORISATIONS
        cles = tuple(c for c in AUTORISATIONS if c in voulues)
        if not cles:
            raise ErreursSaisie([ErreurSaisie("inclure", "Choisissez au moins une autorisation à générer.")])
    elif type_key in TYPES:
        cles = (type_key,)
    else:
        raise ValueError(f"Type d'autorisation inconnu : {type_key!r}")

    parties, erreurs = [], []
    for cle in cles:
        auto = TYPES[cle]
        valeurs, problemes = controler(auto, saisie_pour(cle, saisie, ensemble))
        if problemes:
            erreurs += [_erreur_du_formulaire(e, cle) for e in problemes]
        else:
            parties.append(Partie(auto, valeurs, _contexte(auto, valeurs)))
    if erreurs:
        raise ErreursSaisie(erreurs)
    return DocumentPret(type_key, dict(saisie), tuple(parties))


def _erreur_du_formulaire(e: ErreurSaisie, cle: str) -> ErreurSaisie:
    """Ramène une erreur du mode « ensemble » au champ correspondant du formulaire.

    Les champs communs gardent leur nom (une même faute n'est signalée qu'une
    fois) ; les numéros et signataires, propres à chaque autorisation, sont
    renommés et précisés.
    """
    if not e.cle.startswith(("numero", "signataire")):
        return ErreurSaisie(e.cle, str(e))
    champ = {"numero": f"numero_{cle}", "signataire": CLE_SIGNATAIRE[cle]}.get(e.cle, e.cle)
    return ErreurSaisie(champ, f"{TYPES[cle].menu} — {e}")


# --------------------------------------------------------------------------
# Construction du document Word (XML)
# --------------------------------------------------------------------------
_POLICE = ('<w:rFonts w:ascii="Times New Roman" w:eastAsia="Times New Roman" '
           'w:hAnsi="Times New Roman" w:cs="Times New Roman"/>')
# Attributs qui doivent rester uniques dans un document : ils sont retirés des copies.
_ATTRIBUTS_UNIQUES = {"paraId", "textId", "anchorId", "editId"}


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
    """Découpe un texte du modèle en (fragment, gras) : **...** est en gras."""
    for i, morceau in enumerate(modele.split("**")):
        if morceau:
            yield morceau.format(**ctx), i % 2 == 1


def _vide(taille=26, interligne=240, gauche=0, centre=False) -> object:
    ind = f'<w:ind w:left="{gauche}"/>' if gauche else ""
    jc = '<w:jc w:val="center"/>' if centre else ""
    return _paragraphe(
        f'<w:spacing w:after="0" w:line="{interligne}" w:lineRule="auto"/>{ind}{jc}'
        f'<w:rPr>{_POLICE}<w:sz w:val="{taille}"/><w:szCs w:val="{taille}"/></w:rPr>')


def _elements(partie: Partie) -> list:
    """Paragraphes d'une autorisation, prêts à insérer avant la mise en page."""
    sig = SIGNATAIRES[partie.valeurs["signataire"]]
    numero = partie.numero or " " * 8     # laissé blanc pour l'écrire à la main
    ctx = partie.contexte
    els = [
        _paragraphe(
            '<w:spacing w:after="0" w:line="240" w:lineRule="auto"/><w:jc w:val="both"/>',
            _run(f"N°12E/{numero}{partie.auto.reference}", 28)),
        _vide(28, 276),
        _paragraphe('<w:pStyle w:val="Titre"/><w:jc w:val="center"/>', _run(partie.titre, 40, gras=True)),
        _vide(4, 276, centre=True),
    ]
    for modele in partie.auto.paragraphes:
        runs = "".join(_run(texte, 28, gras=gras) for texte, gras in _segments(modele, ctx))
        els.append(_paragraphe(
            '<w:pStyle w:val="Sansinterligne"/>'
            '<w:spacing w:before="240" w:after="240" w:line="276" w:lineRule="auto"/>'
            '<w:ind w:firstLine="709"/><w:jc w:val="both"/>', runs))
    els.append(_paragraphe(
        '<w:spacing w:after="120" w:line="240" w:lineRule="auto"/>'
        '<w:ind w:left="3062" w:firstLine="1191"/>',
        _run(f"Djidja, le {partie.date_signature}", 26)))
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
    els.append(_paragraphe('<w:pStyle w:val="Sansinterligne"/>', _run("Ampliations :", 20, gras=True)))
    for modele in partie.auto.ampliations:
        els.append(_paragraphe(
            '<w:pStyle w:val="Sansinterligne"/>'
            '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>'
            '<w:tabs><w:tab w:val="right" w:leader="dot" w:pos="3700"/></w:tabs>'
            '<w:ind w:left="142" w:hanging="142"/>',
            _run(modele.format(**ctx), 20, italique=True) + _tab(20, True) + _run("01", 20, italique=True)))
    return els


def _slug(texte: str) -> str:
    """Nom du demandeur, sans accents ni caractères spéciaux, pour le nom du fichier."""
    texte = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", texte).strip("-") or "document"


def _chemin_libre(base: Path) -> Path:
    """`base`, ou `base_2`, `base_3`… si ce nom est déjà pris."""
    chemin, n = base, 2
    while chemin.exists():
        chemin = base.with_name(f"{base.stem}_{n}{base.suffix}")
        n += 1
    return chemin


def verifier_modele() -> None:
    """Vérifie que le modèle d'en-tête est présent."""
    if not config.ressource(MODELE).is_file():
        raise ErreurModele(f"Le modèle d'en-tête est introuvable : {MODELE} manque dans le dossier ressources/.")


def _charger_document() -> Document:
    verifier_modele()
    try:
        return Document(str(config.ressource(MODELE)))
    except Exception as e:
        raise ErreurModele(f"Le modèle d'en-tête {MODELE} est illisible : {e}") from None


def _copier(modele, compteur: list):
    """Copie indépendante d'un élément du modèle (identifiants rendus uniques)."""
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
    return el


def _nouvelle_page(fin, en_tete: list) -> None:
    """Ouvre une page et y recopie l'en-tête du modèle."""
    if not en_tete:
        fin.addprevious(_paragraphe("<w:rPr></w:rPr><w:sectPr/>"))   # saut de section
        return
    compteur = [1000]
    for i, modele in enumerate(en_tete):
        el = _copier(modele, compteur)
        if i == 0 and el.tag != qn("w:p"):
            fin.addprevious(_paragraphe(f'<w:pageBreakBefore {nsdecls("w")}/>'))
        elif i == 0:
            ppr = el.find(qn("w:pPr"))
            if ppr is None:
                ppr = parse_xml(f'<w:pPr {nsdecls("w")}/>')
                el.insert(0, ppr)
            style = ppr.find(qn("w:pStyle"))
            # Le style doit rester en tête du paragraphe
            ppr.insert(0 if style is None else 1, parse_xml(f'<w:pageBreakBefore {nsdecls("w")}/>'))
        fin.addprevious(el)


# --------------------------------------------------------------------------
# Génération
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Resultat:
    docx: Path
    meta: Path


def _ajouter_qr(doc, partie: Partie) -> None:
    """Ajoute le QR code ; en cas de panne, le document est produit sans lui."""
    try:
        from autorisations import qr  # import tardif : évite une boucle d'imports
        png = qr.image(partie)
        paragraphe = doc.add_paragraph()
        paragraphe.paragraph_format.space_after = 0
        paragraphe.add_run().add_picture(png, width=Cm(3))
    except Exception:
        journal().exception("QR code non ajouté")


def _ajouter_filigrane(doc, elements) -> None:
    """Ancre le filigrane au titre de la page ; une panne ne bloque pas le document."""
    try:
        from docx.text.paragraph import Paragraph

        from autorisations import filigrane
        paragraphes = [e for e in elements if e.tag == qn("w:p")]
        titres = [e for e in paragraphes if "AUTORISATION" in Paragraph(e, doc._body).text]
        filigrane.ajouter(Paragraph((titres or paragraphes)[0], doc._body))
    except Exception:
        journal().exception("Filigrane non ajouté")


def generer(pret: DocumentPret, dossier: Path | None = None) -> Resultat:
    """Écrit le document Word de `pret` et son enregistrement.

    Un fichier de même nom n'est jamais écrasé : un suffixe `_2`, `_3`… est ajouté.
    """
    dossier = Path(dossier) if dossier else config.dossier_sorties()
    doc = _charger_document()
    corps = doc.element.body
    fin = corps.sectPr
    # Le modèle ne contient que l'en-tête : ce sont ses paragraphes et tableaux.
    en_tete = [el for el in corps if el.tag in (qn("w:p"), qn("w:tbl"))]
    for rang, partie in enumerate(pret.parties):
        if rang:
            _nouvelle_page(fin, en_tete)
        elements = list(_elements(partie))
        for el in elements:
            fin.addprevious(el)
        _ajouter_filigrane(doc, elements)
        _ajouter_qr(doc, partie)

    seul = len(pret.parties) == 1
    doc.core_properties.title = pret.parties[0].titre if seul else "Autorisations"
    doc.core_properties.author = "Mairie de Djidja"
    doc.core_properties.last_modified_by = "Mairie de Djidja"

    dossier.mkdir(parents=True, exist_ok=True)
    chemin = _chemin_libre(dossier / pret.nom_fichier)
    doc.save(str(chemin))
    try:
        from autorisations import qr
        qr.publier_cle(dossier)
    except Exception:
        journal().exception("Clé publique du QR non écrite")
    meta = sauvegarder_meta(chemin, {
        "version": 1,
        "application": __version__,
        "type": pret.type_key,
        "inclure": list(pret.inclure),
        "saisie": dict(pret.saisie),
        "docx": chemin.name,
        "cree_le": dt.datetime.now().isoformat(timespec="seconds"),
    })
    journal().info("Document généré : %s", chemin)
    return Resultat(chemin, meta)


# --------------------------------------------------------------------------
# Journal
# --------------------------------------------------------------------------
_journal: logging.Logger | None = None


def journal() -> logging.Logger:
    """Journal des erreurs de l'application (fichier tournant)."""
    global _journal
    if _journal is not None:
        return _journal
    logger = logging.getLogger("autorisations_djidja")
    logger.setLevel(logging.INFO)
    try:
        chemin = config.fichier_journal()
        chemin.parent.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(chemin, maxBytes=200_000, backupCount=2, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
    except OSError:
        logger.addHandler(logging.NullHandler())
    _journal = logger
    return logger
