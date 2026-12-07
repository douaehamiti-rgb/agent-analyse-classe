"""Import et vérification des fichiers de résultats (étape 2).

Le professeur fournit :
    - soit UN fichier Excel (.xlsx) avec deux feuilles : « resultats » et « bareme » ;
    - soit DEUX fichiers CSV : les résultats et le barème.

Ce module lit le fichier EN MÉMOIRE (rien n'est écrit sur le disque), vérifie qu'il est
correct et anonymisé, puis renvoie deux tableaux propres. Au moindre problème, il lève
une ErreurFichier dont le message est écrit pour être lu par le professeur.

Essai rapide en ligne de commande :
    python src/loader.py data/exemple_classe.xlsx
    python src/loader.py data/resultats_exemple.csv data/bareme_exemple.csv
"""
from __future__ import annotations

import io
import re
import sys
import unicodedata
from pathlib import Path
from typing import BinaryIO, NamedTuple

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Paramètres
# ---------------------------------------------------------------------------
TAILLE_MAX_OCTETS = 5 * 1024 * 1024  # 5 Mo : largement assez pour une classe

EXTENSIONS_EXCEL = {".xlsx", ".xlsm"}
EXTENSIONS_CSV = {".csv"}

FEUILLE_RESULTATS = "resultats"
FEUILLE_BAREME = "bareme"
COLONNE_ID = "eleve_id"
COLONNES_BAREME = ["question", "notion", "points_max"]

# Mots qui, dans un nom de colonne, trahissent une donnée personnelle (sans accents)
MOTS_PERSONNELS = {
    "nom", "prenom", "name", "firstname", "lastname", "surname",
    "email", "mail", "adresse", "telephone", "tel", "portable", "naissance",
}

# Un identifiant anonyme est un code sans espace qui contient au moins un chiffre (E001)
MODELE_IDENTIFIANT = r"\S*\d\S*"

Source = str | Path | BinaryIO  # un chemin, ou un fichier déjà ouvert (ex. envoi Streamlit)


class ErreurFichier(ValueError):
    """Le fichier fourni est invalide. Le message est destiné au professeur."""


class DonneesClasse(NamedTuple):
    """Résultat d'un import réussi : les deux tableaux validés."""
    resultats: pd.DataFrame  # eleve_id + une colonne de notes par question
    bareme: pd.DataFrame     # question, notion, points_max


# ---------------------------------------------------------------------------
# Lecture des fichiers (tout se passe en mémoire)
# ---------------------------------------------------------------------------
def _nom_fichier(source: Source) -> str:
    if isinstance(source, (str, Path)):
        return Path(source).name
    return str(getattr(source, "name", ""))


def _extension(source: Source) -> str:
    return Path(_nom_fichier(source)).suffix.lower()


def _lire_octets(source: Source) -> bytes:
    """Lit tout le contenu du fichier (chemin ou fichier ouvert) sous forme d'octets."""
    if isinstance(source, (str, Path)):
        try:
            octets = Path(source).read_bytes()
        except FileNotFoundError as erreur:
            raise ErreurFichier(f"Fichier introuvable : {_nom_fichier(source)}.") from erreur
        except OSError as erreur:
            raise ErreurFichier(f"Impossible d'ouvrir {_nom_fichier(source)}.") from erreur
    elif hasattr(source, "getvalue"):
        octets = source.getvalue()
    elif hasattr(source, "read"):
        if hasattr(source, "seek"):
            source.seek(0)
        octets = source.read()
    else:
        raise ErreurFichier("Source de fichier non reconnue.")

    if len(octets) > TAILLE_MAX_OCTETS:
        raise ErreurFichier(
            f"Le fichier est trop volumineux (maximum {TAILLE_MAX_OCTETS // (1024 * 1024)} Mo)."
        )
    return octets


