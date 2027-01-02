import pytest

from autorisations import appareils, qr


@pytest.fixture
def telephone(tmp_path, monkeypatch):
    def choisir(nom):
        monkeypatch.setenv("AUTORISATIONS_SORTIES", str(tmp_path / nom / "sorties"))
    return choisir


def test_validation_d_un_appareil(telephone):
    telephone("agent")
    demande = appareils.creer_demande()
    telephone("chef")
    genre, (cle,) = appareils.lire_fichier(demande)
    assert genre == "demande"
    with pytest.raises(appareils.ErreurAppareil):
        appareils.valider(cle)
    appareils.devenir_responsable()
    validation = appareils.valider(cle)
    with pytest.raises(appareils.ErreurAppareil):
        appareils.importer_validation(*appareils.lire_fichier(validation)[1])
    telephone("agent")
    appareils.importer_validation(*appareils.lire_fichier(validation)[1])
    assert appareils.certificat()
    assert not appareils.est_responsable()


def test_copie_de_secours(telephone):
    telephone("chef")
    appareils.devenir_responsable()
    principale = appareils.publier_cle_principale().read_text()
    with pytest.raises(appareils.ErreurAppareil):
        appareils.creer_secours("1234")
    genre, contenu = appareils.lire_fichier(appareils.creer_secours("0123456789"))
    assert genre == "secours"
    telephone("nouveau")
    with pytest.raises(appareils.ErreurAppareil):
        appareils.restaurer_secours(contenu, "9999999999")
    appareils.restaurer_secours(contenu, "0123456789")
    assert appareils.publier_cle_principale().read_text() == principale
    assert appareils.certificat()
    assert qr.cle_publique()
