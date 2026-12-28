"""Définition des autorisations : champs à remplir, textes et signataires.

C'est le seul fichier à modifier pour changer un texte officiel, ajouter un
signataire ou créer une nouvelle autorisation. Dans les textes :
  - {variable}  est remplacé par la valeur saisie (ou calculée) ;
  - **texte**   est imprimé en gras.
"""
from __future__ import annotations

from dataclasses import dataclass

AIDE_DATE = "8 chiffres (JJMMAAAA) ou touchez le calendrier"
AIDE_TELEPHONE = "10 chiffres, ex. 01 96 73 98 61"


# --------------------------------------------------------------------------
# Structures
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Champ:
    cle: str                     # nom de la variable utilisée dans les textes
    libelle: str                 # libellé affiché dans le formulaire
    genre: str = "texte"         # texte | nom | prenoms | telephone | numero | date | choix
    defaut: str = ""             # valeur proposée ("aujourdhui" pour une date)
    options: tuple = ()          # pour genre "choix"
    facultatif: bool = False
    aide: str = ""               # petite indication sous le champ


@dataclass(frozen=True)
class Signataire:
    nom: str
    lignes: tuple = ()           # lignes imprimées au-dessus de la signature


def _rien(valeurs: dict) -> dict:
    """Aucune variable calculée."""
    return {}


@dataclass(frozen=True)
class Autorisation:
    cle: str
    menu: str                    # libellé du bouton
    titre: str                   # titre imprimé sur le document
    prefixe_fichier: str
    reference: str               # fin du numéro d'ordre : N°12E/.../<reference>
    autorite: str                # « Le Maire de la Commune de Djidja », etc.
    champs: tuple
    paragraphes: tuple           # textes du corps
    ampliations: tuple           # destinataires (le « 01 » est ajouté seul)
    deriver: callable = _rien    # variables calculées en plus


# --------------------------------------------------------------------------
# Signataires (libellé affiché -> informations imprimées)
# --------------------------------------------------------------------------
_SE = Signataire("Blaise AKPOTROSSOU")
_DAAF = Signataire(
    "Issiakou MOUSSA",
    ("Pour le Secrétaire Exécutif et PO", "Le Directeur des Affaires Administratives et Financières"),
)
_MAIRE = Signataire("Martin C. KATAKENON")
_ADJOINT = Signataire("Nazaire S. ATTINNOU", ("Pour le Maire et PO", "Le Deuxième Adjoint"))
_PA = Signataire("Germain ASSOKOU", ("Pour le maire et PD", "Le Premier Adjoint au maire"))

SIGNATAIRE_LABELS = {
    "SE": "Secrétaire Exécutif — Blaise AKPOTROSSOU",
    "DAAF": "DAAF pour le SE et PO — Issiakou MOUSSA",
    "MAIRE": "Maire — Martin C. KATAKENON",
    "ADJOINT": "Deuxième Adjoint, pour le Maire — Nazaire S. ATTINNOU",
    "PA": "Premier Adjoint, pour le Maire — Germain ASSOKOU",
}

SIGNATAIRES = {
    SIGNATAIRE_LABELS["SE"]: _SE,
    SIGNATAIRE_LABELS["DAAF"]: _DAAF,
    SIGNATAIRE_LABELS["MAIRE"]: _MAIRE,
    SIGNATAIRE_LABELS["ADJOINT"]: _ADJOINT,
    SIGNATAIRE_LABELS["PA"]: _PA,
    # Compatibilité avec d'anciennes valeurs
    "Secrétaire Exécutif - Blaise AKPOTROSSOU": _SE,
    "Maire - Martin C. KATAKENON": _MAIRE,
    "Deuxième Adjoint, pour le Maire - Nazaire S. ATTINNOU": _ADJOINT,
    "DAAF pour le SE et PO - Issiakou MOUSSA": _DAAF,
    "Premier Adjoint, pour le Maire - Germain ASSOKOU": _PA,
}

# Lien de parenté -> genre (sert à écrire « son défunt père » / « sa défunte mère »)
LIENS = {
    "père": "m", "mère": "f", "frère": "m", "sœur": "f", "fils": "m", "fille": "f",
    "époux": "m", "épouse": "f", "grand-père": "m", "grand-mère": "f",
    "oncle": "m", "tante": "f", "neveu": "m", "nièce": "f",
    "beau-père": "m", "belle-mère": "f", "beau-frère": "m", "belle-sœur": "f",
    "cousin": "m", "cousine": "f",
}


