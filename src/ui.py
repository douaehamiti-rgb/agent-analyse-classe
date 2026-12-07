"""Composants visuels du tableau de bord (étape 4).

Ce module ne dépend PAS de Streamlit : il fabrique du HTML et du CSS (du simple texte),
ce qui permet de le tester automatiquement. L'application (app.py) n'a plus qu'à l'afficher.

Règles de sécurité :
    - tout texte venant d'un fichier (notion, nom de fichier...) passe par _e() : il est
      « échappé », donc il ne peut jamais être interprété comme du code HTML ;
    - chaque morceau de HTML est écrit sur UNE seule ligne, sans ligne vide, car Streamlit
      lit le HTML avec un lecteur Markdown qui casserait la mise en page autrement.
"""
from __future__ import annotations

import html

import analysis
from loader import DonneesClasse

# ---------------------------------------------------------------------------
# Petits outils
# ---------------------------------------------------------------------------
def _e(texte) -> str:
    """Échappe un texte pour l'insérer dans du HTML (et neutralise le « $ » du Markdown)."""
    return html.escape(str(texte), quote=True).replace("$", "&#36;")


def fmt(valeur: float, decimales: int | None = None) -> str:
    """Format français : 15.79 -> « 15,79 », 28 -> « 28 »."""
    texte = f"{valeur:.{decimales}f}" if decimales is not None else f"{valeur:.10g}"
    return texte.replace(".", ",")


def fmt_pct(valeur: float) -> str:
    """Pourcentage avec une décimale et une espace insécable : « 56,4 % »."""
    return f"{fmt(valeur, 1)}\u00a0%"


def _css_pct(valeur: float) -> str:
    """Pourcentage pour le CSS (point décimal), borné entre 0 et 100."""
    return f"{min(100.0, max(0.0, float(valeur))):.1f}"


def _pluriel(nombre: int, singulier: str, pluriel: str | None = None) -> str:
    return f"{nombre} {singulier if nombre < 2 else (pluriel or singulier + 's')}"


# Icônes : tracés simples de 24 x 24 pixels (style « contour »)
_ICONES = {
    "eleves": '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/>'
              '<path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "graphique": '<line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/>'
                 '<line x1="6" y1="20" x2="6" y2="14"/>',
    "cible": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    "livre": '<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>',
    "cadenas": '<rect x="3" y="11" width="18" height="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
    "eclair": '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
    "alerte": '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>'
              '<line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
    "fichier": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>',
}


def _icone(nom: str, taille: int = 20) -> str:
    return (f'<svg width="{taille}" height="{taille}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{_ICONES[nom]}</svg>')