def _lire_csv(octets: bytes, nom: str) -> pd.DataFrame:
    """Lit un CSV. Gère les accents (UTF-8 ou Windows) et les séparateurs , et ;."""
    if not octets.strip():
        raise ErreurFichier(f"Le fichier {nom} est vide.")
    try:
        texte = octets.decode("utf-8-sig")
    except UnicodeDecodeError:
        texte = octets.decode("cp1252", errors="replace")  # CSV enregistré par Excel (Windows)

    premiere_ligne = texte.lstrip().splitlines()[0]
    separateur = ";" if premiere_ligne.count(";") > premiere_ligne.count(",") else ","
    try:
        # dtype=str : on lit tout comme du texte, la conversion en nombres est faite ensuite
        return pd.read_csv(io.StringIO(texte), sep=separateur, dtype=str, keep_default_na=False)
    except (pd.errors.ParserError, pd.errors.EmptyDataError) as erreur:
        raise ErreurFichier(
            f"Le fichier {nom} est illisible : vérifiez que chaque ligne a le même nombre de colonnes."
        ) from erreur


def _lire_excel(octets: bytes) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Lit les feuilles « resultats » et « bareme » d'un fichier Excel."""
    try:
        with pd.ExcelFile(io.BytesIO(octets), engine="openpyxl") as classeur:
            feuilles = {nom.strip().lower(): nom for nom in classeur.sheet_names}
            manquantes = [n for n in (FEUILLE_RESULTATS, FEUILLE_BAREME) if n not in feuilles]
            if not manquantes:
                resultats = classeur.parse(feuilles[FEUILLE_RESULTATS], dtype=object)
                bareme = classeur.parse(feuilles[FEUILLE_BAREME], dtype=object)
    except Exception as erreur:  # fichier abîmé, protégé par mot de passe, faux .xlsx...
        raise ErreurFichier(
            "Impossible de lire ce fichier Excel (fichier abîmé, protégé ou mal enregistré ?)."
        ) from erreur

    if manquantes:
        raise ErreurFichier(
            f"Feuille(s) manquante(s) : {', '.join(manquantes)}. Le fichier Excel doit contenir "
            f"deux feuilles nommées « {FEUILLE_RESULTATS} » et « {FEUILLE_BAREME} ». "
            f"Feuilles trouvées : {', '.join(feuilles.values()) or 'aucune'}."
        )
    return resultats, bareme


# ---------------------------------------------------------------------------
# Outils de vérification
# ---------------------------------------------------------------------------
def _apercu(valeurs, nombre: int = 3) -> str:
    """Résume une liste pour un message : « E004, E010, E011 et 2 autre(s) »."""
    liste = [str(v) for v in valeurs]
    if len(liste) <= nombre:
        return ", ".join(liste)
    return f"{', '.join(liste[:nombre])} et {len(liste) - nombre} autre(s)"


def _est_personnelle(nom_colonne: str) -> bool:
    """Vrai si le nom de colonne ressemble à une donnée personnelle (nom, prénom, e-mail...)."""
    sans_accents = unicodedata.normalize("NFKD", nom_colonne).encode("ascii", "ignore").decode()
    mots = set(re.findall(r"[a-z0-9]+", sans_accents.lower()))
    return bool(mots & MOTS_PERSONNELS)


def _cases_vides(serie: pd.Series) -> pd.Series:
    """Vrai pour chaque case vide : absente (None, NaN) ou ne contenant que des espaces."""
    return serie.isna() | serie.astype(str).str.strip().isin(["", "nan", "None"])


def _vers_nombres(serie: pd.Series) -> pd.Series:
    """Convertit en nombres (virgule ou point). Ce qui n'est pas un nombre devient NaN."""
    texte = serie.astype(str).str.strip().str.replace(",", ".", regex=False)
    return pd.to_numeric(texte, errors="coerce")


def _en_entiers_si_possible(serie: pd.Series) -> pd.Series:
    """Transforme 4.0 en 4 quand tous les nombres sont entiers (affichage plus propre)."""
    return serie.astype(int) if (serie % 1 == 0).all() else serie


