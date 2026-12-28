"""Base de noms béninois et mémoire des saisies (suggestions pendant la frappe).

- `BASE` : noms, prénoms et lieux courants déjà intégrés (modifiable librement) ;
- les valeurs saisies puis validées sont apprises automatiquement (fichier
  `noms_appris.json`, dans le stockage privé de l'application) et proposées
  en premier.
"""
from __future__ import annotations

import json
import re
import unicodedata
from itertools import chain
from pathlib import Path


def _liste(texte: str) -> tuple:
    return tuple(texte.split())


def normaliser(s: str) -> str:
    """Forme de comparaison, sans accents ni majuscules (« Élodie » -> « elodie »)."""
    s = unicodedata.normalize("NFD", s or "")
    return "".join(c for c in s if unicodedata.category(c) != "Mn").casefold().strip()

NOMS = _liste("""
ABALLO ABDOU ABIODUN ABOUDOU ADAM ADAMOU ADANDE ADEGBITE ADEKAMBI ADELAKOUN ADJAHO ADJALLA
ADJIBODE ADJOVI ADOMADE ADONON AFFO AGASSOUNON AGBAHOUNGBA AGBANGLA AGBO AGBODJAN AGBOTON
AGOSSA AGOSSOU AGUEH AGUESSY AHIDJO AHLONSOU AHOUANDJINOU AHOUANSOU AHOUMENOU AHOYO AINA AISSI
AKAKPO AKPLOGAN AKPO AKPOTROSSOU AKPOVI ALABI ALADE ALAPINI ALASSANE ALI ALIDOU ALLADAYE ALOFA
AMADOU AMOUSSOU ANAGONOU ANATO AROUNA ASSANI ASSOGBA ASSOKOU ASSOUMA ATCHADE ATINDEHOU ATTINNOU
AVLESSI AVOCE AYENA AZALOU AZANMASSO AZONHOUMON BABA BABATOUNDE BADAROU BAKARY BIAOU BIO BOCO
BOKO BONI BOUKARI CAKPO CHABI CODJIA CODO COMLAN DAGBA DAGNON DAH DANGBEDJI DANSOU DEGUENON
DEHOUMON DJAGOUN DJIBRIL DJOSSOU DOHOU DOSSA DOSSEVI DOSSOU DOVONOU EDAH ESSOU FADO FAGBEMI
FASSINOU FATOUMBI GANDAHO GANGBE GANSSOU GBADAMASSI GBAGUIDI GBEDJI GBENOU GLELE GNANCADJA
GNANVO GNONLONFOUN GOUDOU GOUNOU HINNOU HOUEDANOU HOUESSOU HOUETO HOUNDJI HOUNGBEDJI HOUNGBO
HOUNKANRIN HOUNKPATIN HOUNKPEVI HOUNNOU HOUNSA HOUNSOU HOUSSOU IDOHOU IMOROU ISSA ISSIAKOU
KAKPO KASSA KATAKENON KORA KOTO KOUTON KPADE KPADONOU KPANOU KPOGNON KPOTO LAWANI LAWSON LOKO
MAMA MAMADOU MEDAGBE MEDENOU MEHOU MENSAH MEVO MOUSSA MOUSTAPHA NOUATIN NOUDEHOUENOU OGOUNCHI
OKE OLADOKOUN OROU OUINSOU SABI SAGBO SAKA SALAMI SALIFOU SANNI SEIDOU SEKO SINGBO SOGBOSSI SOGLO
SOSSA SOSSOU SOUMANOU SOUNON TAMOU TCHABI TCHIBOZO TOGBE TOHOUN TOSSOU TOVI VIDEGLA VIGNON
VODOUHE VODOUNOU YARO YAYA YEHOUENOU YOVO ZANNOU ZINSOU ZOUMENOU ZOUNON
""")

