"""Tests automatiques de l'étape 1 : les données fictives sont-elles correctes ?"""
import pandas as pd
import pytest

import generer_donnees as gd

COLONNES_PERSONNELLES = {"nom", "prenom", "prénom", "email", "e-mail", "adresse", "name"}


@pytest.fixture
def donnees():
    """Données fraîches pour chaque test."""
    return gd.creer_resultats(), gd.creer_bareme()


def test_forme_du_tableau(donnees):
    resultats, _ = donnees
    assert resultats.shape == (gd.NB_ELEVES, len(gd.QUESTIONS) + 1)


def test_identifiants_anonymes_et_uniques(donnees):
    resultats, _ = donnees
    assert resultats["eleve_id"].is_unique
    assert resultats["eleve_id"].str.fullmatch(r"E\d{3}").all()


def test_notes_dans_les_limites(donnees):
    resultats, bareme = donnees
    for _, ligne in bareme.iterrows():
        assert resultats[ligne["question"]].between(0, ligne["points_max"]).all()


def test_aucune_colonne_personnelle(donnees):
    resultats, bareme = donnees
    colonnes = {c.lower() for c in [*resultats.columns, *bareme.columns]}
    assert not colonnes & COLONNES_PERSONNELLES


def test_generation_reproductible():
    assert gd.creer_resultats().equals(gd.creer_resultats())


def test_sauvegarde_cree_les_trois_fichiers(tmp_path):
    fichiers = gd.sauvegarder(gd.creer_resultats(), gd.creer_bareme(), tmp_path)
    assert all(fichier.exists() for fichier in fichiers)
    assert pd.ExcelFile(tmp_path / "exemple_classe.xlsx").sheet_names == ["resultats", "bareme"]


def test_verifier_detecte_une_note_impossible(donnees):
    resultats, bareme = donnees
    resultats.loc[0, "Q1"] = 99
    with pytest.raises(ValueError):
        gd.verifier(resultats, bareme)