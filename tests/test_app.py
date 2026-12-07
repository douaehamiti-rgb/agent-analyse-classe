"""Tests automatiques de l'application Streamlit (lancée sans navigateur)."""
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import ia

APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture(autouse=True)
def vider_le_cache_de_streamlit():
    """L'état d'Ollama est mémorisé 5 s : on repart de zéro à chaque test."""
    st.cache_data.clear()
    yield


def lancer() -> AppTest:
    return AppTest.from_file(APP, default_timeout=60).run()


def texte_de_la_page(at: AppTest) -> str:
    return " ".join(element.value for element in at.markdown)


def test_l_application_demarre_en_mode_demonstration():
    at = lancer()
    assert not at.exception
    page = texte_de_la_page(at)
    assert "Analyse des résultats de la classe" in page
    assert "Démonstration (données fictives)" in page
    assert "56,4" in page


def test_changer_le_seuil_met_la_page_a_jour():
    at = lancer()
    at.sidebar.slider[0].set_value(70).run()
    assert not at.exception
    assert "3<small>/ 4</small>" in texte_de_la_page(at)


def test_changer_le_nombre_de_questions_met_la_page_a_jour():
    at = lancer()
    at.sidebar.slider[1].set_value(5).run()
    assert not at.exception
    assert '<div class="ea-rank">5</div>' in texte_de_la_page(at)


def test_mon_fichier_sans_fichier_affiche_l_ecran_d_accueil():
    at = lancer()
    at.sidebar.radio[0].set_value("Mon fichier").run()
    assert not at.exception
    page = texte_de_la_page(at)
    assert "Chargez les résultats de votre classe" in page
    assert "Analyse des résultats de la classe" not in page


def test_le_format_csv_demande_les_deux_fichiers():
    at = lancer()
    at.sidebar.radio[0].set_value("Mon fichier").run()
    at.sidebar.radio[1].set_value("CSV (2 fichiers)").run()
    assert not at.exception
    assert "deux fichiers CSV" in texte_de_la_page(at)


# ---------------------------------------------------------------------------
# Étape 5 : l'assistant IA (Ollama est simulé : on ne lance pas le vrai modèle)
# ---------------------------------------------------------------------------
def simuler_ollama(monkeypatch, etat=ia.ETAT_PRET, morceaux=("### Équations\n", "1. Quiz de 5 minutes.\n")):
    appels = []

    def generer_fictif(resume, **options):
        appels.append((resume, options))
        yield from morceaux

    monkeypatch.setattr(ia, "etat_ollama", lambda modele, client=None: etat)
    monkeypatch.setattr(ia, "generer", generer_fictif)
    return appels


def test_le_bouton_est_actif_quand_ollama_est_pret(monkeypatch):
    simuler_ollama(monkeypatch)
    at = lancer()
    assert not at.exception
    assert at.button[0].disabled is False


@pytest.mark.parametrize("etat", [ia.ETAT_HORS_LIGNE, ia.ETAT_MODELE_ABSENT])
def test_le_bouton_est_desactive_quand_ollama_n_est_pas_pret(monkeypatch, etat):
    simuler_ollama(monkeypatch, etat=etat)
    at = lancer()
    assert not at.exception
    assert at.button[0].disabled is True


def test_le_bouton_est_desactive_sans_notion_a_revoir(monkeypatch):
    simuler_ollama(monkeypatch)
    at = lancer()
    at.sidebar.slider[0].set_value(20).run()
    assert at.button[0].disabled is True


def test_generer_affiche_les_recommandations(monkeypatch):
    appels = simuler_ollama(monkeypatch)
    at = lancer()
    at.sidebar.text_input[1].set_value("4e")          # niveau de la classe
    at.button[0].click().run()
    assert not at.exception
    page = texte_de_la_page(at)
    assert "Quiz de 5 minutes" in page
    assert "à vérifier et à adapter par le professeur" in page   # rappel de validation
    resume, options = appels[0]
    assert options["modele"] == ia.MODELE and options["niveau"] == "4e"
    assert "eleve_id" not in str(resume)               # l'IA ne reçoit que le résumé groupé


def test_un_pourcentage_invente_est_signale(monkeypatch):
    simuler_ollama(monkeypatch, morceaux=("Les Équations sont à 91 % de réussite.",))
    at = lancer()
    at.button[0].click().run()
    assert "À vérifier" in texte_de_la_page(at) and "91 %" in texte_de_la_page(at)


def test_un_pourcentage_exact_n_est_pas_signale(monkeypatch):
    simuler_ollama(monkeypatch, morceaux=("Les Équations sont à 47,4 % de réussite.",))
    at = lancer()
    at.button[0].click().run()
    assert "À vérifier" not in texte_de_la_page(at)


def test_une_erreur_de_l_ia_affiche_une_carte_claire(monkeypatch):
    simuler_ollama(monkeypatch)

    def en_panne(resume, **options):
        raise ia.ErreurIA("Ollama ne répond pas.")
        yield  # pragma: no cover

    monkeypatch.setattr(ia, "generer", en_panne)
    at = lancer()
    at.button[0].click().run()
    assert not at.exception
    page = texte_de_la_page(at)
    assert "Génération impossible" in page and "Ollama ne répond pas." in page


def test_changer_les_reglages_masque_puis_restaure_les_recommandations(monkeypatch):
    simuler_ollama(monkeypatch)
    at = lancer()
    at.button[0].click().run()
    assert "Quiz de 5 minutes" in texte_de_la_page(at)
    at.sidebar.slider[0].set_value(60).run()           # un autre seuil = d'autres résultats
    assert "Quiz de 5 minutes" not in texte_de_la_page(at)
    at.sidebar.slider[0].set_value(50).run()           # retour au réglage d'origine
    assert "Quiz de 5 minutes" in texte_de_la_page(at)
