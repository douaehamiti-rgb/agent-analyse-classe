"""Tests automatiques de l'étape 2 : import et vérification des fichiers."""
import io

import pandas as pd
import pytest

import generer_donnees as gd
import loader
from loader import ErreurFichier


# ---------------------------------------------------------------------------
# Outils de test
# ---------------------------------------------------------------------------
class FichierEnMemoire(io.BytesIO):
    """Imite le fichier envoyé par Streamlit : des octets en mémoire + un nom."""

    def __init__(self, contenu: bytes, nom: str):
        super().__init__(contenu)
        self.name = nom


@pytest.fixture
def donnees():
    """Un jeu de données valide (copies neuves à chaque test)."""
    return gd.creer_resultats(), gd.creer_bareme()


def ecrire_csv(dossier, resultats, bareme, **options):
    chemin_resultats = dossier / "resultats.csv"
    chemin_bareme = dossier / "bareme.csv"
    resultats.to_csv(chemin_resultats, index=False, **options)
    bareme.to_csv(chemin_bareme, index=False, **options)
    return chemin_resultats, chemin_bareme


def octets_excel(resultats, bareme):
    tampon = io.BytesIO()
    with pd.ExcelWriter(tampon, engine="openpyxl") as ecrivain:
        resultats.to_excel(ecrivain, sheet_name="resultats", index=False)
        bareme.to_excel(ecrivain, sheet_name="bareme", index=False)
    return tampon.getvalue()


# ---------------------------------------------------------------------------
# Imports qui réussissent
# ---------------------------------------------------------------------------
def test_charge_un_fichier_excel(tmp_path):
    gd.sauvegarder(gd.creer_resultats(), gd.creer_bareme(), tmp_path)
    resultats, bareme = loader.charger(tmp_path / "exemple_classe.xlsx")
    pd.testing.assert_frame_equal(resultats, gd.creer_resultats(), check_dtype=False)
    assert list(bareme.columns) == ["question", "notion", "points_max"]
    assert len(bareme) == 8


def test_charge_deux_csv_separes_par_des_virgules(tmp_path, donnees):
    chemins = ecrire_csv(tmp_path, *donnees)
    resultats, bareme = loader.charger(*chemins)
    assert resultats.shape == (28, 9)
    assert len(bareme) == 8


def test_charge_des_csv_francais_point_virgule_et_virgule_decimale(tmp_path, donnees):
    resultats, bareme = donnees
    resultats = resultats.astype({"Q1": float})
    resultats.loc[0, "Q1"] = 2.5
    chemins = ecrire_csv(tmp_path, resultats, bareme, sep=";", decimal=",")
    charges, _ = loader.charger(*chemins)
    assert charges.loc[0, "Q1"] == 2.5


def test_charge_un_csv_enregistre_en_windows_avec_accents(tmp_path, donnees):
    chemins = ecrire_csv(tmp_path, *donnees, encoding="cp1252")
    _, bareme = loader.charger(*chemins)
    assert "Équations" in set(bareme["notion"])


def test_accepte_un_fichier_en_memoire_comme_streamlit(donnees):
    fichier = FichierEnMemoire(octets_excel(*donnees), "classe.xlsx")
    resultats, _ = loader.charger(fichier)
    assert resultats.shape == (28, 9)


def test_ne_cree_aucun_fichier_sur_le_disque(tmp_path, donnees):
    chemins = ecrire_csv(tmp_path, *donnees)
    avant = sorted(p.name for p in tmp_path.iterdir())
    loader.charger(*chemins)
    assert sorted(p.name for p in tmp_path.iterdir()) == avant


def test_ignore_les_lignes_vides_et_les_espaces_dans_les_en_tetes(donnees):
    resultats, bareme = donnees
    resultats = pd.concat([resultats, pd.DataFrame([{}])], ignore_index=True)
    resultats = resultats.rename(columns={"Q1": " Q1 "})
    charges, _ = loader.valider(resultats, bareme)
    assert len(charges) == 28
    assert "Q1" in charges.columns


# ---------------------------------------------------------------------------
# Confidentialité
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("colonne", ["nom", "Prénom", "email", "E-mail", "Nom de famille", "adresse"])
def test_refuse_les_colonnes_personnelles(donnees, colonne):
    resultats, bareme = donnees
    resultats.insert(1, colonne, "x")
    with pytest.raises(ErreurFichier, match="personnelle"):
        loader.valider(resultats, bareme)


def test_refuse_des_identifiants_qui_ressemblent_a_des_noms(donnees):
    resultats, bareme = donnees
    resultats.loc[0, "eleve_id"] = "Dupont"
    with pytest.raises(ErreurFichier, match="pas des noms"):
        loader.valider(resultats, bareme)


# ---------------------------------------------------------------------------
# Problèmes dans les résultats
# ---------------------------------------------------------------------------
def test_refuse_l_absence_de_la_colonne_eleve_id(donnees):
    resultats, bareme = donnees
    with pytest.raises(ErreurFichier, match="eleve_id"):
        loader.valider(resultats.drop(columns="eleve_id"), bareme)


def test_refuse_les_identifiants_en_double(donnees):
    resultats, bareme = donnees
    resultats.loc[1, "eleve_id"] = "E001"
    with pytest.raises(ErreurFichier, match="double"):
        loader.valider(resultats, bareme)


@pytest.mark.parametrize("valeur", [None, "", "   "])
def test_refuse_un_identifiant_manquant(donnees, valeur):
    resultats, bareme = donnees
    resultats.loc[3, "eleve_id"] = valeur
    with pytest.raises(ErreurFichier, match="pas d'identifiant"):
        loader.valider(resultats, bareme)


