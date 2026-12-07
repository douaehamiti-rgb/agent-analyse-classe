"""Tests automatiques de l'étape 4 : le HTML du tableau de bord est-il correct et sûr ?"""
import re
from html.parser import HTMLParser

import pandas as pd
import pytest

import analysis
import generer_donnees as gd
import loader
import ui

ELEMENTS_DE_DESSIN = {"circle", "line", "path", "polyline", "polygon", "rect"}  # pas de balise fermante


class Verificateur(HTMLParser):
    """Vérifie que chaque balise ouverte est bien fermée, dans le bon ordre."""

    def __init__(self):
        super().__init__()
        self.pile, self.erreurs = [], []

    def handle_starttag(self, balise, attributs):
        if balise not in ELEMENTS_DE_DESSIN:
            self.pile.append(balise)

    def handle_endtag(self, balise):
        if balise in ELEMENTS_DE_DESSIN:
            return
        if self.pile and self.pile[-1] == balise:
            self.pile.pop()
        else:
            self.erreurs.append(balise)


def est_bien_forme(html: str) -> bool:
    verificateur = Verificateur()
    verificateur.feed(html)
    return not verificateur.pile and not verificateur.erreurs


@pytest.fixture
def classe():
    return loader.valider(gd.creer_resultats(), gd.creer_bareme())


def page(donnees, origine="Démonstration", seuil=50.0, nb_questions=3):
    return ui.tableau_de_bord(donnees, origine, seuil, nb_questions)


# ---------------------------------------------------------------------------
# Petits outils
# ---------------------------------------------------------------------------
def test_echapper_neutralise_le_html_et_le_dollar():
    assert ui._e('<img src=x onerror="a()">') == "&lt;img src=x onerror=&quot;a()&quot;&gt;"
    assert ui._e("5 $ et 6 $") == "5 &#36; et 6 &#36;"
    assert ui._e("Q&A") == "Q&amp;A"


@pytest.mark.parametrize("valeur, attendu", [(15.79, "15,79"), (28, "28"), (56.4, "56,4"), (0.1 + 0.2, "0,3")])
def test_format_francais_des_nombres(valeur, attendu):
    assert ui.fmt(valeur) == attendu


def test_format_des_pourcentages():
    assert ui.fmt_pct(56.4) == "56,4\u00a0%"
    assert ui.fmt_pct(100) == "100,0\u00a0%"


def test_pourcentages_css_bornes():
    assert ui._css_pct(-5) == "0.0"
    assert ui._css_pct(250) == "100.0"
    assert ui._css_pct(56.44) == "56.4"


# ---------------------------------------------------------------------------
# Le style
# ---------------------------------------------------------------------------
def test_le_css_est_sur_une_seule_ligne_et_equilibre():
    css = ui.css()
    assert "\n" not in css
    assert css.count("{") == css.count("}")


def test_la_balise_style_entoure_le_css():
    assert ui.balise_style().startswith("<style>") and ui.balise_style().endswith("</style>")


# ---------------------------------------------------------------------------
# La page complète
# ---------------------------------------------------------------------------
def test_la_page_est_une_seule_ligne_sans_ligne_vide(classe):
    assert "\n" not in page(classe)  # sinon le lecteur Markdown de Streamlit casserait la mise en page


def test_la_page_est_du_html_bien_forme(classe):
    assert est_bien_forme(page(classe))


def test_la_page_contient_les_chiffres_cles(classe):
    html = page(classe)
    for attendu in ["28", "15,79", "56,4", "Équations", "47,4", "Proportionnalité", "Q8", "23,8", "À revoir"]:
        assert attendu in html


def test_la_page_ne_montre_aucun_identifiant_d_eleve(classe):
    html = page(classe)
    assert "eleve_id" not in html
    assert not any(identifiant in html for identifiant in classe.resultats["eleve_id"])


def test_les_largeurs_et_hauteurs_restent_entre_0_et_100(classe):
    valeurs = [float(v) for v in re.findall(r"(?:height|width):(\d+(?:\.\d+)?)%", page(classe))]
    assert valeurs and all(0 <= v <= 100 for v in valeurs)


def test_la_legende_suit_le_seuil(classe):
    assert "Faible (&lt; 60 %)" in page(classe, seuil=60.0)


def test_le_nombre_de_notions_a_revoir_suit_le_seuil(classe):
    assert "3<small>/ 4</small>" in page(classe, seuil=70.0)   # Fractions (71,9) reste au-dessus
    assert "Aucune notion sous le seuil" in page(classe, seuil=20.0)


def test_le_nombre_de_questions_affichees_suit_le_reglage(classe):
    html = page(classe, nb_questions=5)
    assert '<div class="ea-rank">5</div>' in html
    assert '<div class="ea-rank">6</div>' not in html