def _nettoyer_tableau(tableau: pd.DataFrame) -> pd.DataFrame:
    """Nettoie les en-têtes et retire les lignes et colonnes totalement vides."""
    tableau = tableau.copy()
    tableau.columns = [str(colonne).strip() for colonne in tableau.columns]
    if tableau.empty:
        return tableau
    vide = tableau.isna() | tableau.astype(str).apply(lambda colonne: colonne.str.strip() == "")
    tableau = tableau.loc[~vide.all(axis=1), ~vide.all(axis=0)]
    return tableau.reset_index(drop=True)


# ---------------------------------------------------------------------------
# Vérification du barème et des résultats
# ---------------------------------------------------------------------------
def _valider_bareme(bareme: pd.DataFrame) -> pd.DataFrame:
    bareme = _nettoyer_tableau(bareme)
    bareme.columns = [colonne.lower() for colonne in bareme.columns]

    manquantes = [c for c in COLONNES_BAREME if c not in bareme.columns]
    if manquantes:
        raise ErreurFichier(
            f"Le barème doit avoir les colonnes {', '.join(COLONNES_BAREME)}. "
            f"Colonne(s) manquante(s) : {', '.join(manquantes)}."
        )
    bareme = bareme[COLONNES_BAREME].copy()
    if bareme.empty:
        raise ErreurFichier("Le barème est vide.")

    for colonne in ("question", "notion"):
        if _cases_vides(bareme[colonne]).any():
            raise ErreurFichier(f"Le barème contient une cellule vide dans la colonne « {colonne} ».")
        bareme[colonne] = bareme[colonne].astype(str).str.strip()

    doublons = bareme.loc[bareme["question"].duplicated(), "question"]
    if not doublons.empty:
        raise ErreurFichier(f"Question en double dans le barème : {_apercu(doublons.unique())}.")

    points = _vers_nombres(bareme["points_max"])
    if (~np.isfinite(points)).any() or (points <= 0).any():
        raise ErreurFichier("Dans le barème, points_max doit être un nombre supérieur à 0 pour chaque question.")
    bareme["points_max"] = _en_entiers_si_possible(points)
    return bareme


def _valider_resultats(resultats: pd.DataFrame, bareme: pd.DataFrame) -> pd.DataFrame:
    resultats = _nettoyer_tableau(resultats)
    if resultats.empty:
        raise ErreurFichier("Le fichier de résultats ne contient aucun élève.")

    # Identifiant : on accepte eleve_id, ELEVE_ID, « eleve_id »...
    resultats = resultats.rename(
        columns={c: COLONNE_ID for c in resultats.columns if c.lower() == COLONNE_ID}
    )

    # Confidentialité d'abord : on refuse toute colonne qui ressemble à une donnée personnelle
    personnelles = [c for c in resultats.columns if _est_personnelle(c)]
    if personnelles:
        raise ErreurFichier(
            f"Colonne(s) personnelle(s) détectée(s) : {', '.join(personnelles)}. "
            "L'application n'accepte que des données anonymisées : supprimez ces colonnes "
            f"et identifiez chaque élève par un code dans la colonne « {COLONNE_ID} » (ex. E001)."
        )
    if COLONNE_ID not in resultats.columns:
        raise ErreurFichier(f"La colonne « {COLONNE_ID} » est absente du fichier de résultats.")

    # Les colonnes de notes doivent correspondre exactement aux questions du barème
    questions = list(bareme["question"])
    colonnes_notes = [c for c in resultats.columns if c != COLONNE_ID]
    inconnues = [c for c in colonnes_notes if c not in questions]
    absentes = [q for q in questions if q not in colonnes_notes]
    if inconnues:
        raise ErreurFichier(
            f"Colonne(s) absente(s) du barème : {', '.join(inconnues)}. Ajoutez-les au barème "
            "ou supprimez-les du fichier de résultats."
        )
    if absentes:
        raise ErreurFichier(f"Question(s) du barème absente(s) du fichier de résultats : {', '.join(absentes)}.")

    # Identifiants : présents, uniques, et qui ressemblent à des codes (pas à des noms)
    if _cases_vides(resultats[COLONNE_ID]).any():
        raise ErreurFichier(f"Certaines lignes n'ont pas d'identifiant dans la colonne « {COLONNE_ID} ».")
    ids = resultats[COLONNE_ID].astype(str).str.strip()
    doublons = ids[ids.duplicated()]
    if not doublons.empty:
        raise ErreurFichier(f"Identifiant(s) en double : {_apercu(doublons.unique())}.")
    refuses = ids[~ids.str.fullmatch(MODELE_IDENTIFIANT)]
    if not refuses.empty:
        raise ErreurFichier(
            "Les identifiants doivent être des codes sans espace contenant au moins un chiffre "
            f"(ex. E001), pas des noms. Identifiant(s) refusé(s) : {_apercu(refuses)}."
        )

    # Notes : nombres, sans case vide, entre 0 et le maximum de la question
    maximums = dict(zip(bareme["question"], bareme["points_max"]))
    propres = pd.DataFrame({COLONNE_ID: ids})
    for question in questions:
        notes = _vers_nombres(resultats[question])
        invalides = ~np.isfinite(notes)
        if invalides.any():
            raise ErreurFichier(
                f"Colonne {question} : case vide ou valeur qui n'est pas un nombre "
                f"(élève(s) : {_apercu(ids[invalides])})."
            )
        hors_limites = (notes < 0) | (notes > maximums[question])
        if hors_limites.any():
            raise ErreurFichier(
                f"Colonne {question} : les notes doivent être entre 0 et {maximums[question]:g} "
                f"(élève(s) : {_apercu(ids[hors_limites])})."
            )
        propres[question] = _en_entiers_si_possible(notes)
    return propres