PRENOMS = _liste("""
Abdel Abdoul Abdoulaye Aboubakar Adamou Adolphe Adrien Aimé Alain Albert Alexandre Alfred Aliou
Alphonse Ambroise André Ange Antoine Aristide Armand Arnaud Arsène Augustin Barnabé Basile Benoît
Bernard Bertin Blaise Boniface Boukari Calixte Casimir Célestin Cédric Charles Christian Clément
Codjo Cocou Comlan Constant Corneille Crépin Cyprien Cyriaque Damien Daniel David Denis Désiré
Dieudonné Dominique Edgard Édouard Éloi Emmanuel Éric Euloge Eugène Fabrice Félix Ferdinand
Fidèle Firmin Florent Francis François Frédéric Gabin Gaston Gérard Ghislain Gilbert Gildas
Grégoire Guillaume Hervé Hippolyte Honoré Innocent Isidore Jacques Jean Jérôme Joël Joseph
Judicaël Julien Justin Léonce Léopold Louis Lucien Magloire Marcel Marc Mathias Mathieu Maurice
Médard Michel Moïse Nestor Noël Pascal Patrice Paul Philippe Pierre Placide Prosper Raymond Rémi
Rodrigue Roger Romaric Rufin Salomon Samuel Sébastien Séraphin Siméon Sylvain Théodore Théophile
Thierry Thomas Urbain Valentin Victor Vincent Xavier Yves Zacharie
Adèle Aïcha Aminatou Angèle Annick Antoinette Armelle Awa Béatrice Bénédicte Berthe Brigitte
Carine Catherine Cécile Chantal Clarisse Claudine Colette Delphine Denise Édith Élisabeth Estelle
Esther Eugénie Fatimata Fatoumata Félicité Flora Florence Françoise Gisèle Grâce Henriette Irène
Jacqueline Jeanne Joséphine Judith Kadidjatou Laurentine Léontine Lucie Madeleine Marguerite
Mariama Marie Marthe Mireille Monique Nadège Noëlie Odette Pauline Pélagie Philomène Rachelle
Rafiatou Ramatou Reine Rosine Sandrine Solange Suzanne Sylvie Thérèse Valérie Victorine Viviane
Yvette Zeinab
Afiavi Ahouéfa Dossi Dossou Fifamè Mahougnon Sèdjro Sènami
""")

ARRONDISSEMENTS = ("Agondji", "Dan", "Djidja", "Dohouimè", "Gobaix", "Monsourou",
                   "Mougnon", "Oumbègamè", "Setto", "Zounkon")
ETABLISSEMENTS = ("CHD Goho",)
NATURES = ("réception", "cérémonie", "mariage", "baptême", "anniversaire", "veillée",
           "réunion", "concert", "fête", "kermesse")


def _trier(valeurs) -> tuple:
    return tuple(sorted(set(valeurs), key=normaliser))


BASE = {
    "nom": _trier(NOMS),
    "prenoms": _trier(PRENOMS),
    "arrondissement": ARRONDISSEMENTS,
    "etablissement": ETABLISSEMENTS,
    "nature": NATURES,
    "village": (),
}

_chemin_fichier: Path | None = None
_appris: dict = {}
_MAX = 300          # entrées mémorisées par catégorie


def init(chemin: Path) -> None:
    """Définit le fichier de mémoire et le charge (un fichier illisible est ignoré)."""
    global _chemin_fichier, _appris
    _chemin_fichier = Path(chemin)
    try:
        data = json.loads(_chemin_fichier.read_text(encoding="utf-8"))
        _appris = {k: list(v) for k, v in data.items() if isinstance(v, list)}
    except (OSError, ValueError, AttributeError):
        _appris = {}


def categorie(champ) -> str | None:
    """Catégorie de suggestion d'un champ (ou None s'il n'en a pas)."""
    if champ.genre in ("nom", "prenoms"):
        return champ.genre
    if champ.cle in BASE:
        return champ.cle
    return None