# ---------------------------------------------------------------------------
# Le style (CSS)
# ---------------------------------------------------------------------------
_CSS = """
.stApp{--ea-line:rgba(255,255,255,.08);--ea-text:#E8E9F3;--ea-muted:#8A8DA6;--ea-violet:#8B5CF6;
background:radial-gradient(900px 520px at 8% -8%,rgba(139,92,246,.30),transparent 60%),
radial-gradient(800px 480px at 98% 2%,rgba(34,211,238,.13),transparent 55%),
radial-gradient(900px 600px at 55% 120%,rgba(99,102,241,.18),transparent 60%),#0A0B14;background-attachment:fixed;
font-family:'Inter','Segoe UI',system-ui,-apple-system,sans-serif}
[data-testid="stHeader"]{background:transparent}
#MainMenu,footer,.stDeployButton,[data-testid="stAppDeployButton"]{display:none!important}
.block-container,[data-testid="stMainBlockContainer"]{padding-top:2.2rem;padding-bottom:3rem;max-width:1360px}
[data-testid="stSidebar"]{background:linear-gradient(180deg,#0E0F1D 0%,#0A0B14 100%);border-right:1px solid var(--ea-line)}
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"]{padding-top:1rem}
[data-testid="stFileUploaderDropzone"]{background:rgba(255,255,255,.03);border:1px dashed rgba(139,92,246,.55);border-radius:14px}
[data-testid="stExpander"]{border:1px solid var(--ea-line);border-radius:16px;background:rgba(255,255,255,.03)}
.ea-bon,.ea-acc-green{--a:#34D399;--b:#10B981;--glow:rgba(52,211,153,.55)}
.ea-moyen,.ea-acc-violet{--a:#8B5CF6;--b:#6366F1;--glow:rgba(139,92,246,.60)}
.ea-faible,.ea-acc-rose{--a:#FB7185;--b:#F43F5E;--glow:rgba(251,113,133,.55)}
.ea-acc-cyan{--a:#22D3EE;--b:#3B82F6;--glow:rgba(34,211,238,.55)}
.ea-root{color:var(--ea-text);font-family:'Inter','Segoe UI',system-ui,-apple-system,sans-serif}
.ea-root{margin-bottom:18px}
.ea-root *{box-sizing:border-box}
.ea-top{display:flex;justify-content:space-between;align-items:flex-end;gap:16px;flex-wrap:wrap;margin-bottom:22px}
.ea-eyebrow{font-size:.72rem;letter-spacing:.18em;text-transform:uppercase;color:#A78BFA;font-weight:700}
.ea-h1{font-size:2rem;font-weight:800;letter-spacing:-.02em;margin:.25rem 0 .2rem;line-height:1.15;
background:linear-gradient(90deg,#FFFFFF,#C4B5FD);-webkit-background-clip:text;background-clip:text;color:transparent}
.ea-sub{color:var(--ea-muted);font-size:.9rem}
.ea-chips{display:flex;gap:10px;flex-wrap:wrap}
.ea-chip{display:inline-flex;align-items:center;gap:8px;padding:7px 13px;border-radius:999px;font-size:.78rem;
background:rgba(255,255,255,.05);border:1px solid var(--ea-line);color:var(--ea-text)}
.ea-dot{width:8px;height:8px;border-radius:50%;display:inline-block;flex:none}
.ea-warn{display:flex;gap:10px;align-items:center;padding:11px 15px;margin-bottom:14px;border-radius:14px;font-size:.85rem;
background:rgba(245,158,11,.10);border:1px solid rgba(245,158,11,.35);color:#FCD34D}
.ea-grid-kpi{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;margin-bottom:16px}
.ea-grid-main{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,1fr);gap:16px;margin-bottom:16px}
.ea-grid-lists{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin-bottom:16px}
@media (max-width:1100px){.ea-grid-kpi{grid-template-columns:repeat(2,minmax(0,1fr))}.ea-grid-main,.ea-grid-lists{grid-template-columns:minmax(0,1fr)}}
@media (max-width:640px){.ea-grid-kpi{grid-template-columns:minmax(0,1fr)}.ea-h1{font-size:1.5rem}}
.ea-card{background:linear-gradient(180deg,rgba(255,255,255,.055),rgba(255,255,255,.02));border:1px solid var(--ea-line);
border-radius:20px;padding:20px 22px;box-shadow:0 18px 40px -18px rgba(0,0,0,.7),inset 0 1px 0 rgba(255,255,255,.05)}
.ea-card-head{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap}
.ea-card-title{font-size:1.02rem;font-weight:700}
.ea-card-sub{font-size:.78rem;color:var(--ea-muted);margin-top:3px}
.ea-kpi{display:flex;flex-direction:column;gap:12px;position:relative;overflow:hidden}
.ea-kpi::after{content:"";position:absolute;right:-40px;top:-40px;width:140px;height:140px;border-radius:50%;
background:radial-gradient(circle,var(--glow),transparent 70%);opacity:.28;pointer-events:none}
.ea-kpi-top{display:flex;align-items:center;gap:12px}
.ea-ico{width:42px;height:42px;border-radius:13px;display:grid;place-items:center;color:#fff;flex:none;
background:linear-gradient(135deg,var(--a),var(--b));box-shadow:0 10px 24px -8px var(--glow)}
.ea-kpi-label{font-size:.84rem;color:var(--ea-muted);font-weight:600}
.ea-kpi-value{font-size:2.15rem;font-weight:800;letter-spacing:-.03em;line-height:1}
.ea-kpi-value small{font-size:1rem;font-weight:600;color:var(--ea-muted);letter-spacing:0;margin-left:4px}
.ea-kpi-detail{font-size:.78rem;color:var(--ea-muted)}
.ea-track{height:8px;border-radius:99px;background:rgba(255,255,255,.08);overflow:hidden}
.ea-fill{height:100%;border-radius:99px;background:linear-gradient(90deg,var(--a),var(--b));box-shadow:0 0 14px var(--glow)}
.ea-legend{display:flex;gap:14px;flex-wrap:wrap;font-size:.74rem;color:var(--ea-muted)}
.ea-legend span{display:inline-flex;align-items:center;gap:6px}
.ea-scroll{overflow-x:auto;padding-bottom:4px}
.ea-chart{display:grid;grid-template-columns:34px minmax(0,1fr);grid-template-rows:220px auto;column-gap:8px;margin-top:34px}
.ea-yaxis{position:relative}
.ea-yaxis span{position:absolute;right:0;transform:translateY(50%);font-size:.68rem;color:var(--ea-muted)}
.ea-plot{position:relative}
.ea-lines i{position:absolute;left:0;right:0;height:1px;background:rgba(255,255,255,.06)}
.ea-seuil{position:absolute;left:0;right:0;border-top:1.5px dashed rgba(251,113,133,.8);z-index:2}
.ea-seuil span{position:absolute;right:0;top:-20px;font-size:.68rem;color:#FDA4AF;background:rgba(10,11,20,.8);padding:1px 7px;border-radius:99px}
.ea-cols{position:absolute;inset:0;display:flex;gap:10px}
.ea-col{flex:1;min-width:34px;display:flex;align-items:flex-end}
.ea-bar{width:100%;min-height:3px;position:relative;border-radius:10px 10px 4px 4px;transform-origin:bottom;
background:linear-gradient(180deg,var(--a),var(--b));box-shadow:0 0 24px -4px var(--glow);animation:ea-grow .8s cubic-bezier(.2,.8,.2,1) both;transition:filter .2s}
.ea-col:hover .ea-bar{filter:brightness(1.25)}
.ea-bar-val{position:absolute;top:-22px;left:-6px;right:-6px;text-align:center;font-size:.74rem;font-weight:700;color:var(--ea-text)}
@keyframes ea-grow{from{transform:scaleY(.04);opacity:.3}to{transform:scaleY(1);opacity:1}}
.ea-xlabels{display:flex;gap:10px;margin-top:10px}
.ea-xl{flex:1;min-width:34px;text-align:center;display:flex;flex-direction:column;gap:2px;overflow:hidden}
.ea-xl b{font-size:.8rem}
.ea-xl span{font-size:.64rem;color:var(--ea-muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ea-donut{position:relative;width:196px;height:196px;margin:18px auto 14px}
.ea-ring{position:absolute;inset:0;border-radius:50%;filter:drop-shadow(0 0 18px rgba(139,92,246,.35));
-webkit-mask:radial-gradient(farthest-side,transparent calc(100% - 24px),#000 calc(100% - 23px));
mask:radial-gradient(farthest-side,transparent calc(100% - 24px),#000 calc(100% - 23px))}
.ea-donut-center{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center}
.ea-donut-center b{font-size:2.3rem;font-weight:800;letter-spacing:-.03em;line-height:1}
.ea-donut-center span{font-size:.76rem;color:var(--ea-muted);margin-top:4px}
.ea-lg{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:10px}
.ea-lg li{display:flex;align-items:center;gap:10px;font-size:.84rem}
.ea-lg .ea-lg-name{flex:1;color:var(--ea-muted)}
.ea-lg .ea-lg-val small{color:var(--ea-muted);margin-left:6px}
.ea-rows{margin-top:10px}
.ea-row{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:14px;align-items:center;padding:13px 0;border-top:1px solid var(--ea-line)}
.ea-row:first-child{border-top:0}
.ea-rank{width:34px;height:34px;border-radius:11px;display:grid;place-items:center;font-weight:800;font-size:.85rem;color:#fff;
background:linear-gradient(135deg,var(--a),var(--b));box-shadow:0 8px 18px -8px var(--glow)}
.ea-row-main{min-width:0}
.ea-row-name{font-weight:700;font-size:.92rem;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.ea-row-meta{font-size:.74rem;color:var(--ea-muted);margin:2px 0 7px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ea-row-pct{font-weight:800;font-size:1.05rem}
.ea-tag{font-size:.64rem;font-weight:700;letter-spacing:.06em;text-transform:uppercase;padding:2px 8px;border-radius:99px;
background:rgba(251,113,133,.15);color:#FDA4AF;border:1px solid rgba(251,113,133,.35)}
.ea-ia{position:relative;overflow:hidden;border-style:dashed;border-color:rgba(139,92,246,.45);
background:linear-gradient(135deg,rgba(139,92,246,.14),rgba(34,211,238,.05))}
.ea-ia-head{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.ea-ia-text{margin:14px 0 12px;font-size:.88rem;color:#C9CBE0;line-height:1.55;max-width:780px}
.ea-pills{display:flex;gap:8px;flex-wrap:wrap}
.ea-pill{padding:6px 12px;border-radius:99px;font-size:.78rem;background:rgba(255,255,255,.06);border:1px solid var(--ea-line)}
.ea-pill b{margin-left:6px;color:#C4B5FD}
.ea-etat{margin-left:auto;font-size:.7rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;padding:5px 12px;border-radius:99px}
.ea-etat.ea-ok{background:rgba(52,211,153,.15);color:#6EE7B7;border:1px solid rgba(52,211,153,.5)}
.ea-etat.ea-off{background:rgba(138,141,166,.15);color:#B9BCD3;border:1px solid rgba(138,141,166,.45)}
.ea-etat.ea-manque{background:rgba(245,158,11,.15);color:#FCD34D;border:1px solid rgba(245,158,11,.5)}
.ea-valide{margin:6px 0 14px}
.ea-meta{font-size:.78rem;color:var(--ea-muted);margin:8px 0 4px}
.ea-empty{text-align:center;padding:54px 24px}
.ea-empty .ea-ico{margin:0 auto 16px;width:60px;height:60px;border-radius:18px}
.ea-empty h2{font-size:1.5rem;margin:0 0 8px;color:#fff}
.ea-empty p{color:var(--ea-muted);max-width:560px;margin:0 auto 6px;font-size:.92rem;line-height:1.55}
.ea-steps{display:flex;gap:14px;justify-content:center;flex-wrap:wrap;margin-top:22px}
.ea-step{padding:10px 16px;border-radius:14px;background:rgba(255,255,255,.05);border:1px solid var(--ea-line);font-size:.82rem}
.ea-step b{color:#C4B5FD;margin-right:6px}
.ea-error{border-color:rgba(251,113,133,.45);background:linear-gradient(180deg,rgba(251,113,133,.10),rgba(251,113,133,.03))}
.ea-error .ea-card-title{color:#FDA4AF}
.ea-error p{margin:10px 0 0;line-height:1.55;font-size:.92rem;color:#F1F2FA}
.ea-brand{display:flex;align-items:center;gap:12px;padding:4px 2px 14px}
.ea-logo{width:42px;height:42px;border-radius:13px;display:grid;place-items:center;color:#fff;
background:linear-gradient(135deg,#8B5CF6,#22D3EE);box-shadow:0 10px 26px -8px rgba(139,92,246,.9)}
.ea-brand-name{font-weight:800;font-size:1.12rem;letter-spacing:-.01em;color:#fff}
.ea-brand-tag{font-size:.72rem;color:#8A8DA6}
.ea-section{font-size:.68rem;letter-spacing:.18em;text-transform:uppercase;color:#8A8DA6;font-weight:700;margin:20px 0 6px}
.ea-privacy{display:flex;gap:12px;padding:14px;margin-top:22px;border-radius:16px;font-size:.78rem;line-height:1.5;color:#B9BCD3;
background:linear-gradient(135deg,rgba(52,211,153,.10),rgba(255,255,255,.02));border:1px solid rgba(52,211,153,.25)}
.ea-privacy b{display:block;color:#fff;margin-bottom:2px}
.ea-privacy svg{color:#34D399;flex:none;margin-top:2px}
"""


