"""Application Streamlit : analyse des résultats de classe et recommandations IA (étapes 4 et 5).

Lancer (depuis le dossier du projet) :
    streamlit run app.py
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import streamlit as st  # noqa: E402

import analysis  # noqa: E402
import generer_donnees  # noqa: E402
import ia  # noqa: E402
import loader  # noqa: E402
import ui  # noqa: E402

SOURCE_DEMO = "Démonstration (données fictives)"
SOURCE_FICHIER = "Mon fichier"
FORMAT_EXCEL = "Excel (1 fichier)"
FORMAT_CSV = "CSV (2 fichiers)"

CONSIGNE_EXCEL = "Format attendu : un fichier Excel (.xlsx) avec deux feuilles nommées « resultats » et « bareme »."
CONSIGNE_CSV = "Format attendu : deux fichiers CSV, un pour les résultats et un pour le barème."
CONSIGNE_CSV_INCOMPLET = "Il manque encore l'un des deux fichiers CSV."

RAPPEL_VALIDATION = "Suggestions générées par une IA : à vérifier et à adapter par le professeur avant tout usage."
NB_GENERATIONS_GARDEES = 5

st.set_page_config(
    page_title="EduAnalyse · Résultats de la classe",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="auto",
)
st.markdown(ui.balise_style(), unsafe_allow_html=True)


@st.cache_data(ttl=5, show_spinner=False)
def etat_ia_en_cache(modele: str) -> str:
    """Ollama répond-il ? On mémorise la réponse 5 secondes pour ne pas l'interroger à chaque clic."""
    return ia.etat_ollama(modele)