# --------------------------------------------------------------------------
# Champs communs
# --------------------------------------------------------------------------
_DEMANDEUR = (
    Champ("civilite", "Civilité", "choix", "Monsieur", ("Monsieur", "Madame", "Mademoiselle")),
    Champ("nom", "Nom du demandeur", "nom", aide="ex. ADOMADE"),
    Champ("prenoms", "Prénoms du demandeur", "prenoms", aide="ex. Yves"),
    Champ("telephone", "Téléphone", "telephone", aide=AIDE_TELEPHONE),
)
_DEFUNT = (
    Champ("lien", "Lien avec le défunt", "choix", "père", tuple(LIENS)),
    Champ("defunt_nom", "Nom du défunt", "nom"),
    Champ("defunt_prenoms", "Prénoms du défunt", "prenoms"),
)
_LIEU = (
    Champ("village", "Village / quartier"),
    Champ("arrondissement", "Arrondissement"),
)


def _fin(signataires) -> tuple:
    """Champs de fin de document : numéro, date et signataire."""
    return (
        Champ("numero", "N° d'ordre", "numero", facultatif=True, aide="laisser vide pour l'écrire à la main"),
        Champ("date_signature", "Fait à Djidja, le", "date", "aujourdhui", aide=AIDE_DATE),
        Champ("signataire", "Signataire", "choix", options=tuple(signataires)),
    )


def _defunt(v) -> dict:
    if LIENS[v["lien"]] == "m":
        titre = f"son défunt {v['lien']}"
    else:
        titre = f"sa défunte {v['lien']}"
    return {"defunt_titre": titre, "defunt_nom": f"{v['defunt_nom']} {v['defunt_prenoms']}"}


# --------------------------------------------------------------------------
# Textes communs
# --------------------------------------------------------------------------
_FOI = "En foi de quoi, la présente autorisation lui est délivrée pour servir et valoir ce que de droit."
_BRUIT = "**décret n°2022-301 du 25 mai 2022 portant réglementation du bruit en République du Bénin**"


# --------------------------------------------------------------------------
# Les trois autorisations
# --------------------------------------------------------------------------
RETRAIT = Autorisation(
    cle="retrait",
    menu="Retrait de corps",
    titre="AUTORISATION DE RETRAIT DE CORPS",
    prefixe_fichier="Retrait-de-corps",
    reference="/SE/C-DJ/DAAF/SA",
    autorite="Le Secrétaire Exécutif de la Mairie de Djidja",
    champs=(
        *_DEMANDEUR, *_DEFUNT,
        Champ("date_retrait", "Date du retrait", "date", aide=AIDE_DATE),
        Champ("etablissement", "Établissement (morgue)", defaut="CHD Goho"),
        *_fin([SIGNATAIRE_LABELS["SE"], SIGNATAIRE_LABELS["DAAF"]]),
    ),
    paragraphes=(
        ("{autorite} autorise {civilite} **{nom_complet}, téléphone : {telephone},** "
         "à retirer le corps de {defunt_titre} **{defunt_nom}**, le **{date_retrait}** "
         "à la Morgue {etablissement}."),
        ("{interesse} est invité{fem} à se conformer aux dispositions du **décret n°2024-991 "
         "du 19 juin 2024 portant réglementation du secteur funéraire en République du Bénin.**"),
        _FOI,
    ),
    ampliations=("Directeur {etablissement}", "Commissariat", "Chrono"),
    deriver=_defunt,
)

INHUMATION = Autorisation(
    cle="inhumation",
    menu="Permis d'inhumation au domicile",
    titre="PERMIS D’INHUMATION AU DOMICILE",
    prefixe_fichier="Permis-inhumation",
    reference="/SE/C-DJ/DAAF/SA",
    autorite="le Secrétaire Exécutif de la Mairie de Djidja",
    champs=(
        *_DEMANDEUR, *_DEFUNT,
        Champ("date_inhumation", "Date de l'inhumation", "date", aide=AIDE_DATE),
        *_LIEU,
        *_fin([SIGNATAIRE_LABELS["SE"], SIGNATAIRE_LABELS["DAAF"]]),
    ),
    paragraphes=(
        ("Conformément à la délibération communale n°12E/11/SE/DAAF/SA du 24 juillet 2025 "
         "portant validation des tarifs relatifs aux autorisations à délivrer en matière "
         "d’inhumation, {autorite} autorise {civilite} **{nom_complet}, téléphone : "
         "{telephone},** à procéder à l’inhumation de {defunt_titre} **{defunt_nom}**, "
         "le **{date_inhumation}** à {village} dans l’arrondissement de {arrondissement}."),
        ("{interesse} est invité{fem} à se conformer aux dispositions du " + _BRUIT +
         " et devra se rapprocher du commissariat de police de {arrondissement} "
         "pour les formalités sécuritaires."),
        _FOI,
    ),
    ampliations=("CA {arrondissement}", "CV {village}", "Chrono"),
    deriver=_defunt,
)

