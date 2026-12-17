import html
import inspect
import json
from pathlib import Path
import pandas as pd
import streamlit as st
import duckdb
import matplotlib.pyplot as plt
from matplotlib.ticker import ScalarFormatter
import seaborn as sns
from moteur import initialiser_moteur, rechercher_titre_V2, recommander_V2

# --- CONFIGURATION DE LA PAGE ---
st.set_page_config(
    page_title="Creuse ta lecture",
    page_icon="📖",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --- GESTION DE LA SAUVEGARDE UTILISATEURS (JSON) ---
FICHIER_UTILISATEURS = Path(__file__).parent / "donnees_utilisateurs.json"

COMPTES_PAR_DEFAUT = {
    "admin": {
        "email": "admin@creusetalecture.fr",
        "mot_de_passe": "admin123",
        "role": "admin",
        "favoris": [],
        "liste_lecture": [],
        "deja_lus": [],
    },
    "utilisateur": {
        "email": "utilisateur@creusetalecture.fr",
        "mot_de_passe": "lecture123",
        "role": "utilisateur",
        "favoris": [],
        "liste_lecture": [],
        "deja_lus": [],
    },
}


def charger_utilisateurs():
    if not FICHIER_UTILISATEURS.exists():
        sauvegarder_utilisateurs(COMPTES_PAR_DEFAUT)
        return json.loads(json.dumps(COMPTES_PAR_DEFAUT))
    with open(FICHIER_UTILISATEURS, "r", encoding="utf-8") as f:
        donnees = json.load(f)
    for infos in donnees.values():
        infos.setdefault("email", "")
        infos.setdefault("favoris", [])
        infos.setdefault("liste_lecture", [])
        infos.setdefault("deja_lus", [])
        infos.setdefault("role", "utilisateur")
    return donnees


def sauvegarder_utilisateurs(donnees):
    with open(FICHIER_UTILISATEURS, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, indent=2)


def synchroniser_session_vers_fichier():
    """Enregistre immédiatement les listes de l'utilisateur connecté dans le fichier JSON."""
    user = st.session_state.utilisateur
    if not user:
        return
    donnees = charger_utilisateurs()
    if user in donnees:
        donnees[user]["favoris"] = st.session_state.favoris
        donnees[user]["liste_lecture"] = st.session_state.liste_lecture
        donnees[user]["deja_lus"] = st.session_state.deja_lus
        sauvegarder_utilisateurs(donnees)


# --- CSS PERSONNALISÉ (CHARTE GRAPHIQUE DES MAQUETTES) ---
st.markdown(
    """
    <style>
    header[data-testid="stHeader"] {
        background: transparent;
    }
    .block-container {
        padding-top: 1rem;
        max-width: 1200px;
    }
    /* Bandeau bleu nuit */
    .top-banner {
        background-color: #183153;
        padding: 14px 24px;
        border-radius: 6px 6px 0 0;
        color: #FFFFFF !important;
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 10px;
    }
    .top-banner .logo-box {
        background-color: #FFFFFF !important;
        color: #183153 !important;
        padding: 6px 14px;
        border-radius: 4px;
        font-weight: 800;
        font-size: 1.05rem;
        line-height: 1.1;
        border-left: 5px solid #B85D3B;
    }
    .top-banner .logo-box span {
        color: #B85D3B !important;
    }
    /* Bandeau terracotta */
    .sub-banner {
        background-color: #B85D3B;
        height: 10px;
        border-radius: 4px;
        margin: 8px 0 20px 0;
    }
    /* Champs de saisie arrondis */
    div[data-baseweb="input"] > div,
    div[data-baseweb="select"] > div {
        border: 1.5px solid #B85D3B !important;
        border-radius: 20px !important;
    }
    /* Boutons blancs avec bordure terracotta */
    div.stButton > button, div[data-testid="stFormSubmitButton"] > button {
        background-color: #FFFFFF !important;
        color: #183153 !important;
        border: 1.5px solid #B85D3B !important;
        border-radius: 20px !important;
        font-weight: 700 !important;
    }
    div.stButton > button:hover, div[data-testid="stFormSubmitButton"] > button:hover {
        background-color: #B85D3B !important;
        color: #FFFFFF !important;
    }
    /* Carte couverture de livre */
    .book-cover {
        background: linear-gradient(160deg, #0B0B45 0%, #161B6D 100%);
        color: #F5E6CC !important;
        border-radius: 6px;
        padding: 18px 14px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        text-align: center;
        box-shadow: 0 6px 14px rgba(0, 0, 0, 0.15);
        margin-bottom: 10px;
    }
    .book-cover-author {
        font-size: 0.72rem;
        text-transform: uppercase;
        letter-spacing: 1.2px;
        color: #D49A6A !important;
    }
    .book-cover-star {
        font-size: 1.6rem;
        color: #F5E6CC !important;
    }
    .book-cover-title {
        font-family: Georgia, serif;
        font-size: 1.05rem;
        font-weight: bold;
        color: #E8834A !important;
        display: -webkit-box;
        -webkit-line-clamp: 3;
        -webkit-box-orient: vertical;
        overflow: hidden;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# --- INITIALISATION DES DONNÉES & DE LA SESSION ---
moteur = initialiser_moteur()
df_livres = moteur["df"]

if "utilisateur" not in st.session_state:
    st.session_state.utilisateur = None
if "role" not in st.session_state:
    st.session_state.role = None
if "page" not in st.session_state:
    st.session_state.page = "login"
if "historique_pages" not in st.session_state:
    st.session_state.historique_pages = []
if "derniere_recherche_accueil" not in st.session_state:
    st.session_state.derniere_recherche_accueil = ""
if "favoris" not in st.session_state:
    st.session_state.favoris = []
if "liste_lecture" not in st.session_state:
    st.session_state.liste_lecture = []
if "deja_lus" not in st.session_state:
    st.session_state.deja_lus = []
if "livre_selectionne_id" not in st.session_state:
    st.session_state.livre_selectionne_id = None
if "livre_source_reco_id" not in st.session_state:
    st.session_state.livre_source_reco_id = None
if "genre_actif" not in st.session_state:
    st.session_state.genre_actif = None
if "livre_semaine_id" not in st.session_state:
    candidats_semaine = df_livres[df_livres["note_moyenne"].notna()]
    if candidats_semaine.empty:
        candidats_semaine = df_livres
    st.session_state.livre_semaine_id = str(candidats_semaine.sample(1).iloc[0]["work_id"])


# --- MOTEUR DE RECOMMANDATION PERSONNALISÉ (RÈGLES MÉTIER + EXCLUSIONS) ---
def trier_par_qualite(df_candidats):
    """Trie les livres par note pondérée, note moyenne puis nombre d'avis."""
    if df_candidats.empty:
        return df_candidats
    colonnes_tri = [c for c in ["note_ponderee", "note_moyenne", "nb_notes"] if c in df_candidats.columns]
    if not colonnes_tri:
        return df_candidats
    return df_candidats.sort_values(
        by=colonnes_tri,
        ascending=[False] * len(colonnes_tri),
        na_position="last",
    )


def generer_5_recommandations(livre_source):
    """
    Règles de recommandation :
    - Exclut le livre source, les livres déjà lus et les livres dans la liste de lecture.
    - 1) Jusqu'à 2 livres du même auteur (mieux notés). Si tous sont déjà lus/en liste, passe à la suite.
    - 2) Complète avec des livres du même sujet / similaires ayant une bonne note.
    - 3) En dernier recours (si pas de sujet correspondant), complète avec les meilleures notes globales.
    """
    work_id_source = str(livre_source["work_id"])
    exclus = (
        {work_id_source}
        | {str(x) for x in st.session_state.deja_lus}
        | {str(x) for x in st.session_state.liste_lecture}
    )

    df_dispo = df_livres[~df_livres["work_id"].astype(str).isin(exclus)].copy()
    if df_dispo.empty:
        return df_dispo

    selections = []
    ids_choisis = set()

    # 1. MÊME AUTEUR (maximum 2 livres)
    auteurs_source = {
        a.strip().lower()
        for a in str(livre_source.get("auteurs", "")).split("|")
        if a.strip() and a.strip().lower() != "nan"
    }
    if auteurs_source:
        def meme_auteur(val):
            auteurs_livre = {a.strip().lower() for a in str(val).split("|") if a.strip()}
            return bool(auteurs_source & auteurs_livre)

        candidats_auteur = trier_par_qualite(df_dispo[df_dispo["auteurs"].apply(meme_auteur)]).head(2)
        for _, row in candidats_auteur.iterrows():
            wid = str(row["work_id"])
            if wid not in ids_choisis:
                selections.append(row)
                ids_choisis.add(wid)

    # 2A. MÊME SUJET / SIMILARITÉ VIA LE MOTEUR V2 (TF-IDF + KNN) AVEC BONNE NOTE
    if len(selections) < 5:
        nb_marge = 25 + len(exclus)
        params = [p for p in inspect.signature(recommander_V2).parameters if p not in ("moteur", "work_id")]
        kwargs_reco = {params[0]: nb_marge} if params else {}
        recos_moteur = recommander_V2(moteur, work_id_source, **kwargs_reco)

        if not recos_moteur.empty:
            recos_moteur = recos_moteur[
                ~recos_moteur["work_id"].astype(str).isin(exclus | ids_choisis)
            ]
            # On privilégie les meilleures notes parmi les livres similaires
            recos_moteur = trier_par_qualite(recos_moteur)
            for _, row in recos_moteur.iterrows():
                if len(selections) >= 5:
                    break
                wid = str(row["work_id"])
                if wid not in ids_choisis:
                    selections.append(row)
                    ids_choisis.add(wid)

    # 2B. COMPLÉMENT PAR CORRESPONDANCE DIRECTE DE SUJETS / CATÉGORIES
    if len(selections) < 5:
        texte_sujets = f"{livre_source.get('sujets', '')} {livre_source.get('categories', '')}"
        mots_sujets = [
            m.strip().lower()
            for m in texte_sujets.replace("|", ",").replace(";", ",").split(",")
            if len(m.strip()) >= 3 and m.strip().lower() != "nan"
        ]
        if mots_sujets:
            import re
            motif_sujets = "|".join(re.escape(m) for m in mots_sujets[:10])
            reste_df = df_dispo[~df_dispo["work_id"].astype(str).isin(ids_choisis)]
            masque_sujet = (
                reste_df["sujets"].fillna("").str.contains(motif_sujets, case=False, regex=True, na=False)
                | reste_df["categories"].fillna("").str.contains(motif_sujets, case=False, regex=True, na=False)
            )
            candidats_sujets = trier_par_qualite(reste_df[masque_sujet])
            for _, row in candidats_sujets.iterrows():
                if len(selections) >= 5:
                    break
                wid = str(row["work_id"])
                if wid not in ids_choisis:
                    selections.append(row)
                    ids_choisis.add(wid)

    # 3. REPLI SUR LES MEILLEURES NOTES GLOBALES DU CATALOGUE
    if len(selections) < 5:
        reste_df = trier_par_qualite(df_dispo[~df_dispo["work_id"].astype(str).isin(ids_choisis)])
        for _, row in reste_df.iterrows():
            if len(selections) >= 5:
                break
            wid = str(row["work_id"])
            if wid not in ids_choisis:
                selections.append(row)
                ids_choisis.add(wid)

    if not selections:
        return df_livres.iloc[0:0]
    return pd.DataFrame(selections).head(5)


# --- FONCTIONS UTILITAIRES D'INTERFACE & NAVIGATION ---
def capturer_etat_actuel():
    """Enregistre l'état complet de l'écran avant de changer de page."""
    return {
        "page": st.session_state.page,
        "livre_selectionne_id": st.session_state.livre_selectionne_id,
        "livre_source_reco_id": st.session_state.livre_source_reco_id,
        "genre_actif": st.session_state.genre_actif,
        "recherche_rapide": st.session_state.get("barre_recherche_haut", ""),
        "derniere_recherche_accueil": st.session_state.derniere_recherche_accueil,
    }


def aller_vers(page_cible, work_id=None, livre_source_reco_id=None, enregistrer_historique=True):
    if enregistrer_historique and st.session_state.page != "login":
        st.session_state.historique_pages.append(capturer_etat_actuel())

    st.session_state.page = page_cible
    if work_id is not None:
        st.session_state.livre_selectionne_id = str(work_id)
    if livre_source_reco_id is not None:
        st.session_state.livre_source_reco_id = str(livre_source_reco_id)
    st.rerun()


def revenir_en_arriere():
    """Restaure exactement l'écran précédent (y compris la recherche ou le livre source)."""
    if st.session_state.historique_pages:
        etat = st.session_state.historique_pages.pop()
        st.session_state.page = etat["page"]
        st.session_state.livre_selectionne_id = etat["livre_selectionne_id"]
        st.session_state.livre_source_reco_id = etat["livre_source_reco_id"]
        st.session_state.genre_actif = etat["genre_actif"]
        st.session_state["barre_recherche_haut"] = etat["recherche_rapide"]
        st.session_state.derniere_recherche_accueil = etat["derniere_recherche_accueil"]
    else:
        st.session_state["barre_recherche_haut"] = ""
        st.session_state.page = "accueil"


def naviguer_sans_recherche(page_cible, genre=None, work_id=None, reinitialiser_tout=False):
    """Change de page, sauvegarde l'état actuel puis vide la barre de recherche du haut."""
    if reinitialiser_tout:
        st.session_state.derniere_recherche_accueil = ""
        st.session_state.historique_pages = []
    elif st.session_state.page != "login":
        st.session_state.historique_pages.append(capturer_etat_actuel())

    st.session_state["barre_recherche_haut"] = ""
    st.session_state.derniere_recherche_rapide = ""

    if genre is not None:
        st.session_state.genre_actif = genre
    if work_id is not None:
        st.session_state.livre_selectionne_id = str(work_id)

    st.session_state.page = page_cible


def se_deconnecter():
    """Déconnecte proprement l'utilisateur via callback avant le rendu des widgets."""
    st.session_state.utilisateur = None
    st.session_state.role = None
    st.session_state.favoris = []
    st.session_state.liste_lecture = []
    st.session_state.deja_lus = []
    st.session_state.historique_pages = []
    st.session_state.derniere_recherche_accueil = ""
    st.session_state.derniere_recherche_rapide = ""
    st.session_state["barre_recherche_haut"] = ""
    st.session_state.page = "login"


def obtenir_livre(work_id):
    lignes = df_livres[df_livres["work_id"] == str(work_id)]
    if lignes.empty:
        return None
    return lignes.iloc[0]


def formater_note(livre):
    note = livre.get("note_moyenne")
    nb = int(livre.get("nb_notes", 0)) if pd.notna(livre.get("nb_notes")) else 0
    if pd.notna(note):
        return f"{note:.1f}/5 ⭐ ({nb} avis)"
    return "Pas encore noté"


def formater_titre(livre):
    titre = str(livre.get("titre", "Sans titre"))
    work_id = str(livre.get("work_id", ""))

    badges = []
    if work_id in st.session_state.get("deja_lus", []):
        badges.append("✅")
    if work_id in st.session_state.get("favoris", []):
        badges.append("❤️")
    if work_id in st.session_state.get("liste_lecture", []):
        badges.append("🔖")

    return f"{titre} {' '.join(badges)}" if badges else titre


def afficher_couverture(livre, hauteur=230):
    """Affiche la couverture Open Library par-dessus une fausse couverture stylisée de secours."""
    url_image = None

    for col in ["isbn", "isbn13", "isbn_13", "isbn10", "isbn_10"]:
        if col in livre and pd.notna(livre[col]):
            premier_isbn = str(livre[col]).split("|")[0].split(",")[0].strip().replace("-", "")
            if premier_isbn.endswith(".0"):
                premier_isbn = premier_isbn[:-2]
            if premier_isbn and premier_isbn.lower() != "nan":
                url_image = f"https://covers.openlibrary.org/b/isbn/{premier_isbn}-M.jpg?default=false"
                break

    if not url_image:
        work_id = str(livre.get("work_id", "")).strip()
        if work_id.startswith("OL"):
            url_image = f"https://covers.openlibrary.org/w/olid/{work_id}-M.jpg?default=false"

    titre_safe = html.escape(str(livre.get("titre", "Sans titre")))
    auteur_safe = html.escape(str(livre.get("auteurs", "Auteur inconnu")).split("|")[0].strip())

    calque_photo = (
        f'<div style="position:absolute; inset:0; background-image:url(\'{url_image}\'); '
        f'background-size:cover; background-position:center;"></div>'
        if url_image
        else ""
    )

    st.markdown(
        f"""
        <div style="position:relative; height:{hauteur}px; margin-bottom:10px; border-radius:6px; overflow:hidden; box-shadow:0 6px 14px rgba(0,0,0,0.15);">
            <div class="book-cover" style="height:100%; margin:0; box-shadow:none;">
                <div class="book-cover-author">{auteur_safe}</div>
                <div class="book-cover-star">☆ ✦ ☆</div>
                <div class="book-cover-title">{titre_safe}</div>
            </div>
            {calque_photo}
        </div>
        """,
        unsafe_allow_html=True,
    )


def afficher_grille_livres(df_subset, prefixe_cle="grid"):
    """Affiche une grille de 5 livres par ligne comme sur les maquettes."""
    if df_subset.empty:
        st.info("Aucun livre à afficher ici pour le moment.")
        return

    lignes = [df_subset.iloc[i : i + 5] for i in range(0, len(df_subset), 5)]
    for idx_ligne, bloc in enumerate(lignes):
        cols = st.columns(5, gap="medium")
        for idx_col, (_, livre) in enumerate(bloc.iterrows()):
            with cols[idx_col]:
                afficher_couverture(livre)
                st.markdown(f"**{formater_titre(livre)}**")
                st.caption(f"*{livre['auteurs']}*")
                st.button(
                    "Voir le livre",
                    key=f"{prefixe_cle}_{idx_ligne}_{idx_col}_{livre['work_id']}",
                    use_container_width=True,
                    on_click=naviguer_sans_recherche,
                    kwargs={"page_cible": "detail", "work_id": livre["work_id"]},
                )

@st.cache_data
def calculer_kpis_catalogue(df):
    """Calcule tous les indicateurs du catalogue à partir du DataFrame."""
    con = duckdb.connect()
    con.register("livres", df)

    nb_livres_total = len(df)

    # Médiane des avis et livres bien notés
    nb_notes_median = con.execute("""
        SELECT MEDIAN(nb_notes)
        FROM livres
        WHERE nb_notes IS NOT NULL AND nb_notes > 0
    """).fetchone()[0]

    nb_bien_notes = con.execute(f"""
        SELECT COUNT(work_id)
        FROM livres
        WHERE note_moyenne > 4 AND nb_notes > {nb_notes_median}
    """).fetchone()[0]

    # Couvertures disponibles
    nb_cover_dispo, taux_cover_pct = con.execute("""
        SELECT
            COUNT(cover_id),
            ROUND(COUNT(cover_id) * 100.0 / COUNT(*), 2)
        FROM livres
    """).fetchone()

    # Médiane du nombre de lecteurs
    mediane_nb_lecteurs = con.execute("SELECT MEDIAN(nb_lecteurs) FROM livres").fetchone()[0]

    # Catégories et exploitabilité textuelle
    nb_categories = con.execute("SELECT COUNT(*) FROM livres WHERE categories IS NOT NULL").fetchone()[0]
    nbre_sujet_ou_resume, pct_sujet_ou_resume = con.execute("""
        SELECT
            COUNT(*),
            ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM livres), 2)
        FROM livres
        WHERE resume IS NOT NULL OR sujets IS NOT NULL
    """).fetchone()

    df_exploitabilite = con.execute("""
        WITH classification_livres AS (
            SELECT
                CASE
                    WHEN resume IS NOT NULL AND sujets IS NOT NULL THEN 'Résumé et sujets'
                    WHEN resume IS NOT NULL AND sujets IS NULL THEN 'Résumé uniquement'
                    WHEN sujets IS NOT NULL AND resume IS NULL THEN 'Sujets uniquement'
                    ELSE 'Aucun des deux'
                END AS groupes_kpi
            FROM livres
        )
        SELECT
            groupes_kpi,
            COUNT(*) AS nombre_livres,
            ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM livres), 2) AS pourcentage
        FROM classification_livres
        GROUP BY groupes_kpi
    """).df()

    # Auteurs
    con.execute("""
        CREATE OR REPLACE TEMP VIEW catalogue_auteurs AS
        WITH auteurs_eclates AS (
            SELECT DISTINCT
                work_id,
                TRIM(val) AS auteur_brut,
                TRIM(REGEXP_REPLACE(LOWER(strip_accents(TRIM(val))), '[^a-z0-9 ]', '', 'g')) AS auteur_cle
            FROM livres,
            UNNEST(string_split(auteurs, '|')) AS t(val)
            WHERE auteurs IS NOT NULL AND TRIM(auteurs) <> '' AND TRIM(val) <> ''
        )
        SELECT
            work_id,
            auteur_cle,
            FIRST_VALUE(auteur_brut) OVER (PARTITION BY auteur_cle ORDER BY work_id ASC) AS auteur_nom
        FROM auteurs_eclates;
    """)

    nb_avec_auteur, nb_auteurs_distincts, oeuvres_moy_auteur = con.execute("""
        SELECT
            COUNT(DISTINCT work_id),
            COUNT(DISTINCT auteur_cle),
            ROUND(COUNT(*) * 1.0 / COUNT(DISTINCT auteur_cle), 2)
        FROM catalogue_auteurs
    """).fetchone()

    nb_auteur_commun = con.execute("""
        WITH oeuvres_par_auteur AS (
            SELECT auteur_cle, COUNT(DISTINCT work_id) AS nb_oeuvres
            FROM catalogue_auteurs
            GROUP BY auteur_cle
        )
        SELECT COUNT(DISTINCT ca.work_id)
        FROM catalogue_auteurs ca
        INNER JOIN oeuvres_par_auteur opa ON ca.auteur_cle = opa.auteur_cle
        WHERE opa.nb_oeuvres >= 2
    """).fetchone()[0]

    df_top10_auteurs = con.execute("""
        SELECT
            auteur_nom AS "Auteur",
            COUNT(DISTINCT work_id) AS "Nombre d'œuvres"
        FROM catalogue_auteurs
        GROUP BY auteur_cle, auteur_nom
        ORDER BY "Nombre d'œuvres" DESC, auteur_nom ASC
        LIMIT 10
    """).df()
    df_top10_auteurs.index = range(1, len(df_top10_auteurs) + 1)

    return {
        "nb_livres_total": nb_livres_total,
        "nb_notes_median": int(nb_notes_median),
        "nb_bien_notes": nb_bien_notes,
        "nb_cover_dispo": nb_cover_dispo,
        "taux_cover_pct": taux_cover_pct,
        "mediane_nb_lecteurs": int(mediane_nb_lecteurs),
        "nb_categories": nb_categories,
        "nbre_sujet_ou_resume": nbre_sujet_ou_resume,
        "pct_sujet_ou_resume": pct_sujet_ou_resume,
        "df_exploitabilite": df_exploitabilite,
        "nb_avec_auteur": nb_avec_auteur,
        "nb_auteurs_distincts": nb_auteurs_distincts,
        "oeuvres_moy_auteur": oeuvres_moy_auteur,
        "nb_auteur_commun": nb_auteur_commun,
        "df_top10_auteurs": df_top10_auteurs,
    }

def afficher_kpi_avec_pct(colonne, label, nb, pct):
    nb_fmt = f"{int(nb):,}".replace(",", " ")
    pct_fmt = f"{float(pct):.2f}".replace(".", ",")
    colonne.markdown(
        f"""
        <div style="margin-bottom:0.5rem;">
            <div style="font-size:0.875rem; margin-bottom:0.25rem;">{label}</div>
            <div style="font-size:1.75rem; font-weight:400; line-height:1.2;">
                {nb_fmt} <span style="font-size:0.9rem; opacity:0.75;">({pct_fmt} %)</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

def afficher_tableau_de_bord_catalogue(df):
    """Affiche les KPI et graphiques du catalogue dans Streamlit."""
    kpis = calculer_kpis_catalogue(df)

    st.markdown("#### 📊 Volume global et notes")
    c1, c2, c3 = st.columns(3)
    c1.metric("Livres au catalogue", f"{kpis['nb_livres_total']:,}".replace(",", " "))
    c2.metric(f"Note > 4 (+ de {kpis['nb_notes_median']} avis)", f"{kpis['nb_bien_notes']:,}".replace(",", " "))
    c3.metric("Médiane lecteurs / livre", f"{kpis['mediane_nb_lecteurs']}")

    # Graphique 1 : nuage de points croisant note moyenne et nb d'évaluation
    fig, ax = plt.subplots(figsize=(8, 4))
    sns.scatterplot(data=df, x="nb_notes", y="note_moyenne", ax=ax)
    ax.set(
        title="Les notes se situent autour de 4 et 4,5, tout nombre de notes confondus",
        xlabel="Nombre de notes",
        ylabel="Note moyenne (/5)",
    )
    plt.tight_layout()
    st.pyplot(fig)
    plt.close(fig)

    st.markdown("---")
    st.markdown("#### 📝 Disponibilité des informations textuelles, catégories et couvertures")
    c5, c6, c7 = st.columns(3)
    c5.metric("Livres avec catégories", f"{kpis['nb_categories']:,}".replace(",", " "))
    afficher_kpi_avec_pct(c6, "Livres avec sujet ou résumé", kpis["nbre_sujet_ou_resume"], kpis["pct_sujet_ou_resume"])
    afficher_kpi_avec_pct(c7, "Couvertures dispo", kpis["nb_cover_dispo"], kpis["taux_cover_pct"])

    # Graphique 2 : Barres horizontales exploitabilité
    ordre_groupes = ["Résumé et sujets", "Sujets uniquement", "Résumé uniquement", "Aucun des deux"]
    df_graph = (
        kpis["df_exploitabilite"]
        .set_index("groupes_kpi")
        .reindex(ordre_groupes, fill_value=0)
        .reset_index()
    )
    couleurs = ["#247BA0", "#70A9A1", "#A4C3B2", "#D97D54"]

    fig2, ax2 = plt.subplots(figsize=(10, 4.5))
    barres = ax2.barh(df_graph["groupes_kpi"], df_graph["nombre_livres"], color=couleurs, height=0.6)
    etiquettes = [
        f"{int(nb):,}".replace(",", " ") + f" livres ({taux:.2f} %)".replace(".", ",")
        for nb, taux in zip(df_graph["nombre_livres"], df_graph["pourcentage"])
    ]
    ax2.bar_label(barres, labels=etiquettes, padding=6, fontsize=9.5)
    ax2.set_title("Près de 99 % des livres disposent d'un résumé ou de sujets", fontsize=13, fontweight="bold", pad=15)
    ax2.set_xlabel("Nombre de livres", fontsize=10)
    ax2.set_ylabel("")
    ax2.invert_yaxis()
    ax2.set_xlim(0, kpis["nb_livres_total"] * 1.22)
    ax2.grid(axis="x", linestyle="--", alpha=0.2)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.spines["left"].set_visible(False)
    plt.tight_layout()
    st.pyplot(fig2)
    plt.close(fig2)

    st.markdown("---")
    st.markdown("#### ✍️ Analyse des auteurs")
    a1, a2, a3, a4 = st.columns(4)
    a1.metric("Livres avec auteur", f"{kpis['nb_avec_auteur']:,}".replace(",", " "))
    a2.metric("Auteurs distincts", f"{kpis['nb_auteurs_distincts']:,}".replace(",", " "))
    a3.metric("Œuvres moy. / auteur", f"{kpis['oeuvres_moy_auteur']}")
    a4.metric("Livres (auteur commun)", f"{kpis['nb_auteur_commun']:,}".replace(",", " "))

    st.markdown("**Top 10 des auteurs les plus présents dans le catalogue :**")
    st.dataframe(kpis["df_top10_auteurs"], use_container_width=True)
    
# --- EN-TÊTE GLOBAL (COMMUN À TOUTES LES PAGES) ---
st.markdown(
    """
    <div class="top-banner">
        <div class="logo-box">📖 CREUSE<br><span style="font-size:0.75rem;color:#B85D3B;">TA LECTURE</span></div>
        <div style="font-size:0.95rem;opacity:0.9;">Votre moteur de recommandation littéraire</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Barre de navigation & actions
col_nav1, col_nav2, col_nav3, col_nav4, col_nav5, col_nav6 = st.columns([1.2, 2.7, 1.2, 1.2, 1.3, 1.2])
with col_nav1:
    st.button(
        "🏠 Accueil",
        use_container_width=True,
        on_click=naviguer_sans_recherche,
        kwargs={
            "page_cible": "accueil" if st.session_state.utilisateur else "login",
            "reinitialiser_tout": True,
        },
    )

with col_nav2:
    recherche_rapide = st.text_input(
        "Recherche rapide",
        placeholder="🔍 Rechercher un titre dans le catalogue...",
        label_visibility="collapsed",
        key="barre_recherche_haut",
    )

with col_nav3:
    nb_liste = len(st.session_state.liste_lecture)
    if st.session_state.utilisateur:
        st.button(
            f"🔖 Liste ({nb_liste})",
            use_container_width=True,
            on_click=naviguer_sans_recherche,
            kwargs={"page_cible": "liste_lecture"},
        )
    else:
        if st.button(f"🔖 Liste ({nb_liste})", use_container_width=True):
            st.warning("Connectez-vous pour accéder à votre liste de lecture.")

with col_nav4:
    nb_fav = len(st.session_state.favoris)
    if st.session_state.utilisateur:
        st.button(
            f"♡ Favoris ({nb_fav})",
            use_container_width=True,
            on_click=naviguer_sans_recherche,
            kwargs={"page_cible": "favoris"},
        )
    else:
        if st.button(f"♡ Favoris ({nb_fav})", use_container_width=True):
            st.warning("Connectez-vous pour accéder à vos favoris.")

with col_nav5:
    nb_lus = len(st.session_state.deja_lus)
    if st.session_state.utilisateur:
        st.button(
            f"✅ Déjà lus ({nb_lus})",
            use_container_width=True,
            on_click=naviguer_sans_recherche,
            kwargs={"page_cible": "deja_lus"},
        )
    else:
        if st.button(f"✅ Déjà lus ({nb_lus})", use_container_width=True):
            st.warning("Connectez-vous pour accéder à vos livres déjà lus.")

with col_nav6:
    if st.session_state.utilisateur:
        icone_user = "🛡️" if st.session_state.role == "admin" else "👤"
        st.button(
            f"{icone_user} {st.session_state.utilisateur}",
            use_container_width=True,
            help="Cliquer pour se déconnecter",
            on_click=se_deconnecter,
        )
    else:
        st.button(
            "🔐 Login",
            use_container_width=True,
            on_click=naviguer_sans_recherche,
            kwargs={"page_cible": "login", "reinitialiser_tout": True},
        )

# Barre des 4 catégories (Polar, Science Fiction, Romance, BD)
genres = ["Polar", "Science Fiction", "Romance", "BD"]
st.markdown('<div class="sub-banner">', unsafe_allow_html=True)
cols_genres = st.columns(4)
for i, genre in enumerate(genres):
    with cols_genres[i]:
        if st.session_state.utilisateur:
            st.button(
                genre,
                key=f"btn_genre_{genre}",
                use_container_width=True,
                on_click=naviguer_sans_recherche,
                kwargs={"page_cible": "genre", "genre": genre},
            )
        else:
            if st.button(genre, key=f"btn_genre_{genre}", use_container_width=True):
                st.warning("Veuillez vous identifier d'abord.")
st.markdown("</div>", unsafe_allow_html=True)

# Si l'utilisateur tape dans la barre de recherche du haut
if recherche_rapide and st.session_state.utilisateur:
    if st.session_state.get("derniere_recherche_rapide") != recherche_rapide:
        st.session_state.derniere_recherche_rapide = recherche_rapide
        st.session_state.nb_affiches_recherche = 10

    res_rapide = rechercher_titre_V2(moteur, recherche_rapide, max_resultats=len(df_livres))

    col_res_titre, col_res_tri = st.columns([2, 2.2])
    with col_res_titre:
        st.subheader(f"Résultats pour « {recherche_rapide} » ({len(res_rapide)})")
    with col_res_tri:
        ordre_tri = st.radio(
            "Trier par :",
            ["Pertinence", "Mieux notés au pires", "Ordre alphabétique (A → Z)"],
            horizontal=True,
            key="tri_recherche_rapide",
        )

    if not res_rapide.empty:
        if ordre_tri == "Mieux notés au pires":
            res_rapide = res_rapide.sort_values(
                by=["note_moyenne", "nb_notes"],
                ascending=[False, False],
                na_position="last",
            )
        elif ordre_tri == "Ordre alphabétique (A → Z)":
            res_rapide = res_rapide.sort_values(
                by="titre",
                key=lambda col: col.fillna("").str.lower(),
                ascending=True,
            )

    limite_recherche = st.session_state.nb_affiches_recherche
    afficher_grille_livres(res_rapide.head(limite_recherche), prefixe_cle="quick_search")

    if len(res_rapide) > limite_recherche:
        _, col_suivants, _ = st.columns([1.5, 1, 1.5])
        with col_suivants:
            if st.button("Afficher les 10 suivants ↓", key="btn_plus_recherche", use_container_width=True):
                st.session_state.nb_affiches_recherche += 10
                st.rerun()

    st.divider()


# ==============================================================================
# ÉCRAN 1 : LOGIN & CRÉATION DE COMPTE
# ==============================================================================
if st.session_state.page == "login" or not st.session_state.utilisateur:
    _, col_centre, _ = st.columns([1, 1.4, 1])
    with col_centre:
        onglet_connexion, onglet_inscription = st.tabs(["🔐 Se connecter", "✨ Créer un compte"])

        with onglet_connexion:
            st.markdown("### Identifiez-vous")
            st.caption("Comptes de démonstration : **admin** (`admin123`) ou **utilisateur** (`lecture123`)")
            with st.form("formulaire_login"):
                nom_utilisateur = st.text_input("Nom d'utilisateur", placeholder="Ex : Camille")
                mot_de_passe = st.text_input("Mot de passe", type="password", placeholder="••••••••")
                valider = st.form_submit_button("Se connecter", use_container_width=True)

                if valider:
                    identifiant = nom_utilisateur.strip().lower()
                    donnees_users = charger_utilisateurs()
                    if identifiant in donnees_users and donnees_users[identifiant]["mot_de_passe"] == mot_de_passe:
                        profil = donnees_users[identifiant]
                        st.session_state.utilisateur = identifiant
                        st.session_state.role = profil.get("role", "utilisateur")
                        st.session_state.favoris = list(profil.get("favoris", []))
                        st.session_state.liste_lecture = list(profil.get("liste_lecture", []))
                        st.session_state.deja_lus = list(profil.get("deja_lus", []))
                        st.session_state.historique_pages = []

                        exclus_semaine = set(st.session_state.deja_lus) | set(st.session_state.liste_lecture)
                        if st.session_state.livre_semaine_id in exclus_semaine:
                            candidats = df_livres[
                                df_livres["note_moyenne"].notna()
                                & ~df_livres["work_id"].astype(str).isin(exclus_semaine)
                            ]
                            if not candidats.empty:
                                st.session_state.livre_semaine_id = str(candidats.sample(1).iloc[0]["work_id"])

                        aller_vers("accueil", enregistrer_historique=False)
                    else:
                        st.error("Nom d'utilisateur ou mot de passe incorrect.")

        with onglet_inscription:
            st.markdown("### Créer un compte")
            with st.form("formulaire_inscription"):
                nouveau_email = st.text_input("E-mail", placeholder="Ex : camille@exemple.fr")
                nouveau_nom = st.text_input("Quel est ton nom ? (sans espaces)", placeholder="Ex : camille")
                nouveau_mdp = st.text_input("Mot de passe (sans espaces)", type="password", placeholder="••••••••")
                creer = st.form_submit_button("Créer mon compte", use_container_width=True)

                if creer:
                    email_clean = nouveau_email.strip()
                    nom_clean = nouveau_nom.lower()
                    donnees_users = charger_utilisateurs()

                    if not email_clean or not nom_clean or not nouveau_mdp:
                        st.error("Veuillez remplir tous les champs (e-mail, nom et mot de passe).")
                    elif " " in nom_clean:
                        st.error("Le nom d'utilisateur ne doit pas contenir d'espaces.")
                    elif " " in nouveau_mdp:
                        st.error("Le mot de passe ne doit pas contenir d'espaces.")
                    elif "@" not in email_clean or "." not in email_clean or " " in email_clean:
                        st.error("Veuillez saisir une adresse e-mail valide.")
                    elif nom_clean in donnees_users:
                        st.error("Ce nom d'utilisateur est déjà pris.")
                    else:
                        donnees_users[nom_clean] = {
                            "email": email_clean,
                            "mot_de_passe": nouveau_mdp,
                            "role": "utilisateur",
                            "favoris": [],
                            "liste_lecture": [],
                            "deja_lus": [],
                        }
                        sauvegarder_utilisateurs(donnees_users)

                        st.session_state.utilisateur = nom_clean
                        st.session_state.role = "utilisateur"
                        st.session_state.favoris = []
                        st.session_state.liste_lecture = []
                        st.session_state.deja_lus = []
                        st.session_state.historique_pages = []
                        aller_vers("accueil", enregistrer_historique=False)


# ==============================================================================
# ÉCRAN 2 : ACCUEIL + RECOMMANDATION DE LA SEMAINE
# ==============================================================================
elif st.session_state.page == "accueil":
    badge_role = " (Administrateur 🛡️)" if st.session_state.role == "admin" else ""
    st.markdown(f"### Bonjour **{st.session_state.utilisateur}**{badge_role} !")

    # Panneau réservé à l'administrateur
    if st.session_state.role == "admin":
        with st.expander("🛡️ Espace Administrateur — Suivi des comptes et création d'utilisateur"):
            if "afficher_kpi_admin" not in st.session_state:
                st.session_state.afficher_kpi_admin = False

            label_bouton_kpi = (
                "🙈 Masquer les chiffres du catalogue"
                if st.session_state.afficher_kpi_admin
                else "📊 Afficher les chiffres du catalogue"
            )
            if st.button(label_bouton_kpi, key="btn_toggle_kpi_admin", use_container_width=True):
                st.session_state.afficher_kpi_admin = not st.session_state.afficher_kpi_admin
                st.rerun()

            if st.session_state.afficher_kpi_admin:
                afficher_tableau_de_bord_catalogue(df_livres) 

            st.markdown("---")

            donnees_users = charger_utilisateurs()
            lignes_stats = [
                {
                    "Utilisateur": u,
                    "E-mail": infos.get("email", ""),
                    "Rôle": infos.get("role", "utilisateur"),
                    "Favoris": len(infos.get("favoris", [])),
                    "Liste de lecture": len(infos.get("liste_lecture", [])),
                    "Déjà lus": len(infos.get("deja_lus", [])),
                }
                for u, infos in donnees_users.items()
            ]
            st.dataframe(pd.DataFrame(lignes_stats), use_container_width=True, hide_index=True)

            with st.form("creation_compte_admin"):
                st.markdown("**Créer un nouveau compte utilisateur :**")
                c1, c2, c3, c4 = st.columns([1.3, 1.5, 1.3, 1])
                admin_nom = st.text_input("Identifiant (sans espaces)", placeholder="ex: camille")
                admin_email = st.text_input("E-mail", placeholder="ex: camille@exemple.fr")
                admin_mdp = st.text_input("Mot de passe (sans espaces)", type="password")
                admin_role = st.selectbox("Rôle", ["utilisateur", "admin"])
                if st.form_submit_button("Ajouter le compte", use_container_width=True):
                    cle = admin_nom.lower()
                    if not cle or not admin_mdp or not admin_email.strip():
                        st.error("Renseignez tous les champs.")
                    elif " " in cle or " " in admin_mdp:
                        st.error("L'identifiant et le mot de passe ne doivent pas contenir d'espaces.")
                    elif cle in donnees_users:
                        st.warning("Ce nom d'utilisateur existe déjà.")
                    else:
                        donnees_users[cle] = {
                            "email": admin_email.strip(),
                            "mot_de_passe": admin_mdp,
                            "role": admin_role,
                            "favoris": [],
                            "liste_lecture": [],
                            "deja_lus": [],
                        }
                        sauvegarder_utilisateurs(donnees_users)
                        st.success(f"Compte « {cle} » créé et sauvegardé !")
                        st.rerun()
            
         

    _, col_search, _ = st.columns([0.8, 2.4, 0.8])
    with col_search:
        st.markdown("#### Saisissez un livre qui vous a plu :")
        titre_saisi = st.text_input(
            "Titre du livre",
            value=st.session_state.derniere_recherche_accueil,
            placeholder="Ex : Le Petit Prince, Dune, Harry Potter...",
            label_visibility="collapsed",
        )
        st.session_state.derniere_recherche_accueil = titre_saisi

        if titre_saisi.strip():
            correspondances = rechercher_titre_V2(moteur, titre_saisi, max_resultats=10)
            if correspondances.empty:
                st.warning(f"Aucun livre trouvé pour « {titre_saisi} ».")
            elif len(correspondances) == 1:
                if st.button("✨ Obtenir mes 5 recommandations", type="primary", use_container_width=True):
                    aller_vers("recommandations", livre_source_reco_id=correspondances.iloc[0]["work_id"])
            else:
                st.info("Plusieurs éditions ou titres correspondent, choisissez le vôtre :")
                options = {
                    f"{row['titre']} — {row['auteurs']} ({int(row['nb_notes'])} avis)": str(row["work_id"])
                    for _, row in correspondances.iterrows()
                }
                choix_label = st.selectbox("Livre exact :", list(options.keys()))
                if st.button("✨ Obtenir mes 5 recommandations", type="primary", use_container_width=True):
                    aller_vers("recommandations", livre_source_reco_id=options[choix_label])

    st.markdown("---")

    # Section basse : Notre Recommandation de la semaine (hors livres déjà lus ou en liste)
    livre_semaine = obtenir_livre(st.session_state.livre_semaine_id)
    if livre_semaine is not None:
        col_txt, col_img, col_info = st.columns([1.6, 1, 1.8], gap="large")
        with col_txt:
            st.markdown("### Notre Recommandation de la semaine ⭐")
            st.write("Une pépite sélectionnée au hasard dans notre bibliothèque pour inspirer votre prochaine lecture.")
            if st.button("🎲 Tirer un autre livre au hasard"):
                exclus_semaine = set(st.session_state.deja_lus) | set(st.session_state.liste_lecture)
                candidats = df_livres[
                    df_livres["note_moyenne"].notna()
                    & ~df_livres["work_id"].astype(str).isin(exclus_semaine)
                ]
                if not candidats.empty:
                    st.session_state.livre_semaine_id = str(candidats.sample(1).iloc[0]["work_id"])
                st.rerun()

        with col_img:
            afficher_couverture(livre_semaine, hauteur=240)

        with col_info:
            st.markdown(f"#### **{formater_titre(livre_semaine)}** *de {livre_semaine['auteurs']}*")
            st.markdown(f"**Note :** {formater_note(livre_semaine)}")
            resume = str(livre_semaine.get("resume", "")).strip()
            if resume and resume.lower() != "nan":
                st.write(resume[:220] + ("..." if len(resume) > 220 else ""))
            if st.button("Découvrir ce livre →", key="btn_detail_semaine"):
                aller_vers("detail", work_id=livre_semaine["work_id"])


# ==============================================================================
# ÉCRAN 3 : LES 5 RECOMMANDATIONS (2 MÊME AUTEUR + MÊME SUJET / BONNES NOTES)
# ==============================================================================
elif st.session_state.page == "recommandations":
    livre_source = obtenir_livre(st.session_state.livre_source_reco_id)
    if livre_source is None:
        aller_vers("accueil", enregistrer_historique=False)

    col_retour, col_titre = st.columns([1, 5])
    with col_retour:
        st.button("← Retour", on_click=revenir_en_arriere)
    with col_titre:
        st.markdown(f"### Voici nos recommandations pour *{livre_source['titre']}* :")

    with st.spinner("Calcul des meilleures recommandations..."):
        recos = generer_5_recommandations(livre_source)

    if recos.empty:
        st.warning("Aucune recommandation disponible (vous avez déjà lu ou ajouté tous les livres correspondants).")
    else:
        afficher_grille_livres(recos, prefixe_cle="reco")


# ==============================================================================
# ÉCRAN 4 : FICHE DÉTAIL D'UN LIVRE
# ==============================================================================
elif st.session_state.page == "detail":
    livre = obtenir_livre(st.session_state.livre_selectionne_id)
    if livre is None:
        aller_vers("accueil", enregistrer_historique=False)

    work_id = str(livre["work_id"])

    st.button("← Retour", on_click=revenir_en_arriere)

    col_titre, col_actions = st.columns([2.4, 1.6])
    with col_titre:
        st.markdown(f"## **{formater_titre(livre)}** *de {livre['auteurs']}*")
        st.markdown(f"**{formater_note(livre)}**")

    with col_actions:
        est_dans_liste = work_id in st.session_state.liste_lecture
        label_liste = "✓ Dans ma liste de lecture 🔖" if est_dans_liste else "Ajouter à ma liste de lecture 🔖"
        if st.button(label_liste, use_container_width=True):
            if est_dans_liste:
                st.session_state.liste_lecture.remove(work_id)
            else:
                st.session_state.liste_lecture.append(work_id)
            synchroniser_session_vers_fichier()
            st.rerun()

        est_favori = work_id in st.session_state.favoris
        label_fav = "❤️ Retirer des favoris" if est_favori else "♡ Ajouter aux favoris"
        if st.button(label_fav, use_container_width=True):
            if est_favori:
                st.session_state.favoris.remove(work_id)
            else:
                st.session_state.favoris.append(work_id)
            synchroniser_session_vers_fichier()
            st.rerun()

        est_deja_lu = work_id in st.session_state.deja_lus
        label_lu = "✅ Livre déjà lu (retirer)" if est_deja_lu else "📖 Ajouter aux livres déjà lus"
        if st.button(label_lu, use_container_width=True):
            if est_deja_lu:
                st.session_state.deja_lus.remove(work_id)
            else:
                st.session_state.deja_lus.append(work_id)
            synchroniser_session_vers_fichier()
            st.rerun()

    st.markdown("---")

    col_couv, col_resume = st.columns([1, 2.5], gap="large")
    with col_couv:
        afficher_couverture(livre, hauteur=320)
        if st.button("🔍 Recommander des livres similaires", use_container_width=True):
            aller_vers("recommandations", livre_source_reco_id=work_id)

    with col_resume:
        st.markdown("### Résumé")
        resume = str(livre.get("resume", "")).strip()
        if resume and resume.lower() != "nan":
            st.write(resume)
        else:
            st.info("Aucun résumé disponible dans la base pour cet ouvrage.")

        if str(livre.get("categories", "")).strip():
            st.caption(f"**Catégories :** {livre['categories']}")
        if str(livre.get("sujets", "")).strip():
            st.caption(f"**Sujets :** {livre['sujets']}")


# ==============================================================================
# ÉCRAN 5 : MES FAVORIS
# ==============================================================================
elif st.session_state.page == "favoris":
    st.markdown("### ♡ Mes favoris")
    df_fav = df_livres[df_livres["work_id"].isin(st.session_state.favoris)]
    afficher_grille_livres(df_fav, prefixe_cle="fav")


# ==============================================================================
# ÉCRAN 6 : MA LISTE DE LECTURE
# ==============================================================================
elif st.session_state.page == "liste_lecture":
    st.markdown("### 🔖 Ma liste de lecture")
    df_liste = df_livres[df_livres["work_id"].isin(st.session_state.liste_lecture)]
    afficher_grille_livres(df_liste, prefixe_cle="reading_list")


# ==============================================================================
# ÉCRAN 7 : MES LIVRES DÉJÀ LUS
# ==============================================================================
elif st.session_state.page == "deja_lus":
    st.markdown("### ✅ Mes livres déjà lus")
    df_lus = df_livres[df_livres["work_id"].isin(st.session_state.deja_lus)]
    afficher_grille_livres(df_lus, prefixe_cle="already_read")


# ==============================================================================
# ÉCRAN BONUS : FILTRE PAR GENRE DU BANDEAU TERRACOTTA
# ==============================================================================
elif st.session_state.page == "genre":
    genre = st.session_state.genre_actif or ""

    MOTS_CLES_GENRES = {
        "Polar": r"polar|policier|thriller|mystery|crime|detective|suspense|enquête|meurtre",
        "Science Fiction": r"science[\s\-]?fiction|sci[\s\-]?fi|anticipation|cyberpunk|space opera|dystopi",
        "Romance": r"romance|amour|love stor|sentimental|romantique",
        "BD": r"\bbd\b|bande dessinée|bandes dessinées|comic|graphic novel|manga",
    }
    motif = MOTS_CLES_GENRES.get(genre, genre)

    if st.session_state.get("dernier_genre_affiche") != genre:
        st.session_state.dernier_genre_affiche = genre
        st.session_state.nb_affiches_genre = 20

    masque_genre = (
        df_livres["categories"].fillna("").str.contains(motif, case=False, regex=True, na=False)
        | df_livres["sujets"].fillna("").str.contains(motif, case=False, regex=True, na=False)
    )
    livres_genre = df_livres[masque_genre].copy()

    col_titre_genre, col_tri_genre = st.columns([2, 2.2])
    with col_titre_genre:
        st.markdown(f"### Sélection : **{genre}** ({len(livres_genre)} livres disponibles)")
    with col_tri_genre:
        tri_genre = st.radio(
            "Trier par :",
            ["Mieux notés", "Note pondérée", "Ordre alphabétique (A → Z)"],
            horizontal=True,
            key="tri_selection_genre",
        )

    if not livres_genre.empty:
        if tri_genre == "Mieux notés":
            livres_genre = livres_genre.sort_values(
                by=["note_moyenne", "nb_notes"],
                ascending=[False, False],
                na_position="last",
            )
        elif tri_genre == "Note pondérée":
            livres_genre = livres_genre.sort_values(
                by=["note_ponderee", "nb_notes"],
                ascending=[False, False],
                na_position="last",
            )
        elif tri_genre == "Ordre alphabétique (A → Z)":
            livres_genre = livres_genre.sort_values(
                by="titre",
                key=lambda col: col.fillna("").str.lower(),
                ascending=True,
            )

    limite = st.session_state.nb_affiches_genre
    afficher_grille_livres(livres_genre.head(limite), prefixe_cle=f"genre_{genre}")

    if len(livres_genre) > limite:
        _, col_plus, _ = st.columns([1.5, 1, 1.5])
        with col_plus:
            if st.button("Afficher 20 livres de plus ↓", use_container_width=True):
                st.session_state.nb_affiches_genre += 20
                st.rerun()