def css() -> str:
    """Le CSS du site, sur une seule ligne et prêt à être inséré dans une balise <style>."""
    return "".join(ligne.strip() for ligne in _CSS.splitlines())


def balise_style() -> str:
    return f"<style>{css()}</style>"


# ---------------------------------------------------------------------------
# Barre latérale
# ---------------------------------------------------------------------------
def marque() -> str:
    return ('<div class="ea-brand"><div class="ea-logo">' + _icone("graphique", 22) + '</div>'
            '<div><div class="ea-brand-name">EduAnalyse</div>'
            '<div class="ea-brand-tag">Assistant d\'analyse pour professeurs</div></div></div>')


def titre_section(texte: str) -> str:
    return f'<div class="ea-section">{_e(texte)}</div>'


def carte_confidentialite() -> str:
    return ('<div class="ea-privacy">' + _icone("cadenas", 20) +
            '<div><b>Données anonymisées uniquement</b>'
            'L\'application n\'enregistre aucun fichier sur le disque. Utilisez des codes (E001), jamais des noms.</div></div>')


# ---------------------------------------------------------------------------
# Cartes simples
# ---------------------------------------------------------------------------
def carte_erreur(message: str, titre: str = "Fichier refusé") -> str:
    return ('<div class="ea-root"><div class="ea-card ea-error"><div class="ea-card-head"><div class="ea-kpi-top">'
            '<div class="ea-ico ea-acc-rose">' + _icone("alerte") + '</div>'
            f'<div class="ea-card-title">{_e(titre)}</div></div></div>'
            f'<p>{_e(message)}</p></div></div>')


