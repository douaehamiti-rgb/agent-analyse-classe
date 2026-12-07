"""Tests automatiques de l'étape 3 : les calculs sont-ils exacts ?

Les petits exemples (2 élèves, 3 questions) ont été calculés À LA MAIN, dans les commentaires :
si le code et la main ne sont pas d'accord, le test échoue.
"""
import json

import pandas as pd
import pytest

import analysis
import generer_donnees as gd
import loader


@pytest.fixture
def mini():
    """Mini-classe calculable à la main.

        Élève  Q1 (/4, notion N)  Q2 (/2, notion N)  Q3 (/3, notion M)
        E1            4                  2                  0
        E2            2                  0                  0

    Q1 : moyenne 3 sur 4 = 75 %      Q2 : moyenne 1 sur 2 = 50 %      Q3 : 0 sur 3 = 0 %
    Totaux : E1 = 6, E2 = 2  ->  moyenne 4, médiane 4, sur 9 points = 44,4 %
    Notion N : moyenne 4 points sur 6 possibles = 66,7 %  (et non 62,5 % = moyenne de 75 et 50)
    """
    resultats = pd.DataFrame({"eleve_id": ["E1", "E2"], "Q1": [4, 2], "Q2": [2, 0], "Q3": [0, 0]})
    bareme = pd.DataFrame({"question": ["Q1", "Q2", "Q3"], "notion": ["N", "N", "M"],
                           "points_max": [4, 2, 3]})
    return loader.valider(resultats, bareme)


@pytest.fixture
def classe():
    """La classe fictive de 28 élèves (étape 1)."""
    return loader.valider(gd.creer_resultats(), gd.creer_bareme())


# ---------------------------------------------------------------------------
# Réussite par question et par notion
# ---------------------------------------------------------------------------
def test_reussite_par_question_calculee_a_la_main(mini):
    tableau = analysis.reussite_par_question(mini)
    assert list(tableau["question"]) == ["Q1", "Q2", "Q3"]
    assert list(tableau["moyenne"]) == [3.0, 1.0, 0.0]
    assert list(tableau["reussite_pct"]) == [75.0, 50.0, 0.0]


def test_reussite_par_notion_est_ponderee_par_les_points(mini):
    tableau = analysis.reussite_par_notion(mini).set_index("notion")
    assert tableau.loc["N", "reussite_pct"] == 66.7
    assert tableau.loc["N", "nb_questions"] == 2
    assert tableau.loc["N", "points_max"] == 6
    assert tableau.loc["M", "reussite_pct"] == 0.0


def test_resultats_de_la_classe_fictive_verifies_independamment(classe):
    """Valeurs recalculées avec du Python simple (sans pandas) pendant la conception."""
    par_question = analysis.reussite_par_question(classe).set_index("question")["reussite_pct"]
    assert par_question.to_dict() == {"Q1": 76.8, "Q2": 65.5, "Q3": 55.4, "Q4": 36.9,
                                      "Q5": 69.6, "Q6": 41.7, "Q7": 67.0, "Q8": 23.8}
    par_notion = analysis.reussite_par_notion(classe).set_index("notion")["reussite_pct"]
    assert par_notion.to_dict() == {"Fractions": 71.9, "Équations": 47.4,
                                    "Géométrie": 57.7, "Proportionnalité": 48.5}


def test_les_notes_decimales_sont_prises_en_compte():
    resultats = pd.DataFrame({"eleve_id": ["E1", "E2"], "Q1": [2.5, 3.5]})
    bareme = pd.DataFrame({"question": ["Q1"], "notion": ["N"], "points_max": [4]})
    donnees = loader.valider(resultats, bareme)
    assert analysis.reussite_par_question(donnees).loc[0, "reussite_pct"] == 75.0


# ---------------------------------------------------------------------------
# Classements : questions les moins réussies, notions à revoir
# ---------------------------------------------------------------------------
def test_questions_les_moins_reussies_classees_de_la_plus_faible(classe):
    tableau = analysis.questions_les_moins_reussies(classe, 3)
    assert list(tableau["question"]) == ["Q8", "Q4", "Q6"]


def test_demander_plus_de_questions_qu_il_n_y_en_a_renvoie_tout(mini):
    assert len(analysis.questions_les_moins_reussies(mini, 10)) == 3


def test_en_cas_d_egalite_on_garde_l_ordre_du_bareme():
    resultats = pd.DataFrame({"eleve_id": ["E1"], "Q1": [2], "Q2": [2], "Q3": [4]})
    bareme = pd.DataFrame({"question": ["Q1", "Q2", "Q3"], "notion": ["A", "B", "C"],
                           "points_max": [4, 4, 4]})
    tableau = analysis.questions_les_moins_reussies(loader.valider(resultats, bareme), 2)
    assert list(tableau["question"]) == ["Q1", "Q2"]


def test_notions_a_revoir_avec_le_seuil_par_defaut(classe):
    tableau = analysis.notions_a_revoir(classe)
    assert list(tableau["notion"]) == ["Équations", "Proportionnalité"]


def test_le_seuil_est_strict(mini):
    assert analysis.notions_a_revoir(mini, 0).empty                 # 0,0 n'est pas < 0
    assert list(analysis.notions_a_revoir(mini, 66.7)["notion"]) == ["M"]  # 66,7 n'est pas < 66,7
    assert list(analysis.notions_a_revoir(mini, 100)["notion"]) == ["M", "N"]