# ---------------------------------------------------------------------------
# Barre latérale : données, paramètres, options de l'IA
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(ui.marque(), unsafe_allow_html=True)

    st.markdown(ui.titre_section("Données"), unsafe_allow_html=True)
    source = st.radio("Source des données", [SOURCE_DEMO, SOURCE_FICHIER], label_visibility="collapsed")

    fichier_resultats = fichier_bareme = None
    format_choisi = FORMAT_EXCEL
    if source == SOURCE_FICHIER:
        format_choisi = st.radio("Format du fichier", [FORMAT_EXCEL, FORMAT_CSV], horizontal=True)
        if format_choisi == FORMAT_EXCEL:
            fichier_resultats = st.file_uploader(
                "Fichier Excel (feuilles « resultats » et « bareme »)", type=["xlsx"])
        else:
            fichier_resultats = st.file_uploader("Résultats (CSV)", type=["csv"])
            fichier_bareme = st.file_uploader("Barème (CSV)", type=["csv"])

    st.markdown(ui.titre_section("Paramètres"), unsafe_allow_html=True)
    seuil = float(st.slider("Seuil « notion à revoir » (%)", 20, 70, int(analysis.SEUIL_NOTION_A_REVOIR), step=5))
    nb_questions = st.slider("Questions les moins réussies à afficher", 1, 8, analysis.NB_QUESTIONS_FAIBLES)

    with st.expander("Options avancées (IA)"):
        modele = st.text_input("Modèle Ollama", value=ia.MODELE).strip() or ia.MODELE
        versions = list(ia.PROMPTS_SYSTEME)
        version_prompt = st.selectbox("Version de la consigne (prompt)", versions,
                                      index=versions.index(ia.VERSION_PAR_DEFAUT))
        niveau_classe = st.text_input("Niveau de la classe (facultatif)", placeholder="ex. 4e, Seconde",
                                      max_chars=ia.LONGUEUR_MAX_NIVEAU)

    st.markdown(ui.carte_confidentialite(), unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Chargement des données
# ---------------------------------------------------------------------------
donnees = None
origine = ""
try:
    if source == SOURCE_DEMO:
        donnees = loader.valider(generer_donnees.creer_resultats(), generer_donnees.creer_bareme())
        origine = SOURCE_DEMO
    elif format_choisi == FORMAT_EXCEL and fichier_resultats is not None:
        donnees = loader.charger(fichier_resultats)
        origine = fichier_resultats.name
    elif format_choisi == FORMAT_CSV and fichier_resultats is not None and fichier_bareme is not None:
        donnees = loader.charger(fichier_resultats, fichier_bareme)
        origine = f"{fichier_resultats.name} + {fichier_bareme.name}"
except loader.ErreurFichier as erreur:
    st.markdown(ui.carte_erreur(str(erreur)), unsafe_allow_html=True)
    st.stop()

if donnees is None:
    if format_choisi == FORMAT_EXCEL:
        consigne = CONSIGNE_EXCEL
    elif fichier_resultats or fichier_bareme:
        consigne = CONSIGNE_CSV_INCOMPLET
    else:
        consigne = CONSIGNE_CSV
    st.markdown(ui.etat_vide(consigne), unsafe_allow_html=True)
    st.stop()

# ---------------------------------------------------------------------------
# Tableau de bord
# ---------------------------------------------------------------------------
resume = analysis.resume_pour_ia(donnees, nb_questions, seuil)
etat_ia = etat_ia_en_cache(modele)
st.markdown(ui.tableau_de_bord(donnees, origine, seuil, nb_questions, modele, etat_ia), unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Recommandations de l'IA
# ---------------------------------------------------------------------------
def afficher_generation(generation: dict) -> None:
    """Affiche une recommandation déjà générée, avec les rappels et les contrôles."""
    st.markdown(ui.bandeau([RAPPEL_VALIDATION]), unsafe_allow_html=True)
    suspects = ia.verifier_chiffres(generation["texte"], resume)
    if suspects:
        st.markdown(ui.bandeau([
            f"À vérifier : le texte contient des pourcentages qui ne figurent pas dans les résultats calculés "
            f"({', '.join(suspects)}). Contrôlez qu'ils ne sont pas inventés."]), unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown(generation["texte"])
    st.caption(f"Généré en {generation['duree_s']:.0f} s avec {generation['modele']}.")
    st.download_button(
        "Télécharger les recommandations (.md)",
        data=ia.exporter_markdown(generation["texte"], generation["modele"]),
        file_name="recommandations_remediation.md",
        mime="text/markdown",
    )


generations = st.session_state.setdefault("generations", {})   # mémoire de la session (jamais sur le disque)
cle = ia.cle_cache(resume, modele, version_prompt, niveau_classe)
peut_generer = etat_ia == ia.ETAT_PRET and bool(resume["notions_a_revoir"])

if st.button("Générer les recommandations", type="primary", disabled=not peut_generer):
    debut = time.perf_counter()
    try:
        with st.container(border=True):
            st.caption(f"Génération en cours avec {modele}… comptez environ une à deux minutes. "
                       "Ne modifiez pas les réglages pendant ce temps.")
            texte = st.write_stream(
                ia.generer(resume, modele=modele, version=version_prompt, niveau=niveau_classe))
    except ia.ErreurIA as erreur:
        st.markdown(ui.carte_erreur(str(erreur), titre="Génération impossible"), unsafe_allow_html=True)
    else:
        generations[cle] = {"texte": ia.nettoyer_sortie(texte), "duree_s": time.perf_counter() - debut,
                            "modele": modele}
        while len(generations) > NB_GENERATIONS_GARDEES:
            generations.pop(next(iter(generations)))   # on oublie la plus ancienne
        st.rerun()
elif cle in generations:
    afficher_generation(generations[cle])
elif generations and peut_generer:
    st.info("Les résultats ou les réglages ont changé depuis la dernière génération : "
            "cliquez sur « Générer les recommandations » pour actualiser.")

# ---------------------------------------------------------------------------
# Vérification des calculs
# ---------------------------------------------------------------------------
with st.expander("Vérifier les calculs et consulter les données"):
    st.caption(
        "Réussite d'une question = points obtenus par la classe ÷ points possibles. "
        "Réussite d'une notion = même calcul sur toutes ses questions (une question à 4 points pèse plus qu'une à 2). "
        "Un professeur peut refaire ces calculs à la main."
    )
    st.markdown("**Réussite par question**")
    st.dataframe(
        analysis.reussite_par_question(donnees).rename(columns={
            "question": "Question", "notion": "Notion", "points_max": "Points max",
            "moyenne": "Moyenne", "reussite_pct": "Réussite (%)"}),
        hide_index=True,
    )
    st.markdown("**Réussite par notion**")
    st.dataframe(
        analysis.reussite_par_notion(donnees).rename(columns={
            "notion": "Notion", "nb_questions": "Questions", "points_max": "Points max",
            "moyenne": "Moyenne", "reussite_pct": "Réussite (%)"}),
        hide_index=True,
    )
    st.markdown("**Résultats importés (anonymisés)**")
    st.dataframe(donnees.resultats, hide_index=True)