def _manifestation(v) -> dict:
    motif = f" dans le cadre de {v['motif']}" if v["motif"] else ""
    return {"motif_txt": motif}


MANIFESTATION = Autorisation(
    cle="manifestation",
    menu="Manifestation",
    titre="AUTORISATION DE MANIFESTATION",
    prefixe_fichier="Manifestation",
    reference="/C-DJ/SE/DAAF/SA",
    autorite="Le Maire de la Commune de Djidja",
    champs=(
        *_DEMANDEUR,
        Champ("nature", "Nature de la manifestation", defaut="réception", aide="ex. réception, cérémonie"),
        Champ("motif", "Motif", facultatif=True, aide="ex. l’ouverture de sa buvette"),
        Champ("date_manifestation", "Date de la manifestation", "date", aide=AIDE_DATE),
        *_LIEU,
        *_fin([SIGNATAIRE_LABELS["MAIRE"], SIGNATAIRE_LABELS["ADJOINT"], SIGNATAIRE_LABELS["PA"]]),
    ),
    paragraphes=(
        ("{autorite} autorise {civilite} **{nom_complet}, téléphone : {telephone},** "
         "à organiser une manifestation de {nature}{motif_txt} qui aura lieu le "
         "**{date_manifestation}** à {village} dans l’arrondissement de {arrondissement}."),
        ("{interesse} est invité{fem} à se conformer aux dispositions du " + _BRUIT +
         " et devra se rapprocher du commissariat de police de l’arrondissement de "
         "{arrondissement} pour les formalités sécuritaires."),
        _FOI,
    ),
    ampliations=("CA {arrondissement}", "CV {village}", "Chrono"),
    deriver=_manifestation,
)

TYPES = {a.cle: a for a in (RETRAIT, INHUMATION, MANIFESTATION)}

# Ordre officiel des autorisations (utilisé par l'interface)
AUTORISATIONS = ("retrait", "inhumation", "manifestation")


# --------------------------------------------------------------------------
# Mode « les trois en un » : champs groupés, saisis une seule fois
# --------------------------------------------------------------------------
# Quel champ du formulaire sert de signataire pour chaque autorisation
CLE_SIGNATAIRE = {
    "retrait": "signataire_corps",
    "inhumation": "signataire_corps",
    "manifestation": "signataire_manifestation",
}

# Champ qui porte la date de l'événement de chaque autorisation
CLE_DATE = {"retrait": "date_retrait", "inhumation": "date_inhumation", "manifestation": "date_manifestation"}

ENSEMBLE = (
    ("Le demandeur", _DEMANDEUR),
    ("Le défunt", _DEFUNT),
    ("Le lieu", _LIEU),
    ("Détails", (
        Champ("etablissement", "Établissement (morgue)", defaut="CHD Goho"),
        Champ("nature", "Nature de la manifestation", defaut="réception"),
        Champ("motif", "Motif de la manifestation", facultatif=True),
    )),
    ("Les dates", (
        Champ("date_retrait", "Retrait du corps", "date", aide=AIDE_DATE),
        Champ("date_inhumation", "Inhumation (vide = même jour)", "date", facultatif=True, aide=AIDE_DATE),
        Champ("date_manifestation", "Manifestation", "date", aide=AIDE_DATE),
    )),
    ("Signature", (
        Champ("date_signature", "Fait à Djidja, le", "date", "aujourdhui", aide=AIDE_DATE),
        Champ("signataire_corps", "Signataire (retrait, inhumation)", "choix",
              options=(SIGNATAIRE_LABELS["SE"], SIGNATAIRE_LABELS["DAAF"])),
        Champ("signataire_manifestation", "Signataire (manifestation)", "choix",
              options=(SIGNATAIRE_LABELS["MAIRE"], SIGNATAIRE_LABELS["ADJOINT"], SIGNATAIRE_LABELS["PA"])),
    )),
    ("Numéros d'ordre", (
        Champ("numero_retrait", "Retrait", "numero", facultatif=True),
        Champ("numero_inhumation", "Inhumation", "numero", facultatif=True),
        Champ("numero_manifestation", "Manifestation", "numero", facultatif=True),
    )),
)
