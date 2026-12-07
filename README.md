# EduAnalyse : analyse des résultats de la classe

> **Mini-projets : agents IA pour assister les professeurs.**
> Un professeur importe un fichier de résultats **anonymisés** ; l'application repère les questions
> les moins réussies et les notions à revoir, affiche des graphiques, puis propose des **activités de
> remédiation** générées par une IA **locale**. L'agent assiste le professeur, il ne le remplace pas.

![Tableau de bord](docs/images/tableau_de_bord.png)

## Sommaire

1. [Ce que fait l'application](#ce-que-fait-lapplication)
2. [Comment ça marche](#comment-ça-marche)
3. [Installation (Windows)](#installation-windows)
4. [Lancer l'application](#lancer-lapplication)
5. [Format des fichiers](#format-des-fichiers)
6. [Confidentialité et garde-fous](#confidentialité-et-garde-fous)
7. [Limites connues](#limites-connues)
8. [Tests](#tests)
9. [Structure du projet](#structure-du-projet)
10. [Choix techniques](#choix-techniques)
11. [Dépannage](#dépannage)
12. [Auteurs, aide d'outils d'IA et licence](#auteurs-aide-doutils-dia-et-licence)

## Ce que fait l'application

| Fonction | Détail |
|---|---|
| **Importer** | Un fichier Excel (`.xlsx`, deux feuilles) ou deux fichiers CSV (résultats + barème) |
| **Vérifier** | Refus clair du fichier s'il contient des colonnes personnelles, des notes impossibles, des questions inconnues... |
| **Repérer** | Questions les moins réussies, notions à revoir (seuil réglable), niveau des élèves |
| **Visualiser** | Graphique par question, anneau des niveaux, réussite par notion, tableaux de contrôle |
| **Recommander** | Activités de remédiation rédigées par une IA locale (Ollama), à valider par le professeur |

Un **mode démonstration** (données fictives) permet d'essayer l'application sans aucun fichier.

## Comment ça marche

```
Fichier (Excel/CSV)  →  Vérification  →  Calculs (pandas)  →  Résumé groupé  →  IA locale  →  Professeur
   anonymisé             loader.py        analysis.py         par notion /        ia.py        valide et
                                                              par question                     adapte
```

**Règle d'or : l'IA ne calcule jamais.** Tous les chiffres viennent de pandas, donc ils sont exacts et
vérifiables (le bloc « Vérifier les calculs » de l'application montre les tableaux bruts). L'IA reçoit
uniquement un **résumé groupé** (pourcentages par notion et par question) : aucun nom, aucun
identifiant, aucune note individuelle. Elle rédige des suggestions, jamais des chiffres.

## Installation (Windows)

Prérequis : **Python 3.11 ou plus récent** (cochez « Add Python to PATH » à l'installation).

```powershell
git clone https://github.com/douaehamiti-rgb/agent-analyse-classe.git
cd agent-analyse-classe
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Si PowerShell refuse d'activer l'environnement :
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, puis recommencez la ligne d'activation.

### Pour les recommandations de l'IA (facultatif)

Le tableau de bord fonctionne **sans IA**. Pour les recommandations :

1. Installez [Ollama](https://ollama.com/download) (gratuit).
2. Téléchargez le modèle (environ 3,3 Go) : `ollama pull qwen3.5:4b`
3. Vérifiez : `ollama list`

Matériel conseillé : 8 Go de RAM au minimum (16 Go recommandés). Fermez les autres applications pendant
la génération. Si le modèle est trop lourd pour votre ordinateur, indiquez un modèle plus petit dans la
barre latérale, rubrique « Options avancées (IA) ».

## Lancer l'application

```powershell
streamlit run app.py
```

Le navigateur s'ouvre sur `http://localhost:8501`.

1. Choisissez **Démonstration** (données fictives) ou **Mon fichier**.
2. Réglez le seuil « notion à revoir » et le nombre de questions à afficher.
3. Consultez les indicateurs et les graphiques.
4. Cliquez sur **Générer les recommandations** (comptez 1 à 2 minutes ; le texte s'affiche au fur et à mesure).
5. Relisez, vérifiez et adaptez les suggestions ; téléchargez-les au format Markdown si besoin.

| Écran d'accueil | Fichier refusé |
|---|---|
| ![Accueil](docs/images/ecran_accueil.png) | ![Fichier refusé](docs/images/fichier_refuse.png) |

Pour générer des fichiers d'exemple fictifs : `python src/generer_donnees.py`
(crée `data/resultats_exemple.csv`, `data/bareme_exemple.csv` et `data/exemple_classe.xlsx`).

## Format des fichiers

Deux tableaux sont nécessaires : les **résultats** et le **barème** (la correspondance question → notion).

**Résultats** : une ligne par élève, une colonne par question.

| eleve_id | Q1 | Q2 | Q3 |
|---|---:|---:|---:|
| E001 | 4 | 2 | 1 |
| E002 | 3 | 3 | 0 |

**Barème** : une ligne par question.

| question | notion | points_max |
|---|---|---:|
| Q1 | Fractions | 4 |
| Q2 | Équations | 4 |
| Q3 | Géométrie | 4 |

- **Excel** : un seul fichier `.xlsx` avec deux feuilles nommées exactement `resultats` et `bareme`.
- **CSV** : deux fichiers (résultats et barème), séparateur `,` ou `;`, accents UTF-8 ou Windows.
- Taille maximale : 5 Mo.

L'application **refuse** le fichier si : une colonne ressemble à une donnée personnelle (nom, prénom,
e-mail, adresse...), la colonne `eleve_id` manque, les identifiants sont en double ou ressemblent à des noms
(un identifiant doit être un code contenant au moins un chiffre, ex. `E001`), une question n'est pas dans le
barème, une note est vide, non numérique ou hors de l'intervalle `[0, points_max]`.

## Confidentialité et garde-fous

- **Données fictives uniquement** pour le développement, les tests et la démonstration.
- **Aucun fichier écrit sur le disque** : les fichiers importés sont lus en mémoire ; les recommandations
  générées sont gardées en mémoire de session seulement.
- **Refus automatique des colonnes personnelles** et des identifiants qui ressemblent à des noms.
- **IA locale** (Ollama) : le résumé envoyé au modèle ne quitte pas l'ordinateur. Internet sert seulement à
  télécharger le modèle une fois.
- **L'IA ne reçoit qu'un résumé groupé** ; les noms de notions sont nettoyés (une seule ligne, longueur
  limitée) et déclarés « données, pas instructions » dans la consigne.
- **Contrôle des chiffres** : les pourcentages cités par l'IA sont comparés aux résultats calculés ; un
  pourcentage inconnu est signalé au professeur.
- **Validation humaine** : un rappel « à vérifier et à adapter par le professeur » accompagne toujours les suggestions.
- **Textes affichés échappés** : un fichier ne peut pas injecter de code HTML dans la page.

## Limites connues

- Les recommandations viennent d'un **petit modèle** (4 milliards de paramètres) : elles peuvent être
  vagues, mal formulées ou différer d'une génération à l'autre. Le professeur reste le garde-fou.
- Le contrôle des chiffres ne vérifie que les pourcentages, pas la justesse pédagogique.
- Une question ratée ne prouve pas toujours qu'une notion est mal comprise (question mal formulée, erreur de barème).
- Les **absences** ne sont pas gérées : une case vide est refusée (mettre 0 ou retirer l'élève).
- Détection des données personnelles **heuristique** : l'application ne peut pas deviner qu'un code est un vrai nom.
- Dans une très petite classe (moins de 5 élèves), les pourcentages sont fragiles (avertissement affiché).
- Testée uniquement sur des **données fictives**, pas sur de vrais fichiers de professeurs.
- Avec 8 Go de RAM, la génération est lente (voir ci-dessous).

### Performances mesurées (portable Windows, 8 Go de RAM, sans carte graphique dédiée)

| Mesure | Résultat |
|---|---|
| Modèle `qwen3.5:4b`, réflexion activée, une phrase de réponse | 3 min 34 s (1 153 tokens) |
| Même question, réflexion désactivée | 17,6 s (dont 13 s de chargement du modèle) |
| 2 activités de révision (116 tokens), modèle déjà chargé | 22 s |
| Vitesse d'écriture | 5 à 6 tokens par seconde |

L'application désactive donc la « réflexion » du modèle (`think=False`).

## Tests

```powershell
pytest -q
```

167 tests automatiques : lecture et refus des fichiers, calculs vérifiés à la main, génération de l'HTML
(dont un fichier piégé), connexion à Ollama (avec un faux serveur Ollama), application Streamlit.
Les vrais modèles ne sont pas lancés pendant les tests.

Testé avec : Python 3.12, pandas 3.0.6, numpy 2.5.4, openpyxl 3.1.5, Streamlit 1.67.0, bibliothèque `ollama` 0.6.3.

## Structure du projet

```
agent-analyse-classe/
├── app.py                     Application Streamlit (assemble l'interface)
├── src/
│   ├── loader.py              Import et vérification des fichiers
│   ├── analysis.py            Calculs (pandas) : réussite par question et par notion, niveaux, résumé pour l'IA
│   ├── ia.py                  Assistant IA local (Ollama) : consigne, génération, contrôle des chiffres
│   ├── ui.py                  Composants visuels (HTML/CSS), sans dépendance à Streamlit
│   └── generer_donnees.py     Données fictives pour les tests et la démonstration
├── tests/                     Tests automatiques (pytest)
├── data/                      Exemples fictifs (CSV et Excel)
├── docs/images/               Captures d'écran
├── .streamlit/config.toml     Thème sombre et réglages
├── pytest.ini
└── requirements.txt
```

## Choix techniques

| Besoin | Choix | Pourquoi |
|---|---|---|
| Langage | Python | Standard pour les données et l'IA |
| Interface | Streamlit | Application web en Python pur |
| Calculs | pandas, openpyxl | Lecture des tableaux, calculs vérifiables |
| IA | Ollama + Qwen 3.5 4B | Gratuit, local, aucune donnée envoyée à un service externe |
| Tests | pytest | Calculs et garde-fous vérifiés automatiquement |

Aucun service payant, aucune clé d'API, **aucune base de données** (choix voulu : aucune donnée d'élève conservée).

## Dépannage

| Problème | Solution |
|---|---|
| `ModuleNotFoundError` | Activer l'environnement (`.venv\Scripts\Activate.ps1`) puis `pip install -r requirements.txt` |
| `streamlit` introuvable | `python -m streamlit run app.py` |
| Pastille « IA locale : hors ligne » | Lancer l'application Ollama (icône de lama près de l'horloge) puis recharger la page |
| Pastille « modèle absent » | `ollama pull qwen3.5:4b` (ou copier le nom exact donné par `ollama list`) |
| Génération très lente ou ordinateur qui rame | Fermer les autres applications ; essayer un modèle plus petit (ex. `qwen3.5:2b`) |
| Du raisonnement en anglais apparaît | Mettre Ollama à jour (`ollama --version`) |
| Les recommandations disparaissent | Recharger la page (F5) efface la mémoire de session ; modifier un réglage masque aussi le texte (il revient si on remet le réglage) |

## Auteurs, aide d'outils d'IA et licence

| Nom | Rôle |
|---|---|
| Douae HAMITI | [Chef de projet, développement, tests, documentation] |

**Aide d'outils d'IA.** L'assistant Claude (version gratuite) a servi d'aide pour écrire et comprendre le
code pendant la construction du projet. **L'application elle-même n'utilise pas Claude** : elle utilise le
modèle Qwen 3.5 4B, en local, via Ollama.

**Licence :** [à choisir, par exemple MIT].
