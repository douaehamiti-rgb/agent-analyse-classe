"""Calculs sur les résultats de la classe (étape 3).

Tous les chiffres de l'application viennent d'ici, calculés par pandas : jamais par l'IA.
Les fonctions reçoivent le résultat de loader.charger() (des données déjà vérifiées).

Définitions :
    - réussite d'une question = moyenne des points obtenus / points maximum de la question
    - réussite d'une notion   = points obtenus / points possibles, sur toutes les questions
                                de la notion (une question à 4 points pèse donc plus
                                qu'une question à 2 points)
    - tous les pourcentages sont arrondis à 1 décimale, et les décisions (« à revoir »)
      se basent sur ces valeurs arrondies : le professeur peut vérifier à la main.

Essai rapide en ligne de commande :
    python src/analysis.py data/exemple_classe.xlsx
"""
from __future__ import annotations

import sys

import pandas as pd

import loader
from loader import COLONNE_ID, DonneesClasse

# ---------------------------------------------------------------------------
# Paramètres
# ---------------------------------------------------------------------------
SEUIL_NOTION_A_REVOIR = 50.0  # une notion sous ce pourcentage est « à revoir »
NB_QUESTIONS_FAIBLES = 3      # nombre de questions les moins réussies à afficher
EFFECTIF_MINIMUM = 5          # en dessous, on prévient que les pourcentages sont fragiles
NIVEAU_BON_PCT = 75.0          # à partir de ce pourcentage, le niveau est « bon »


# ---------------------------------------------------------------------------
# Outils internes
# ---------------------------------------------------------------------------
def _notes(donnees: DonneesClasse) -> pd.DataFrame:
    """Le tableau des notes seulement : une ligne par élève, une colonne par question."""
    return donnees.resultats.drop(columns=COLONNE_ID)


def _nombre(valeur: float) -> int | float:
    """Transforme 6.0 en 6 (et laisse 6.5 tel quel), avec un vrai nombre Python."""
    valeur = float(valeur)
    return int(valeur) if valeur.is_integer() else valeur


def _verifier_nombre_positif(nom: str, valeur: int) -> None:
    if valeur < 1:
        raise ValueError(f"{nom} doit être au moins égal à 1 (reçu : {valeur}).")


def _verifier_seuil(seuil: float) -> None:
    if not 0 <= seuil <= 100:
        raise ValueError(f"Le seuil doit être entre 0 et 100 (reçu : {seuil}).")


# ---------------------------------------------------------------------------
# Les calculs
# ---------------------------------------------------------------------------
def reussite_par_question(donnees: DonneesClasse) -> pd.DataFrame:
    """Une ligne par question (dans l'ordre du barème) avec sa réussite en %."""
    tableau = donnees.bareme.copy()
    moyennes = _notes(donnees).mean()
    tableau["moyenne"] = tableau["question"].map(moyennes)
    tableau["reussite_pct"] = (tableau["moyenne"] / tableau["points_max"] * 100).round(1)
    tableau["moyenne"] = tableau["moyenne"].round(2)
    return tableau


def reussite_par_notion(donnees: DonneesClasse) -> pd.DataFrame:
    """Une ligne par notion (dans l'ordre du barème) avec sa réussite en %."""
    notes = _notes(donnees)
    lignes = []
    for notion, groupe in donnees.bareme.groupby("notion", sort=False):
        points_possibles = groupe["points_max"].sum()
        moyenne = notes[list(groupe["question"])].sum(axis=1).mean()  # points par élève, en moyenne
        lignes.append({
            "notion": notion,
            "nb_questions": len(groupe),
            "points_max": _nombre(points_possibles),
            "moyenne": round(float(moyenne), 2),
            "reussite_pct": round(float(moyenne / points_possibles * 100), 1),
        })
    return pd.DataFrame(lignes)


def questions_les_moins_reussies(donnees: DonneesClasse, n: int = NB_QUESTIONS_FAIBLES) -> pd.DataFrame:
    """Les n questions les moins réussies, de la plus faible à la moins faible."""
    _verifier_nombre_positif("n", n)
    classement = reussite_par_question(donnees).sort_values("reussite_pct", kind="stable")
    return classement.head(n).reset_index(drop=True)


def notions_a_revoir(donnees: DonneesClasse, seuil: float = SEUIL_NOTION_A_REVOIR) -> pd.DataFrame:
    """Les notions dont la réussite est STRICTEMENT sous le seuil, de la plus faible à la moins faible."""
    _verifier_seuil(seuil)
    tableau = reussite_par_notion(donnees)
    faibles = tableau[tableau["reussite_pct"] < seuil]
    return faibles.sort_values("reussite_pct", kind="stable").reset_index(drop=True)


def totaux_par_eleve(donnees: DonneesClasse) -> pd.Series:
    """Le total de points de chaque élève (sert à l'histogramme de l'étape 4)."""
    return _notes(donnees).sum(axis=1)


def statistiques_generales(donnees: DonneesClasse) -> dict:
    """Chiffres d'ensemble : effectif, moyenne, médiane, minimum, maximum, réussite globale."""
    totaux = totaux_par_eleve(donnees)
    points_total = donnees.bareme["points_max"].sum()
    return {
        "nb_eleves": int(len(totaux)),
        "nb_questions": int(len(donnees.bareme)),
        "points_total": _nombre(points_total),
        "moyenne": _nombre(round(float(totaux.mean()), 2)),
        "mediane": _nombre(round(float(totaux.median()), 2)),
        "minimum": _nombre(totaux.min()),
        "maximum": _nombre(totaux.max()),
        "reussite_globale_pct": round(float(totaux.mean() / points_total * 100), 1),
    }