def bandeau(messages: list[str]) -> str:
    """Un ou plusieurs rappels (fond orange), à afficher hors du tableau de bord."""
    return '<div class="ea-root">' + _avertissements(messages) + '</div>'


def etat_vide(consigne: str) -> str:
    return ('<div class="ea-root"><div class="ea-card ea-empty"><div class="ea-ico ea-acc-violet">' + _icone("fichier", 28) + '</div>'
            '<h2>Chargez les résultats de votre classe</h2>'
            '<p>Choisissez votre fichier dans la barre latérale. L\'application le vérifie, calcule les résultats '
            'et affiche les graphiques.</p>'
            f'<p><b>{_e(consigne)}</b></p>'
            '<p>Vous voulez juste essayer ? Choisissez « Démonstration » dans la barre latérale.</p>'
            '<div class="ea-steps"><div class="ea-step"><b>1</b>Fichier anonymisé</div>'
            '<div class="ea-step"><b>2</b>Vérification automatique</div>'
            '<div class="ea-step"><b>3</b>Résultats et graphiques</div></div></div></div>')


# État de l'assistant IA : (classe CSS, libellé, couleur de la pastille)
_ETATS_IA = {
    "pret": ("ea-ok", "prêt", "#34D399"),
    "hors_ligne": ("ea-off", "hors ligne", "#8A8DA6"),
    "modele_absent": ("ea-manque", "modèle absent", "#F59E0B"),
}