# ---------------------------------------------------------------------------
# Sécurité : un fichier ne doit jamais pouvoir injecter du code
# ---------------------------------------------------------------------------
def test_une_notion_piegee_est_echappee():
    resultats, bareme = gd.creer_resultats(), gd.creer_bareme()
    bareme.loc[0, "notion"] = "<img src=x onerror=alert(1)>$$"
    html = page(loader.valider(resultats, bareme))
    assert "<img" not in html
    assert "&lt;img" in html
    assert "$$" not in html
    assert est_bien_forme(html)


def test_un_nom_de_fichier_piege_est_echappe(classe):
    html = page(classe, origine="<script>alert(1)</script>.xlsx")
    assert "<script" not in html
    assert "&lt;script&gt;" in html


def test_le_message_d_erreur_est_echappe():
    html = ui.carte_erreur("Colonne <b>nom</b> refusée")
    assert "<b>nom</b>" not in html
    assert est_bien_forme(html) and "\n" not in html


def test_l_ecran_d_accueil_est_bien_forme():
    html = ui.etat_vide("Format attendu : <test>")
    assert est_bien_forme(html) and "\n" not in html and "<test>" not in html


# ---------------------------------------------------------------------------
# Cas limites
# ---------------------------------------------------------------------------
def test_un_seul_eleve_et_une_seule_question():
    donnees = loader.valider(pd.DataFrame({"eleve_id": ["E1"], "Q1": [2]}),
                             pd.DataFrame({"question": ["Q1"], "notion": ["N"], "points_max": [4]}))
    html = page(donnees)
    assert est_bien_forme(html)
    assert "Effectif très faible" in html          # avertissement visible
    assert "ne repose que sur une seule question" in html


def test_beaucoup_de_questions_elargit_le_graphique():
    questions = [f"Q{i}" for i in range(1, 31)]
    resultats = pd.DataFrame({"eleve_id": ["E1", "E2"], **{q: [1, 2] for q in questions}})
    bareme = pd.DataFrame({"question": questions, "notion": ["A", "B"] * 15, "points_max": [2] * 30})
    html = page(loader.valider(resultats, bareme))
    assert est_bien_forme(html)
    assert "min-width:1422px" in html              # 42 + 30 x 46


def test_tous_les_eleves_au_maximum():
    resultats = pd.DataFrame({"eleve_id": ["E1", "E2"], "Q1": [4, 4]})
    bareme = pd.DataFrame({"question": ["Q1"], "notion": ["N"], "points_max": [4]})
    html = page(loader.valider(resultats, bareme))
    assert est_bien_forme(html)
    assert "100,0" in html


def test_l_anneau_compte_tous_les_eleves(classe):
    html = ui.anneau_niveaux(analysis.repartition_par_niveau(classe), 50.0)
    assert "<b>28</b><span>élèves</span>" in html


# ---------------------------------------------------------------------------
# Étape 5 : le panneau de l'assistant IA
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("etat, libelle, message", [
    ("pret", "prêt", "uniquement"),
    ("hors_ligne", "hors ligne", "Ollama ne répond pas"),
    ("modele_absent", "modèle absent", "ollama pull qwen3.5:4b"),
])
def test_le_panneau_ia_suit_l_etat_d_ollama(classe, etat, libelle, message):
    html = ui.tableau_de_bord(classe, "Démo", 50.0, 3, "qwen3.5:4b", etat)
    assert est_bien_forme(html) and "\n" not in html
    assert libelle in html
    assert message in html


def test_les_etats_de_l_interface_correspondent_a_ceux_du_module_ia():
    import ia
    assert {ia.ETAT_PRET, ia.ETAT_HORS_LIGNE, ia.ETAT_MODELE_ABSENT} == set(ui._ETATS_IA)


def test_l_en_tete_affiche_le_modele_et_l_etat(classe):
    html = ui.tableau_de_bord(classe, "Démo", 50.0, 3, "qwen3.5:4b", "pret")
    assert "IA locale : qwen3.5:4b · prêt" in html


def test_un_etat_inconnu_est_traite_comme_hors_ligne(classe):
    assert "hors ligne" in ui.tableau_de_bord(classe, "Démo", 50.0, 3, "m", "nimporte-quoi")


def test_le_panneau_ia_sans_notion_a_revoir(classe):
    html = ui.tableau_de_bord(classe, "Démo", 20.0, 3, "qwen3.5:4b", "pret")
    assert "rien à remédier" in html


def test_le_nom_du_modele_est_echappe(classe):
    html = ui.tableau_de_bord(classe, "Démo", 50.0, 3, "<b>x</b>", "pret")
    assert "<b>x</b>" not in html and "&lt;b&gt;x&lt;/b&gt;" in html
    assert est_bien_forme(html)


def test_le_bandeau_est_echappe_et_sur_une_ligne():
    html = ui.bandeau(["Attention <b>75 %</b>"])
    assert "<b>75" not in html and "\n" not in html and est_bien_forme(html)


def test_la_carte_d_erreur_accepte_un_titre():
    assert "Génération impossible" in ui.carte_erreur("Oups", titre="Génération impossible")