def valider(resultats: pd.DataFrame, bareme: pd.DataFrame) -> DonneesClasse:
    """Vérifie deux tableaux et renvoie des copies propres. Lève ErreurFichier sinon."""
    bareme_propre = _valider_bareme(bareme)
    resultats_propres = _valider_resultats(resultats, bareme_propre)
    return DonneesClasse(resultats_propres, bareme_propre)


# ---------------------------------------------------------------------------
# Fonction principale
# ---------------------------------------------------------------------------
def charger(source_resultats: Source, source_bareme: Source | None = None) -> DonneesClasse:
    """Lit et vérifie les fichiers du professeur.

    - Excel (.xlsx) : un seul fichier avec les feuilles « resultats » et « bareme ».
    - CSV : source_resultats ET source_bareme.
    """
    extension = _extension(source_resultats)

    if extension in EXTENSIONS_EXCEL:
        resultats, bareme = _lire_excel(_lire_octets(source_resultats))
    elif extension in EXTENSIONS_CSV:
        if source_bareme is None:
            raise ErreurFichier("Avec des fichiers CSV, il faut aussi fournir le fichier du barème.")
        if _extension(source_bareme) not in EXTENSIONS_CSV:
            raise ErreurFichier("Le barème doit être un fichier CSV (comme le fichier de résultats).")
        resultats = _lire_csv(_lire_octets(source_resultats), _nom_fichier(source_resultats))
        bareme = _lire_csv(_lire_octets(source_bareme), _nom_fichier(source_bareme))
    elif extension == ".xls":
        raise ErreurFichier("Le format .xls (ancien Excel) n'est pas pris en charge : enregistrez le fichier en .xlsx.")
    else:
        raise ErreurFichier(f"Format « {extension or 'inconnu'} » non pris en charge. Utilisez .xlsx ou .csv.")

    return valider(resultats, bareme)


def main(arguments: list[str]) -> int:
    """Essai en ligne de commande. Retourne 0 si le fichier est valide, 1 sinon."""
    if not 1 <= len(arguments) <= 2:
        print("Usage : python src/loader.py resultats.xlsx")
        print("        python src/loader.py resultats.csv bareme.csv")
        return 2
    try:
        donnees = charger(*arguments)
    except ErreurFichier as erreur:
        print(f"Fichier refusé : {erreur}")
        return 1
    notions = sorted(donnees.bareme["notion"].unique())
    print("Fichier valide.")
    print(f"  Élèves    : {len(donnees.resultats)}")
    print(f"  Questions : {len(donnees.bareme)}")
    print(f"  Notions   : {', '.join(notions)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))