def _etat_ia(etat: str) -> tuple[str, str, str]:
    return _ETATS_IA.get(etat, _ETATS_IA["hors_ligne"])


def _entete(origine: str, nb_eleves: int, nb_questions: int, nb_notions: int, modele: str, etat_ia: str) -> str:
    resume = " · ".join([_pluriel(nb_eleves, "élève"), _pluriel(nb_questions, "question"),
                         _pluriel(nb_notions, "notion")])
    _, libelle, couleur = _etat_ia(etat_ia)
    return ('<div class="ea-top"><div><div class="ea-eyebrow">Tableau de bord</div>'
            '<div class="ea-h1">Analyse des résultats de la classe</div>'
            f'<div class="ea-sub">{_e(origine)} · {resume}</div></div>'
            '<div class="ea-chips">'
            '<span class="ea-chip"><span class="ea-dot" style="background:#34D399;box-shadow:0 0 10px #34D399"></span>Données anonymisées</span>'
            f'<span class="ea-chip"><span class="ea-dot" style="background:{couleur};box-shadow:0 0 10px {couleur}"></span>'
            f'IA locale : {_e(modele)} · {libelle}</span>'
            '</div></div>')


def _avertissements(messages: list[str]) -> str:
    return "".join(f'<div class="ea-warn">{_icone("alerte", 18)}<span>{_e(m)}</span></div>' for m in messages)


