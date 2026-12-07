"""Génère des données FICTIVES de résultats de classe.

Ces données servent à développer et à démontrer l'application sans jamais
utiliser de vraies données d'élèves : chaque élève est identifié seulement
par un code (E001, E002, ...).

Fichiers créés dans le dossier data/ :
    - resultats_exemple.csv : une ligne par élève, une colonne par question
    - bareme_exemple.csv    : la correspondance question / notion / points max
    - exemple_classe.xlsx   : les deux tableaux, sur les feuilles
                              « resultats » et « bareme »

Utilisation (depuis le dossier du projet) :
    python src/generer_donnees.py
"""
from __future__ import annotations

import random
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------------
# Paramètres
# ---------------------------------------------------------------------------
GRAINE = 42        # même graine = mêmes notes à chaque exécution
NB_ELEVES = 28     # taille de la classe fictive
ECART_TYPE = 0.25  # dispersion des notes autour du niveau moyen d'une question

# Dossier data/ situé à côté de src/, quel que soit l'endroit d'où on lance le script
DOSSIER_DATA = Path(__file__).resolve().parent.parent / "data"

# Une ligne par question : (question, notion, points maximum, niveau moyen voulu)
# Le niveau va de 0 (personne ne réussit) à 1 (tout le monde réussit).
# Q4 et Q8 sont volontairement difficiles : l'application aura des faiblesses à repérer.
QUESTIONS: list[tuple[str, str, int, float]] = [
    ("Q1", "Fractions", 4, 0.80),
    ("Q2", "Fractions", 3, 0.65),
    ("Q3", "Équations", 4, 0.55),
    ("Q4", "Équations", 3, 0.30),
    ("Q5", "Géométrie", 4, 0.70),
    ("Q6", "Géométrie", 3, 0.45),
    ("Q7", "Proportionnalité", 4, 0.60),
    ("Q8", "Proportionnalité", 3, 0.25),
]


# ---------------------------------------------------------------------------
# Fonctions
# ---------------------------------------------------------------------------
def creer_bareme() -> pd.DataFrame:
    """Retourne le barème : une ligne par question, avec sa notion et ses points."""
    return pd.DataFrame(
        [(question, notion, points_max) for question, notion, points_max, _ in QUESTIONS],
        columns=["question", "notion", "points_max"],
    )


def creer_resultats(nb_eleves: int = NB_ELEVES, graine: int = GRAINE) -> pd.DataFrame:
    """Retourne les notes fictives : une ligne par élève, une colonne par question."""
    generateur = random.Random(graine)  # générateur propre à cette fonction
    lignes = []
    for numero in range(1, nb_eleves + 1):
        ligne = {"eleve_id": f"E{numero:03d}"}  # E001, E002, ...
        for question, _notion, points_max, niveau in QUESTIONS:
            taux = generateur.gauss(niveau, ECART_TYPE)  # réussite autour du niveau voulu
            taux = min(1.0, max(0.0, taux))              # on reste entre 0 % et 100 %
            ligne[question] = round(taux * points_max)   # note entière
        lignes.append(ligne)
    return pd.DataFrame(lignes)


def verifier(resultats: pd.DataFrame, bareme: pd.DataFrame) -> None:
    """Vérifie la cohérence des données. Lève une ValueError au moindre problème."""
    colonnes_attendues = ["eleve_id", *bareme["question"]]
    if list(resultats.columns) != colonnes_attendues:
        raise ValueError(f"Colonnes inattendues : {list(resultats.columns)}")
    if resultats["eleve_id"].duplicated().any():
        raise ValueError("Des identifiants d'élèves sont en double.")
    for _, ligne in bareme.iterrows():
        notes = resultats[ligne["question"]]
        if notes.min() < 0 or notes.max() > ligne["points_max"]:
            raise ValueError(f"Notes hors limites pour {ligne['question']}.")


def sauvegarder(resultats: pd.DataFrame, bareme: pd.DataFrame,
                dossier: Path = DOSSIER_DATA) -> list[Path]:
    """Enregistre les 2 fichiers CSV et le fichier Excel. Retourne leurs chemins."""
    dossier.mkdir(parents=True, exist_ok=True)
    chemin_resultats = dossier / "resultats_exemple.csv"
    chemin_bareme = dossier / "bareme_exemple.csv"
    chemin_excel = dossier / "exemple_classe.xlsx"

    # utf-8-sig : Excel sous Windows affiche correctement les accents
    resultats.to_csv(chemin_resultats, index=False, encoding="utf-8-sig")
    bareme.to_csv(chemin_bareme, index=False, encoding="utf-8-sig")

    with pd.ExcelWriter(chemin_excel, engine="openpyxl") as ecrivain:
        resultats.to_excel(ecrivain, sheet_name="resultats", index=False)
        bareme.to_excel(ecrivain, sheet_name="bareme", index=False)

    return [chemin_resultats, chemin_bareme, chemin_excel]


def main() -> None:
    """Crée, vérifie et enregistre les données fictives."""
    bareme = creer_bareme()
    resultats = creer_resultats()
    verifier(resultats, bareme)
    fichiers = sauvegarder(resultats, bareme)

    print("Fichiers créés :")
    for fichier in fichiers:
        print(f"  - {fichier.name}")
    print()
    print(resultats.head())
    print("Taille du tableau :", resultats.shape)


if __name__ == "__main__":
    main()