# ---------------------------------------------------------------------------
# Niveaux (servent aux couleurs de l'interface)
# ---------------------------------------------------------------------------
def niveau(pourcentage: float, seuil: float = SEUIL_NOTION_A_REVOIR, seuil_bon: float = NIVEAU_BON_PCT) -> str:
    """Classe un pourcentage : « faible » (sous le seuil), « moyen » ou « bon » (à partir de seuil_bon)."""
    if seuil > seuil_bon:
        raise ValueError(f"Le seuil ({seuil}) ne peut pas dépasser le seuil « bon » ({seuil_bon}).")
    if pourcentage < seuil:
        return "faible"
    if pourcentage < seuil_bon:
        return "moyen"
    return "bon"


def repartition_par_niveau(
    donnees: DonneesClasse,
    seuil: float = SEUIL_NOTION_A_REVOIR,
    seuil_bon: float = NIVEAU_BON_PCT,
) -> dict[str, int]:
    """Nombre d'élèves par niveau, d'après leur total de points : {« faible », « moyen », « bon »}."""
    points_total = donnees.bareme["points_max"].sum()
    pourcentages = (totaux_par_eleve(donnees) / points_total * 100).round(1)
    comptes = {"faible": 0, "moyen": 0, "bon": 0}
    for pourcentage in pourcentages:
        comptes[niveau(float(pourcentage), seuil, seuil_bon)] += 1
    return comptes


# ---------------------------------------------------------------------------
# Le résumé destiné à l'IA (l'IA ne verra JAMAIS les lignes des élèves)
# ---------------------------------------------------------------------------
def _avertissements(nb_eleves: int, par_notion: pd.DataFrame) -> list[str]:
    """Rappels honnêtes sur la fiabilité des chiffres."""
    messages = []
    if nb_eleves < EFFECTIF_MINIMUM:
        messages.append(f"Effectif très faible ({nb_eleves} élève(s)) : les pourcentages sont peu fiables.")
    for notion in par_notion.loc[par_notion["nb_questions"] == 1, "notion"]:
        messages.append(f"La notion « {notion} » ne repose que sur une seule question.")
    return messages


def resume_pour_ia(
    donnees: DonneesClasse,
    nb_questions: int = NB_QUESTIONS_FAIBLES,
    seuil: float = SEUIL_NOTION_A_REVOIR,
) -> dict:
    """Résumé groupé par question et par notion : aucun identifiant d'élève, aucune note individuelle."""
    stats = statistiques_generales(donnees)
    par_notion = reussite_par_notion(donnees)
    return {
        "nb_eleves": stats["nb_eleves"],
        "reussite_globale_pct": stats["reussite_globale_pct"],
        "seuil_notion_a_revoir_pct": seuil,
        "notions": par_notion[["notion", "reussite_pct"]].to_dict("records"),
        "notions_a_revoir": notions_a_revoir(donnees, seuil)[["notion", "reussite_pct"]].to_dict("records"),
        "questions_faibles": questions_les_moins_reussies(donnees, nb_questions)[
            ["question", "notion", "reussite_pct"]
        ].to_dict("records"),
        "avertissements": _avertissements(stats["nb_eleves"], par_notion),
    }


# ---------------------------------------------------------------------------
# Essai en ligne de commande
# ---------------------------------------------------------------------------
def main(arguments: list[str]) -> int:
    """Affiche tous les calculs pour un fichier. Retourne 0 si tout va bien, 1 si le fichier est refusé."""
    if not 1 <= len(arguments) <= 2:
        print("Usage : python src/analysis.py resultats.xlsx")
        print("        python src/analysis.py resultats.csv bareme.csv")
        return 2
    try:
        donnees = loader.charger(*arguments)
    except loader.ErreurFichier as erreur:
        print(f"Fichier refusé : {erreur}")
        return 1

    stats = statistiques_generales(donnees)
    print("=== Classe ===")
    print(f"Élèves : {stats['nb_eleves']} | Questions : {stats['nb_questions']} | "
          f"Total possible : {stats['points_total']} points")
    print(f"Moyenne : {stats['moyenne']} ({stats['reussite_globale_pct']} %) | "
          f"Médiane : {stats['mediane']} | Minimum : {stats['minimum']} | Maximum : {stats['maximum']}")
    print("\n=== Réussite par question ===")
    print(reussite_par_question(donnees).to_string(index=False))
    print("\n=== Réussite par notion ===")
    print(reussite_par_notion(donnees).to_string(index=False))
    print(f"\n=== {NB_QUESTIONS_FAIBLES} questions les moins réussies ===")
    print(questions_les_moins_reussies(donnees)[["question", "notion", "reussite_pct"]].to_string(index=False))
    print(f"\n=== Notions à revoir (sous {SEUIL_NOTION_A_REVOIR:g} %) ===")
    a_revoir = notions_a_revoir(donnees)
    print(a_revoir[["notion", "reussite_pct"]].to_string(index=False) if not a_revoir.empty else "Aucune.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
