"""Tests de la couche métier (hors interface, passent sans Kivy graphique).
Réagir à ce fichier si un comportement change : c'est le contrat de l'app.
"""
from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path

import pytest

from autorisations.dates import date_courte, date_longue, lire_date
from autorisations.moteur import _nettoyer, ErreursSaisie, valeur_par_defaut
from autorisations.modeles import SIGNATAIRE_LABELS, TYPES, AUTORISATIONS
from autorisations.noms_benin import fusionner, mettre_en_forme, normaliser, suggerer
from autorisations.sauvegarde import restaurer
from autorisations.securite import attente, hacher_code, verifier_code
from autorisations.stockage import pour_duplication
from autorisations.verification import doublons, prochain_numero
from autorisations.moteur import preparer

from pathlib import Path
_TMP = Path(tempfile.gettempdir()) / "djidja_tests"
_TMP.mkdir(parents=True, exist_ok=True)


def _dossier_test(nom):
    d = _TMP / nom
    d.mkdir(parents=True, exist_ok=True)
    return d


# --------------------------------------------------------------------------
# Dates
# --------------------------------------------------------------------------
def test_dates_acceptent_plusieurs_ecritures():
    ref = lire_date("24/12/2026")
    assert lire_date("24-12-2026") == ref
    assert lire_date("24 12 2026") == ref
    assert lire_date("24122026") == ref
    assert date_courte(ref) == "24/12/2026"
    assert date_longue(ref, True) == "jeudi 24 décembre 2026"
    assert date_longue(ref, False) == "24 décembre 2026"


def test_dates_refusent_ecriture_invalide():
    for brut in ("29/02/2027", "32/13/2026", "24/12", "xx/yy/zzzz", "1/1/26"):
        with pytest.raises(ValueError):
            lire_date(brut)


# --------------------------------------------------------------------------
# Validation des champs
# --------------------------------------------------------------------------
def _telephone(brut):
    from autorisations.modeles import Champ
    return _nettoyer(Champ("telephone", "Téléphone", "telephone"), brut)


def test_telephone_valide_beninois():
    assert _telephone("0196739861") == "01 96 73 98 61"


def test_telephone_refuse_invalide():
    for brut in ("abc", "12345", "01 96 73 98 6"):
        with pytest.raises(ValueError):
            _telephone(brut)


def test_valeur_par_defaut():
    assert valeur_par_defaut(TYPES["retrait"].champs[0]) == "Monsieur"   # civilite
    assert valeur_par_defaut(TYPES["manifestation"].champs[4]) == "réception"  # nature


# --------------------------------------------------------------------------
# Noms
# --------------------------------------------------------------------------
def test_normaliser_mise_en_forme():
    assert normaliser("Élévé") == "eleve"
    assert mettre_en_forme("nom", "dupont") == "DUPONT"
    assert mettre_en_forme("prenoms", "yves-marie") == "YvesMarie"


def test_fusionner_ne_compte_pas_de_doublon():
    # 3 valeurs uniques (Martin, Dupont, DU), le second "Dupont" est ignoré
    n = fusionner({"nom": ["Dupont", "DU", "Dupont", "Martin"]})
    assert n == 3


# --------------------------------------------------------------------------
# Préparation d'un document
# --------------------------------------------------------------------------
SAISIE_RETRAIT = {
    "civilite": "Monsieur", "nom": "ADOMADE", "prenoms": "Yves", "telephone": "0196739861",
    "lien": "père", "defunt_nom": "ADOMADE", "defunt_prenoms": "Koffi",
    "date_retrait": "24/12/2026", "etablissement": "CHD Goho", "numero": "12",
    "date_signature": "24122026", "signataire": SIGNATAIRE_LABELS["SE"],
}


def test_preparer_retrait():
    pret = preparer("retrait", SAISIE_RETRAIT)
    assert len(pret.parties) == 1
    assert pret.parties[0].titre == "AUTORISATION DE RETRAIT DE CORPS"
    texte = pret.parties[0].paragraphes[0]
    assert "son défunt père" in texte
    assert "autorise" in texte


def test_preparer_signale_toutes_les_erreurs():
    mauvaise = dict(SAISIE_RETRAIT, nom="", telephone="abc", date_retrait="32/13/2026")
    with pytest.raises(ErreursSaisie):
        preparer("retrait", mauvaise)


def test_preparer_ensemble_trio_par_defaut():
    s_ens = dict(SAISIE_RETRAIT, civilite="Madame", nom="HOUESSOU", prenoms="Adjoa",
                  telephone="01 96 00 00 00", lien="mère", defunt_nom="HOUESSOU",
                  defunt_prenoms="Marie", date_retrait="25/12/2026", nature="réception",
                  date_manifestation="02/01/2027", village="Setto", arrondissement="Setto",
                  numero_retrait="13", numero_inhumation="7", numero_manifestation="4",
                  signataire_corps=SIGNATAIRE_LABELS["DAAF"],
                  signataire_manifestation=SIGNATAIRE_LABELS["MAIRE"])
    pret = preparer("ensemble", s_ens)
    assert len(pret.parties) == 3


# --------------------------------------------------------------------------
# Vérifications
# --------------------------------------------------------------------------
def test_doublon_detecte():
    rec = {
        "version": 1, "type": "retrait", "inclure": ["retrait"],
        "saisie": dict(SAISIE_RETRAIT),
        "docx": "Retrait-de-corps_ADOMADE-Yves_2026-12-24.docx",
    }
    d = _dossier_test("doublon")
    (d / "r.json").write_text(json.dumps(rec), encoding="utf-8")
    doubl = doublons(preparer("retrait", SAISIE_RETRAIT), d)
    assert len(doubl) == 1


def test_prochain_numero_depart_vide():
    assert prochain_numero("retrait", dossier=_dossier_test("numero")) == 1


def test_pour_duplication_supprime_les_numeros():
    s = {"nom": "X", "prenoms": "Y", "numero_retrait": "9", "date_signature": "20/12/2026"}
    res = pour_duplication(s)
    assert "numero_retrait" not in res
    assert res["date_signature"] == date_courte(__import__("datetime").date.today())


# --------------------------------------------------------------------------
# Sécurité
# --------------------------------------------------------------------------
def test_securite_hash_pbkdf2():
    enr = hacher_code("1234")
    assert verifier_code("1234", enr)
    assert not verifier_code("4321", enr)
    ancien = {"hash": hashlib.sha256(b"djidja:9999").hexdigest()}
    assert verifier_code("9999", ancien)
    # L'attente dépend du palier (10 essais -> 2 palier = 60 s)
    assert attente(10) == 60
    assert attente(4) == 0


# --------------------------------------------------------------------------
# Restauration : archive invalide refusée
# --------------------------------------------------------------------------
def test_restauration_archive_invalide():
    bad = _dossier_test("restore") / "bad.zip"
    bad.write_bytes(b"pas un zip")
    with pytest.raises(Exception):
        restaurer(bad, _dossier_test("restore"))