# ---------------------------------------------------------------------------
# Indicateurs
# ---------------------------------------------------------------------------
def _carte_kpi(icone: str, accent: str, libelle: str, valeur_html: str, detail: str,
               progression: float | None = None) -> str:
    barre = (f'<div class="ea-track"><div class="ea-fill" style="width:{_css_pct(progression)}%"></div></div>'
             if progression is not None else "")
    return (f'<div class="ea-card ea-kpi ea-acc-{accent}"><div class="ea-kpi-top">'
            f'<div class="ea-ico">{_icone(icone)}</div><div class="ea-kpi-label">{_e(libelle)}</div></div>'
            f'<div class="ea-kpi-value">{valeur_html}</div>{barre}<div class="ea-kpi-detail">{_e(detail)}</div></div>')


def _indicateurs(stats: dict, nb_a_revoir: int, nb_notions: int, seuil: float) -> str:
    detail_revoir = (f"Sous le seuil de {fmt(seuil)} %" if nb_a_revoir else "Aucune notion sous le seuil")
    return ('<div class="ea-grid-kpi">' +
            _carte_kpi("eleves", "violet", "Élèves", fmt(stats["nb_eleves"]),
                       f"{_pluriel(stats['nb_questions'], 'question')} · {fmt(stats['points_total'])} points") +
            _carte_kpi("graphique", "cyan", "Moyenne",
                       f'{fmt(stats["moyenne"])}<small>/ {fmt(stats["points_total"])}</small>',
                       f"Médiane {fmt(stats['mediane'])} · min {fmt(stats['minimum'])} · max {fmt(stats['maximum'])}") +
            _carte_kpi("cible", "green", "Réussite globale", fmt_pct(stats["reussite_globale_pct"]),
                       "Points obtenus / possibles", progression=stats["reussite_globale_pct"]) +
            _carte_kpi("livre", "rose" if nb_a_revoir else "green", "Notions à revoir",
                       f'{nb_a_revoir}<small>/ {nb_notions}</small>', detail_revoir) +
            '</div>')


# ---------------------------------------------------------------------------
# Graphique en colonnes : réussite par question
# ---------------------------------------------------------------------------
def _legende_niveaux(seuil: float) -> str:
    bon = analysis.NIVEAU_BON_PCT
    return ('<div class="ea-legend">'
            f'<span><i class="ea-dot" style="background:#FB7185"></i>Faible (&lt; {fmt(seuil)} %)</span>'
            f'<span><i class="ea-dot" style="background:#8B5CF6"></i>Moyen ({fmt(seuil)}–{fmt(bon)} %)</span>'
            f'<span><i class="ea-dot" style="background:#34D399"></i>Bon (≥ {fmt(bon)} %)</span></div>')


def graphique_questions(tableau, seuil: float) -> str:
    colonnes, etiquettes = [], []
    for ligne in tableau.itertuples(index=False):
        niveau = analysis.niveau(ligne.reussite_pct, seuil)
        titre = f"{ligne.question} · {ligne.notion} : {fmt_pct(ligne.reussite_pct)}"
        colonnes.append(f'<div class="ea-col" title="{_e(titre)}"><div class="ea-bar ea-{niveau}" '
                        f'style="height:{_css_pct(ligne.reussite_pct)}%"><span class="ea-bar-val">{fmt(ligne.reussite_pct, 1)}</span></div></div>')
        etiquettes.append(f'<div class="ea-xl"><b>{_e(ligne.question)}</b><span>{_e(ligne.notion)}</span></div>')
    axe = "".join(f'<span style="bottom:{v}%">{v}</span>' for v in (0, 25, 50, 75, 100))
    lignes = "".join(f'<i style="bottom:{v}%"></i>' for v in (0, 25, 50, 75, 100))
    largeur_min = 42 + len(colonnes) * 46
    return ('<div class="ea-card"><div class="ea-card-head"><div><div class="ea-card-title">Réussite par question</div>'
            '<div class="ea-card-sub">Part des points obtenus par la classe, en %</div></div>' + _legende_niveaux(seuil) + '</div>'
            f'<div class="ea-scroll"><div class="ea-chart" style="min-width:{largeur_min}px">'
            f'<div class="ea-yaxis">{axe}</div>'
            f'<div class="ea-plot"><div class="ea-lines">{lignes}</div>'
            f'<div class="ea-seuil" style="bottom:{_css_pct(seuil)}%"><span>seuil {fmt(seuil)} %</span></div>'
            f'<div class="ea-cols">{"".join(colonnes)}</div></div>'
            f'<div></div><div class="ea-xlabels">{"".join(etiquettes)}</div></div></div></div>')