@pytest.mark.parametrize("appel", [
    lambda d: analysis.questions_les_moins_reussies(d, 0),
    lambda d: analysis.notions_a_revoir(d, -1),
    lambda d: analysis.notions_a_revoir(d, 101),
    lambda d: analysis.resume_pour_ia(d, nb_questions=0),
])
def test_refuse_les_parametres_invalides(mini, appel):
    with pytest.raises(ValueError):
        appel(mini)


# ---------------------------------------------------------------------------
# Statistiques générales
# ---------------------------------------------------------------------------
def test_totaux_par_eleve(mini):
    assert list(analysis.totaux_par_eleve(mini)) == [6, 2]


def test_statistiques_generales_calculees_a_la_main(mini):
    assert analysis.statistiques_generales(mini) == {
        "nb_eleves": 2, "nb_questions": 3, "points_total": 9,
        "moyenne": 4, "mediane": 4, "minimum": 2, "maximum": 6,
        "reussite_globale_pct": 44.4,
    }


def test_statistiques_de_la_classe_fictive(classe):
    stats = analysis.statistiques_generales(classe)
    assert (stats["nb_eleves"], stats["points_total"]) == (28, 28)
    assert (stats["moyenne"], stats["mediane"], stats["minimum"], stats["maximum"]) == (15.79, 15, 11, 20)
    assert stats["reussite_globale_pct"] == 56.4


# ---------------------------------------------------------------------------
# Niveaux
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("pourcentage, attendu", [
    (0, "faible"), (49.9, "faible"), (50, "moyen"), (74.9, "moyen"), (75, "bon"), (100, "bon"),
])
def test_niveau_selon_les_seuils(pourcentage, attendu):
    assert analysis.niveau(pourcentage) == attendu


def test_niveau_avec_un_seuil_personnalise():
    assert analysis.niveau(60, seuil=65) == "faible"
    assert analysis.niveau(65, seuil=65) == "moyen"


def test_niveau_refuse_un_seuil_superieur_au_seuil_bon():
    with pytest.raises(ValueError):
        analysis.niveau(50, seuil=80)


def test_repartition_par_niveau_calculee_a_la_main(mini):
    # E1 : 6 sur 9 = 66,7 % (moyen)   E2 : 2 sur 9 = 22,2 % (faible)
    assert analysis.repartition_par_niveau(mini) == {"faible": 1, "moyen": 1, "bon": 0}


def test_la_repartition_compte_tous_les_eleves(classe):
    repartition = analysis.repartition_par_niveau(classe)
    assert sum(repartition.values()) == 28
    assert set(repartition) == {"faible", "moyen", "bon"}


# ---------------------------------------------------------------------------
# Résumé destiné à l'IA
# ---------------------------------------------------------------------------
def test_le_resume_ne_contient_aucune_donnee_d_eleve(classe):
    texte = json.dumps(analysis.resume_pour_ia(classe), ensure_ascii=False)
    assert "eleve_id" not in texte
    assert not any(identifiant in texte for identifiant in classe.resultats["eleve_id"])


def test_le_resume_est_convertible_en_json(classe):
    resume = analysis.resume_pour_ia(classe)
    assert json.loads(json.dumps(resume)) == resume  # aucun type exotique (numpy...)


def test_contenu_du_resume(classe):
    resume = analysis.resume_pour_ia(classe)
    assert resume["nb_eleves"] == 28
    assert resume["reussite_globale_pct"] == 56.4
    assert len(resume["notions"]) == 4
    assert [n["notion"] for n in resume["notions_a_revoir"]] == ["Équations", "Proportionnalité"]
    assert [q["question"] for q in resume["questions_faibles"]] == ["Q8", "Q4", "Q6"]
    assert set(resume["questions_faibles"][0]) == {"question", "notion", "reussite_pct"}


def test_avertissement_effectif_tres_faible(mini):
    messages = analysis.resume_pour_ia(mini)["avertissements"]
    assert any("Effectif très faible" in m for m in messages)


def test_avertissement_notion_basee_sur_une_seule_question(mini):
    messages = analysis.resume_pour_ia(mini)["avertissements"]
    assert any("« M »" in m for m in messages)


def test_pas_d_avertissement_pour_la_classe_fictive(classe):
    assert analysis.resume_pour_ia(classe)["avertissements"] == []


# ---------------------------------------------------------------------------
# Sécurité et ligne de commande
# ---------------------------------------------------------------------------
def test_les_calculs_ne_modifient_pas_les_donnees(classe):
    avant_resultats, avant_bareme = classe.resultats.copy(), classe.bareme.copy()
    analysis.reussite_par_question(classe)
    analysis.reussite_par_notion(classe)
    analysis.questions_les_moins_reussies(classe)
    analysis.notions_a_revoir(classe)
    analysis.statistiques_generales(classe)
    analysis.resume_pour_ia(classe)
    pd.testing.assert_frame_equal(classe.resultats, avant_resultats)
    pd.testing.assert_frame_equal(classe.bareme, avant_bareme)


def test_ligne_de_commande(tmp_path, capsys):
    gd.sauvegarder(gd.creer_resultats(), gd.creer_bareme(), tmp_path)
    assert analysis.main([str(tmp_path / "exemple_classe.xlsx")]) == 0
    sortie = capsys.readouterr().out
    assert "Réussite par question" in sortie
    assert "Q8" in sortie


def test_ligne_de_commande_fichier_refuse(tmp_path, capsys):
    assert analysis.main([str(tmp_path / "absent.xlsx")]) == 1
    assert "Fichier refusé" in capsys.readouterr().out
