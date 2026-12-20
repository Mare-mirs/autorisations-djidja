"""Base de noms béninois + mémoire des saisies (suggestions pendant la frappe).

- SEED : noms/prénoms/lieux courants déjà intégrés (modifiable librement).
- Les valeurs que vous saisissez et validez sont apprises automatiquement
  (fichier noms_appris.json dans le stockage privé de l'app) et proposées en premier.
"""
from __future__ import annotations

import json
import unicodedata
from itertools import chain
from pathlib import Path


def _liste(texte: str) -> tuple:
    return tuple(texte.split())


def normaliser(s: str) -> str:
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


SEED = {
    "nom": _trier(NOMS),
    "prenoms": _trier(PRENOMS),
    "arrondissement": ARRONDISSEMENTS,
    "etablissement": ETABLISSEMENTS,
    "nature": NATURES,
    "village": (),
}

_CHEMIN: Path | None = None
_APPRIS: dict = {}
_MAX = 300


def init(chemin: Path) -> None:
    """Définit le fichier de mémoire et le charge (ignore les erreurs)."""
    global _CHEMIN, _APPRIS
    _CHEMIN = Path(chemin)
    try:
        data = json.loads(_CHEMIN.read_text(encoding="utf-8"))
        _APPRIS = {k: list(v) for k, v in data.items() if isinstance(v, list)}
    except Exception:
        _APPRIS = {}


def categorie(champ) -> str | None:
    """Catégorie de suggestion d'un champ (ou None)."""
    if champ.genre in ("nom", "prenoms"):
        return champ.genre
    if champ.cle in ("village", "arrondissement", "etablissement", "nature"):
        return champ.cle
    return None


def suggerer(cat: str, texte: str, limite: int = 8) -> list:
    t = normaliser(texte)
    if not t or not cat:
        return []
    res, vus = [], set()
    for v in chain(_APPRIS.get(cat, ()), SEED.get(cat, ())):
        n = normaliser(v)
        if n.startswith(t) and n not in vus:
            res.append(v)
            vus.add(n)
            if len(res) >= limite:
                break
    if len(res) == 1 and normaliser(res[0]) == t:
        return []
    return res


def mettre_en_forme(cat: str, valeur: str) -> str:
    v = " ".join((valeur or "").split())
    if cat == "nom":
        return v.upper()
    if cat == "prenoms":
        return "-".join(p[:1].upper() + p[1:].lower() for p in v.split("-"))
    return v


def apprendre(cat: str, valeur: str) -> None:
    v = mettre_en_forme(cat, valeur)
    if len(v) < 2 or not any(c.isalpha() for c in v):
        return
    n = normaliser(v)
    liste = [x for x in _APPRIS.get(cat, []) if normaliser(x) != n]
    liste.insert(0, v)
    _APPRIS[cat] = liste[:_MAX]
    if _CHEMIN:
        try:
            _CHEMIN.parent.mkdir(parents=True, exist_ok=True)
            _CHEMIN.write_text(json.dumps(_APPRIS, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass


# --------------------------------------------------------------------------
# Répertoire : lecture / suppression / sauvegarde
# --------------------------------------------------------------------------
def lister(cat: str, filtre: str = "") -> list:
    """[(valeur, appris)] : vos noms d'abord, puis la base intégrée (filtre = début de mot)."""
    t = normaliser(filtre)
    res, vus = [], set()
    for appris, source in ((True, _APPRIS.get(cat, ())), (False, SEED.get(cat, ()))):
        for v in source:
            n = normaliser(v)
            if n in vus:
                continue
            if not t or any(mot.startswith(t) for mot in n.replace("-", " ").split()) or n.startswith(t):
                res.append((v, appris))
                vus.add(n)
    return res


def supprimer(cat: str, valeur: str) -> None:
    """Supprime un nom appris (la base intégrée n'est pas modifiable ici)."""
    n = normaliser(valeur)
    _APPRIS[cat] = [x for x in _APPRIS.get(cat, []) if normaliser(x) != n]
    _ecrire()


def donnees_apprises() -> dict:
    return {k: list(v) for k, v in _APPRIS.items()}


def fusionner(data: dict) -> int:
    """Ajoute des noms appris (restauration d'une sauvegarde). Retourne le nombre ajouté."""
    ajoutes = 0
    for cat, valeurs in (data or {}).items():
        if cat not in SEED or not isinstance(valeurs, list):
            continue
        connus = {normaliser(x) for x in _APPRIS.get(cat, [])}
        for v in reversed(valeurs):
            if isinstance(v, str) and normaliser(v) not in connus:
                apprendre(cat, v)
                ajoutes += 1
    return ajoutes


def _ecrire() -> None:
    if _CHEMIN:
        try:
            _CHEMIN.parent.mkdir(parents=True, exist_ok=True)
            _CHEMIN.write_text(json.dumps(_APPRIS, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