# ---------------------------------------------------------------------------
# Anneau : niveau des élèves
# ---------------------------------------------------------------------------
def anneau_niveaux(repartition: dict[str, int], seuil: float) -> str:
    total = sum(repartition.values()) or 1
    part_bon = repartition["bon"] / total * 100
    part_moyen = part_bon + repartition["moyen"] / total * 100
    degrade = (f"conic-gradient(#34D399 0 {part_bon:.2f}%,#8B5CF6 {part_bon:.2f}% {part_moyen:.2f}%,"
               f"#FB7185 {part_moyen:.2f}% 100%)")
    bon = analysis.NIVEAU_BON_PCT
    lignes = [("#34D399", f"Bon (≥ {fmt(bon)} %)", repartition["bon"]),
              ("#8B5CF6", f"Moyen ({fmt(seuil)}–{fmt(bon)} %)", repartition["moyen"]),
              ("#FB7185", f"Faible (&lt; {fmt(seuil)} %)", repartition["faible"])]
    legende = "".join(
        f'<li><i class="ea-dot" style="background:{couleur}"></i><span class="ea-lg-name">{nom}</span>'
        f'<span class="ea-lg-val"><b>{nombre}</b><small>{round(nombre / total * 100)} %</small></span></li>'
        for couleur, nom, nombre in lignes)
    return ('<div class="ea-card"><div class="ea-card-title">Niveau des élèves</div>'
            '<div class="ea-card-sub">Selon leur total de points</div>'
            f'<div class="ea-donut"><div class="ea-ring" style="background:{degrade}"></div>'
            f'<div class="ea-donut-center"><b>{sum(repartition.values())}</b><span>élèves</span></div></div>'
            f'<ul class="ea-lg">{legende}</ul></div>')


# ---------------------------------------------------------------------------
# Listes : notions et questions les plus faibles
# ---------------------------------------------------------------------------
def liste_notions(tableau, seuil: float) -> str:
    lignes = []
    for ligne in tableau.sort_values("reussite_pct", kind="stable").itertuples(index=False):
        niveau = analysis.niveau(ligne.reussite_pct, seuil)
        etiquette = '<span class="ea-tag">À revoir</span>' if niveau == "faible" else ""
        meta = f"{_pluriel(ligne.nb_questions, 'question')} · {fmt(ligne.points_max)} points"
        lignes.append(
            f'<div class="ea-row ea-{niveau}"><div class="ea-rank">{_icone("livre", 16)}</div>'
            f'<div class="ea-row-main"><div class="ea-row-name">{_e(ligne.notion)}{etiquette}</div>'
            f'<div class="ea-row-meta">{_e(meta)}</div>'
            f'<div class="ea-track"><div class="ea-fill" style="width:{_css_pct(ligne.reussite_pct)}%"></div></div></div>'
            f'<div class="ea-row-pct">{fmt_pct(ligne.reussite_pct)}</div></div>')
    return ('<div class="ea-card"><div class="ea-card-title">Réussite par notion</div>'
            '<div class="ea-card-sub">De la plus faible à la plus forte</div>'
            f'<div class="ea-rows">{"".join(lignes)}</div></div>')


def liste_questions(tableau, seuil: float) -> str:
    lignes = []
    for rang, ligne in enumerate(tableau.itertuples(index=False), start=1):
        niveau = analysis.niveau(ligne.reussite_pct, seuil)
        lignes.append(
            f'<div class="ea-row ea-{niveau}"><div class="ea-rank">{rang}</div>'
            f'<div class="ea-row-main"><div class="ea-row-name">{_e(ligne.question)}</div>'
            f'<div class="ea-row-meta">{_e(ligne.notion)} · {fmt(ligne.moyenne)} sur {fmt(ligne.points_max)} points en moyenne</div>'
            f'<div class="ea-track"><div class="ea-fill" style="width:{_css_pct(ligne.reussite_pct)}%"></div></div></div>'
            f'<div class="ea-row-pct">{fmt_pct(ligne.reussite_pct)}</div></div>')
    return ('<div class="ea-card"><div class="ea-card-title">Questions les moins réussies</div>'
            '<div class="ea-card-sub">Celles qui méritent d\'être reprises en priorité</div>'
            f'<div class="ea-rows">{"".join(lignes)}</div></div>')