def test_refuse_une_colonne_absente_du_bareme(donnees):
    resultats, bareme = donnees
    resultats["Q9"] = 1
    with pytest.raises(ErreurFichier, match="absente.* du barème"):
        loader.valider(resultats, bareme)


def test_refuse_une_question_du_bareme_absente_des_resultats(donnees):
    resultats, bareme = donnees
    with pytest.raises(ErreurFichier, match="Q8"):
        loader.valider(resultats.drop(columns="Q8"), bareme)


@pytest.mark.parametrize("valeur", [99, -1])
def test_refuse_une_note_hors_limites(donnees, valeur):
    resultats, bareme = donnees
    resultats.loc[0, "Q1"] = valeur
    with pytest.raises(ErreurFichier, match="entre 0 et 4"):
        loader.valider(resultats, bareme)


@pytest.mark.parametrize("valeur", ["abc", None, ""])
def test_refuse_une_note_qui_n_est_pas_un_nombre(donnees, valeur):
    resultats, bareme = donnees
    resultats["Q2"] = resultats["Q2"].astype(object)
    resultats.loc[2, "Q2"] = valeur
    with pytest.raises(ErreurFichier, match="Colonne Q2"):
        loader.valider(resultats, bareme)


def test_refuse_un_fichier_de_resultats_sans_eleve(donnees):
    resultats, bareme = donnees
    with pytest.raises(ErreurFichier, match="aucun élève"):
        loader.valider(resultats.iloc[0:0], bareme)


# ---------------------------------------------------------------------------
# Problèmes dans le barème
# ---------------------------------------------------------------------------
def test_refuse_un_bareme_sans_colonne_notion(donnees):
    resultats, bareme = donnees
    with pytest.raises(ErreurFichier, match="notion"):
        loader.valider(resultats, bareme.drop(columns="notion"))


@pytest.mark.parametrize("valeur", [0, -2, "beaucoup"])
def test_refuse_des_points_max_invalides(donnees, valeur):
    resultats, bareme = donnees
    bareme["points_max"] = bareme["points_max"].astype(object)
    bareme.loc[0, "points_max"] = valeur
    with pytest.raises(ErreurFichier, match="points_max"):
        loader.valider(resultats, bareme)


def test_refuse_une_question_sans_nom_dans_le_bareme(donnees):
    resultats, bareme = donnees
    bareme.loc[0, "question"] = None
    with pytest.raises(ErreurFichier, match="question"):
        loader.valider(resultats, bareme)


def test_refuse_une_question_en_double_dans_le_bareme(donnees):
    resultats, bareme = donnees
    bareme.loc[1, "question"] = "Q1"
    with pytest.raises(ErreurFichier, match="double"):
        loader.valider(resultats, bareme)


@pytest.mark.parametrize("valeur", [None, "", "  "])
def test_refuse_une_notion_vide(donnees, valeur):
    resultats, bareme = donnees
    bareme.loc[0, "notion"] = valeur
    with pytest.raises(ErreurFichier, match="notion"):
        loader.valider(resultats, bareme)


# ---------------------------------------------------------------------------
# Problèmes de fichier
# ---------------------------------------------------------------------------
def test_refuse_un_csv_sans_bareme(tmp_path, donnees):
    chemin_resultats, _ = ecrire_csv(tmp_path, *donnees)
    with pytest.raises(ErreurFichier, match="barème"):
        loader.charger(chemin_resultats)


def test_refuse_un_fichier_vide(tmp_path):
    vide = tmp_path / "vide.csv"
    vide.write_bytes(b"")
    with pytest.raises(ErreurFichier, match="vide"):
        loader.charger(vide, vide)


def test_refuse_un_fichier_introuvable(tmp_path):
    with pytest.raises(ErreurFichier, match="introuvable"):
        loader.charger(tmp_path / "absent.xlsx")


@pytest.mark.parametrize("nom", ["notes.xls", "notes.txt", "notes.pdf", "notes"])
def test_refuse_les_formats_non_pris_en_charge(nom):
    with pytest.raises(ErreurFichier, match="pris en charge"):
        loader.charger(nom)


def test_refuse_un_faux_fichier_excel(tmp_path):
    faux = tmp_path / "faux.xlsx"
    faux.write_bytes(b"ceci n'est pas un fichier excel")
    with pytest.raises(ErreurFichier, match="Impossible de lire"):
        loader.charger(faux)


def test_refuse_un_excel_sans_les_bonnes_feuilles(tmp_path, donnees):
    chemin = tmp_path / "mauvais.xlsx"
    with pd.ExcelWriter(chemin, engine="openpyxl") as ecrivain:
        donnees[0].to_excel(ecrivain, sheet_name="Feuil1", index=False)
    with pytest.raises(ErreurFichier, match="Feuille"):
        loader.charger(chemin)


def test_refuse_un_fichier_trop_volumineux(tmp_path, donnees, monkeypatch):
    chemins = ecrire_csv(tmp_path, *donnees)
    monkeypatch.setattr(loader, "TAILLE_MAX_OCTETS", 50)
    with pytest.raises(ErreurFichier, match="volumineux"):
        loader.charger(*chemins)


# ---------------------------------------------------------------------------
# Ligne de commande
# ---------------------------------------------------------------------------
def test_ligne_de_commande_fichier_valide(tmp_path, donnees, capsys):
    chemins = ecrire_csv(tmp_path, *donnees)
    assert loader.main([str(c) for c in chemins]) == 0
    assert "Fichier valide" in capsys.readouterr().out


def test_ligne_de_commande_fichier_refuse(tmp_path, donnees, capsys):
    resultats, bareme = donnees
    resultats.insert(1, "nom", "x")
    chemins = ecrire_csv(tmp_path, resultats, bareme)
    assert loader.main([str(c) for c in chemins]) == 1
    assert "Fichier refusé" in capsys.readouterr().out