def suggerer(cat: str, texte: str, limite: int = 8) -> list:
    """Valeurs commençant par `texte` : celles apprises d'abord, puis la base."""
    t = normaliser(texte)
    if not t or not cat:
        return []
    res, vus = [], set()
    for v in chain(_appris.get(cat, ()), BASE.get(cat, ())):
        n = normaliser(v)
        if n.startswith(t) and n not in vus:
            res.append(v)
            vus.add(n)
            if len(res) >= limite:
                break
    # Une seule proposition, identique à la saisie : rien à suggérer
    if len(res) == 1 and normaliser(res[0]) == t:
        return []
    return res


_CASSURES = re.compile(r"[-'’]")


def casse_mot(mot: str) -> str:
    """« DUPONT » et « dupont » donnent « Dupont » ; « DuPont » est respecté."""
    if mot.isupper() or mot.islower():
        return mot[:1].upper() + mot[1:].lower()
    return mot


def mettre_en_forme(cat: str, valeur: str) -> str:
    """Écriture normalisée d'un nom (« DUPONT ») ou de prénoms (« Yves-Marie »)."""
    v = " ".join((valeur or "").split())
    if cat == "nom":
        return v.upper()
    if cat == "prenoms":
        return "".join(m if _CASSURES.fullmatch(m) else casse_mot(m) for m in _CASSURES.split(v))
    return v


def _ajouter(cat: str, valeur: str) -> bool:
    """Mémorise une valeur (sans écrire le fichier). Renvoie False si elle était connue."""
    v = mettre_en_forme(cat, valeur)
    if len(v) < 2 or not any(c.isalpha() for c in v):
        return False
    n = normaliser(v)
    ancienne = _appris.get(cat, [])
    liste = [x for x in ancienne if normaliser(x) != n]
    _appris[cat] = [v] + liste[:_MAX - 1]
    return len(liste) == len(ancienne)


def apprendre(cat: str, valeur: str) -> None:
    """Mémorise une valeur saisie puis validée, et l'enregistre au mieux."""
    if _ajouter(cat, valeur):
        _ecrire()


# --------------------------------------------------------------------------
# Répertoire : lecture, suppression, sauvegarde
# --------------------------------------------------------------------------
def lister(cat: str, filtre: str = "") -> list:
    """[(valeur, appris)] : valeurs apprises d'abord, puis base intégrée.

    `filtre` garde les valeurs dont l'écriture ou l'un des mots commence par
    ces lettres.
    """
    t = normaliser(filtre)
    res, vus = [], set()
    for appris, source in ((True, _appris.get(cat, ())), (False, BASE.get(cat, ()))):
        for v in source:
            n = normaliser(v)
            if n in vus:
                continue
            mots = n.replace("-", " ").split()
            if not t or n.startswith(t) or any(mot.startswith(t) for mot in mots):
                res.append((v, appris))
                vus.add(n)
    return res


def supprimer(cat: str, valeur: str) -> None:
    """Oublie une valeur apprise (la base intégrée ne se modifie pas ici)."""
    n = normaliser(valeur)
    _appris[cat] = [x for x in _appris.get(cat, []) if normaliser(x) != n]
    _ecrire()


def donnees_apprises() -> dict:
    """Copie des valeurs apprises (pour la sauvegarde)."""
    return {k: list(v) for k, v in _appris.items()}


def fusionner(data: dict) -> int:
    """Ajoute les valeurs d'une sauvegarde. Renvoie le nombre réellement ajouté."""
    ajoutes = 0
    for cat, valeurs in (data or {}).items():
        if cat not in BASE or not isinstance(valeurs, list):
            continue
        for v in reversed(valeurs):
            if isinstance(v, str) and _ajouter(cat, v):
                ajoutes += 1
    if ajoutes:
        _ecrire()
    return ajoutes


def _ecrire() -> None:
    """Écrit le fichier de mémoire, si un emplacement a été défini."""
    if _chemin_fichier is None:
        return
    try:
        _chemin_fichier.parent.mkdir(parents=True, exist_ok=True)
        _chemin_fichier.write_text(json.dumps(_appris, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass    # mémoire de confort : un échec d'écriture n'interrompt pas la saisie