# ---------------------------------------------------------------------------
# Panneau « assistant IA »
# ---------------------------------------------------------------------------
def _texte_ia(etat: str, modele: str, nb_a_revoir: int) -> str:
    """Le message du panneau, selon que l'assistant est prêt ou non."""
    if etat == "hors_ligne":
        return ("Ollama ne répond pas. Lancez l'application Ollama (icône de lama près de l'horloge, sinon "
                "menu Démarrer puis Ollama), puis rechargez cette page.")
    if etat == "modele_absent":
        return f"Le modèle « {modele} » n'est pas installé. Dans PowerShell, tapez : ollama pull {modele}"
    if nb_a_revoir == 0:
        return ("Aucune notion n'est sous le seuil : il n'y a rien à remédier. "
                "Vous pouvez relever le seuil dans la barre latérale.")
    return ("Un modèle d'IA qui tourne sur votre ordinateur propose des activités de révision pour les notions "
            "faibles. Il reçoit <b>uniquement</b> le résumé ci-dessous : aucun nom, aucun identifiant, aucune note "
            "individuelle. Ses suggestions doivent toujours être vérifiées et validées par le professeur.")


def panneau_ia(resume: dict, etat: str = "hors_ligne", modele: str = "") -> str:
    classe_etat, libelle, _ = _etat_ia(etat)
    texte = _texte_ia(etat, modele, len(resume["notions_a_revoir"]))
    if etat == "pret" and resume["notions_a_revoir"]:
        corps = texte                       # contient du HTML écrit par nous (<b>), sans texte de fichier
    else:
        corps = _e(texte)
    pastilles = [f'<span class="ea-pill">{_e(n["notion"])}<b>{fmt_pct(n["reussite_pct"])}</b></span>'
                 for n in resume["notions_a_revoir"]]
    pastilles += [f'<span class="ea-pill">{_e(q["question"])} · {_e(q["notion"])}<b>{fmt_pct(q["reussite_pct"])}</b></span>'
                  for q in resume["questions_faibles"]]
    return ('<div class="ea-card ea-ia"><div class="ea-ia-head"><div class="ea-ico ea-acc-violet">' + _icone("eclair") + '</div>'
            '<div><div class="ea-card-title">Recommandations de remédiation</div>'
            f'<div class="ea-card-sub">Assistant IA local · {_e(modele)}</div></div>'
            f'<span class="ea-etat {classe_etat}">{libelle}</span></div>'
            f'<div class="ea-ia-text">{corps}</div>'
            '<div class="ea-card-sub" style="margin-bottom:8px">Ce que l\'IA reçoit</div>'
            f'<div class="ea-pills">{"".join(pastilles)}</div></div>')


# ---------------------------------------------------------------------------
# Assemblage de la page
# ---------------------------------------------------------------------------
def tableau_de_bord(donnees: DonneesClasse, origine: str, seuil: float, nb_questions: int,
                    modele: str = "qwen3.5:4b", etat_ia: str = "hors_ligne") -> str:
    """Toute la page d'analyse, en une seule chaîne HTML."""
    stats = analysis.statistiques_generales(donnees)
    par_question = analysis.reussite_par_question(donnees)
    par_notion = analysis.reussite_par_notion(donnees)
    resume = analysis.resume_pour_ia(donnees, nb_questions, seuil)
    return ('<div class="ea-root">' +
            _entete(origine, stats["nb_eleves"], stats["nb_questions"], len(par_notion), modele, etat_ia) +
            _avertissements(resume["avertissements"]) +
            _indicateurs(stats, len(resume["notions_a_revoir"]), len(par_notion), seuil) +
            '<div class="ea-grid-main">' + graphique_questions(par_question, seuil) +
            anneau_niveaux(analysis.repartition_par_niveau(donnees, seuil), seuil) + '</div>'
            '<div class="ea-grid-lists">' + liste_notions(par_notion, seuil) +
            liste_questions(analysis.questions_les_moins_reussies(donnees, nb_questions), seuil) + '</div>' +
            panneau_ia(resume, etat_ia, modele) + '</div>')
