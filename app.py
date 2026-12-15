import html
import random
import pandas as pd
import streamlit as st
from moteur import initialiser_moteur, rechercher_titre_V2, recommander_V2

# --- CONFIGURATION DE LA PAGE ---
st.set_page_config(
    page_title="Creuse ta lecture",
    page_icon="📖",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --- CSS PERSONNALISÉ (CHARTE GRAPHIQUE DES MAQUETTES) ---
st.markdown(
    """
    <style>
    /* Fond général crème et texte foncé */
    .stApp {
        background-color: #F8F7F4;
        color: #183153;
    }
    header[data-testid="stHeader"] {
        background: transparent;
    }
    .block-container {
        padding-top: 1rem;
        max-width: 1200px;
    }
    /* Libellés des champs (Nom d'utilisateur, Mot de passe, etc.) */
    label, .stTextInput label, .stSelectbox label, p {
        color: #183153 !important;
        font-weight: 600;
    }
    /* Champs de saisie et boîtes de recherche : texte et placeholder en blanc */
    div[data-baseweb="input"] > div,
    div[data-baseweb="base-input"] {
        background-color: #183153 !important;
        border: 1.5px solid #B85D3B !important;
        border-radius: 20px !important;
    }
    input,
    input[type="text"],
    input[type="password"] {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        caret-color: #FFFFFF !important;
    }
    input::placeholder {
        color: #D9E2EC !important;
        -webkit-text-fill-color: #D9E2EC !important;
        opacity: 1 !important;
    }
    /* Menu déroulant (choix d'édition) */
    div[data-baseweb="select"] > div {
        background-color: #183153 !important;
        color: #FFFFFF !important;
        border: 1.5px solid #B85D3B !important;
        border-radius: 20px !important;
    }
    div[data-baseweb="select"] span {
        color: #FFFFFF !important;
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
    .logo-box {
        background: #FFFFFF;
        color: #183153 !important;
        padding: 6px 14px;
        border-radius: 4px;
        font-weight: 800;
        font-size: 1.05rem;
        line-height: 1.1;
        border-left: 5px solid #B85D3B;
    }
    /* Bandeau terracotta */
    .sub-banner {
        background-color: #B85D3B;
        height: 10px;
        border-radius: 4px;
        margin: 8px 0 20px 0;
    }
    /* Tous les boutons (navigation, genres, formulaires) */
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
    div.stButton > button p, div[data-testid="stFormSubmitButton"] > button p {
        color: inherit !important;
    }
    /* Carte couverture de livre */
    .book-cover {
        background: linear-gradient(160deg, #0B0B45 0%, #161B6D 100%);
        color: #F5E6CC !important;
        border-radius: 6px;
        padding: 18px 14px;
        height: 230px;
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
if "page" not in st.session_state:
    st.session_state.page = "login"
if "favoris" not in st.session_state:
    st.session_state.favoris = []  # liste de work_id
if "liste_lecture" not in st.session_state:
    st.session_state.liste_lecture = []  # liste de work_id
if "livre_selectionne_id" not in st.session_state:
    st.session_state.livre_selectionne_id = None
if "livre_source_reco_id" not in st.session_state:
    st.session_state.livre_source_reco_id = None
if "genre_actif" not in st.session_state:
    st.session_state.genre_actif = None
if "livre_semaine_id" not in st.session_state:
    # Choix aléatoire fixe pendant la session (parmi les livres avec une note et un résumé)
    candidats_semaine = df_livres[df_livres["note_moyenne"].notna()]
    if candidats_semaine.empty:
        candidats_semaine = df_livres
    st.session_state.livre_semaine_id = str(candidats_semaine.sample(1).iloc[0]["work_id"])


# --- FONCTIONS UTILITAIRES D'INTERFACE ---
def aller_vers(page_cible, work_id=None):
    st.session_state.page = page_cible
    if work_id is not None:
        st.session_state.livre_selectionne_id = str(work_id)
    st.rerun()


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


def afficher_couverture(livre, hauteur=230):
    """Affiche l'image de couverture si une URL existe, sinon une couverture stylisée."""
    url_image = None
    for col in ["cover_url", "image_url", "couverture", "url_couverture"]:
        if col in livre and pd.notna(livre[col]) and str(livre[col]).startswith("http"):
            url_image = str(livre[col])
            break

    if url_image:
        st.image(url_image, use_container_width=True)
    else:
        titre_safe = html.escape(str(livre.get("titre", "Sans titre")))
        auteur_safe = html.escape(str(livre.get("auteurs", "Auteur inconnu")).split("|")[0].strip())
        st.markdown(
            f"""
            <div class="book-cover" style="height:{hauteur}px;">
                <div class="book-cover-author">{auteur_safe}</div>
                <div class="book-cover-star">☆ ✦ ☆</div>
                <div class="book-cover-title">{titre_safe}</div>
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
                st.markdown(f"**{livre['titre']}**")
                st.caption(f"*{livre['auteurs']}*")
                if st.button(
                    "Voir le livre",
                    key=f"{prefixe_cle}_{idx_ligne}_{idx_col}_{livre['work_id']}",
                    use_container_width=True,
                ):
                    aller_vers("detail", work_id=livre["work_id"])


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
col_nav1, col_nav2, col_nav3, col_nav4, col_nav5 = st.columns([1.4, 3.2, 1.2, 1.2, 1.2])
with col_nav1:
    if st.button("🏠 Accueil", use_container_width=True):
        if st.session_state.utilisateur:
            aller_vers("accueil")
        else:
            aller_vers("login")

with col_nav2:
    recherche_rapide = st.text_input(
        "Recherche rapide",
        placeholder="🔍 Rechercher un titre dans le catalogue...",
        label_visibility="collapsed",
        key="barre_recherche_haut",
    )

with col_nav3:
    nb_liste = len(st.session_state.liste_lecture)
    if st.button(f"🔖 Liste ({nb_liste})", use_container_width=True):
        if st.session_state.utilisateur:
            aller_vers("liste_lecture")
        else:
            st.warning("Connectez-vous pour accéder à votre liste de lecture.")

with col_nav4:
    nb_fav = len(st.session_state.favoris)
    if st.button(f"♡ Favoris ({nb_fav})", use_container_width=True):
        if st.session_state.utilisateur:
            aller_vers("favoris")
        else:
            st.warning("Connectez-vous pour accéder à vos favoris.")

with col_nav5:
    if st.session_state.utilisateur:
        if st.button(f"👤 {st.session_state.utilisateur}", use_container_width=True, help="Cliquer pour se déconnecter"):
            st.session_state.utilisateur = None
            aller_vers("login")
    else:
        if st.button("🔐 Login", use_container_width=True):
            aller_vers("login")

# Barre des 4 catégories (Polar, Science Fiction, Romance, BD)
genres = ["Polar", "Science Fiction", "Romance", "BD"]
st.markdown('<div class="sub-banner">', unsafe_allow_html=True)
cols_genres = st.columns(4)
for i, genre in enumerate(genres):
    with cols_genres[i]:
        if st.button(genre, key=f"btn_genre_{genre}", use_container_width=True):
            if st.session_state.utilisateur:
                st.session_state.genre_actif = genre
                aller_vers("genre")
            else:
                st.warning("Veuillez vous identifier d'abord.")
st.markdown("</div>", unsafe_allow_html=True)

# Si l'utilisateur tape dans la barre de recherche du haut
if recherche_rapide and st.session_state.utilisateur:
    st.subheader(f"Résultats rapides pour « {recherche_rapide} »")
    res_rapide = rechercher_titre_V2(moteur, recherche_rapide, max_resultats=5)
    afficher_grille_livres(res_rapide, prefixe_cle="quick_search")
    st.divider()


# ==============================================================================
# ÉCRAN 1 : LOGIN (Maquette 1)
# ==============================================================================
if st.session_state.page == "login" or not st.session_state.utilisateur:
    _, col_centre, _ = st.columns([1, 1.4, 1])
    with col_centre:
        st.markdown("### Identifiez-vous")
        with st.form("formulaire_login"):
            nom_utilisateur = st.text_input("Nom d'utilisateur", placeholder="Ex: Camille")
            mot_de_passe = st.text_input("Mot de passe", type="password", placeholder="••••••••")
            valider = st.form_submit_button("Se connecter", use_container_width=True)

            if valider:
                if nom_utilisateur.strip():
                    st.session_state.utilisateur = nom_utilisateur.strip()
                    aller_vers("accueil")
                else:
                    st.error("Veuillez saisir un nom d'utilisateur.")


# ==============================================================================
# ÉCRAN 2 : ACCUEIL + RECOMMANDATION DE LA SEMAINE (Maquette 2)
# ==============================================================================
elif st.session_state.page == "accueil":
    st.markdown(f"### Bonjour **{st.session_state.utilisateur}** !")

    _, col_search, _ = st.columns([0.8, 2.4, 0.8])
    with col_search:
        st.markdown("#### Saisissez un livre qui vous a plu :")
        titre_saisi = st.text_input(
            "Titre du livre",
            placeholder="Ex: Le Petit Prince, Dune, Harry Potter...",
            label_visibility="collapsed",
        )

        if titre_saisi.strip():
            correspondances = rechercher_titre_V2(moteur, titre_saisi, max_resultats=10)
            if correspondances.empty:
                st.warning(f"Aucun livre trouvé pour « {titre_saisi} ».")
            elif len(correspondances) == 1:
                if st.button("✨ Obtenir mes 5 recommandations", type="primary", use_container_width=True):
                    st.session_state.livre_source_reco_id = str(correspondances.iloc[0]["work_id"])
                    aller_vers("recommandations")
            else:
                st.info("Plusieurs éditions ou titres correspondent, choisissez le vôtre :")
                options = {
                    f"{row['titre']} — {row['auteurs']} ({int(row['nb_notes'])} avis)": str(row["work_id"])
                    for _, row in correspondances.iterrows()
                }
                choix_label = st.selectbox("Livre exact :", list(options.keys()))
                if st.button("✨ Obtenir mes 5 recommandations", type="primary", use_container_width=True):
                    st.session_state.livre_source_reco_id = options[choix_label]
                    aller_vers("recommandations")

    st.markdown("---")

    # Section basse : Notre Recommandation de la semaine (livre aléatoire)
    livre_semaine = obtenir_livre(st.session_state.livre_semaine_id)
    if livre_semaine is not None:
        col_txt, col_img, col_info = st.columns([1.6, 1, 1.8], gap="large")
        with col_txt:
            st.markdown("### Notre Recommandation de la semaine ⭐")
            st.write("Une pépite sélectionnée au hasard dans notre bibliothèque pour inspirer votre prochaine lecture.")
            if st.button("🎲 Tirer un autre livre au hasard"):
                candidats = df_livres[df_livres["note_moyenne"].notna()]
                st.session_state.livre_semaine_id = str(candidats.sample(1).iloc[0]["work_id"])
                st.rerun()

        with col_img:
            afficher_couverture(livre_semaine, hauteur=240)

        with col_info:
            st.markdown(f"#### **{livre_semaine['titre']}** *de {livre_semaine['auteurs']}*")
            st.markdown(f"**Note :** {formater_note(livre_semaine)}")
            resume = str(livre_semaine.get("resume", "")).strip()
            if resume and resume.lower() != "nan":
                st.write(resume[:220] + ("..." if len(resume) > 220 else ""))
            if st.button("Découvrir ce livre →", key="btn_detail_semaine"):
                aller_vers("detail", work_id=livre_semaine["work_id"])


# ==============================================================================
# ÉCRAN 3 : LES 5 RECOMMANDATIONS (Maquette 3)
# ==============================================================================
elif st.session_state.page == "recommandations":
    livre_source = obtenir_livre(st.session_state.livre_source_reco_id)
    if livre_source is None:
        aller_vers("accueil")

    col_retour, col_titre = st.columns([1, 5])
    with col_retour:
        if st.button("← Retour"):
            aller_vers("accueil")
    with col_titre:
        st.markdown(f"### Voici nos recommandations pour *{livre_source['titre']}* :")

    with st.spinner("Calcul des meilleures recommandations..."):
        recos = recommander_V2(moteur, livre_source["work_id"])

    if recos.empty:
        st.warning("Aucune recommandation suffisamment pertinente n'a été trouvée pour ce livre.")
    else:
        afficher_grille_livres(recos, prefixe_cle="reco")


# ==============================================================================
# ÉCRAN 4 : FICHE DÉTAIL D'UN LIVRE (Maquette 4)
# ==============================================================================
elif st.session_state.page == "detail":
    livre = obtenir_livre(st.session_state.livre_selectionne_id)
    if livre is None:
        aller_vers("accueil")

    work_id = str(livre["work_id"])

    if st.button("← Retour"):
        aller_vers("accueil")

    # En-tête de la fiche : Titre/Auteur à gauche, Boutons Liste & Favoris à droite
    col_titre, col_actions = st.columns([2.5, 1.5])
    with col_titre:
        st.markdown(f"## **{livre['titre']}** *de {livre['auteurs']}*")
        st.markdown(f"**{formater_note(livre)}**")

    with col_actions:
        est_dans_liste = work_id in st.session_state.liste_lecture
        label_liste = "✓ Dans ma liste de lecture 🔖" if est_dans_liste else "Ajouter à ma liste de lecture 🔖"
        if st.button(label_liste, use_container_width=True):
            if est_dans_liste:
                st.session_state.liste_lecture.remove(work_id)
            else:
                st.session_state.liste_lecture.append(work_id)
            st.rerun()

        est_favori = work_id in st.session_state.favoris
        label_fav = "❤️ Retirer des favoris" if est_favori else "♡ Ajouter aux favoris"
        if st.button(label_fav, use_container_width=True):
            if est_favori:
                st.session_state.favoris.remove(work_id)
            else:
                st.session_state.favoris.append(work_id)
            st.rerun()

    st.markdown("---")

    # Corps de la fiche : Couverture à gauche, Résumé à droite
    col_couv, col_resume = st.columns([1, 2.5], gap="large")
    with col_couv:
        afficher_couverture(livre, hauteur=320)
        if st.button("🔍 Recommander des livres similaires", use_container_width=True):
            st.session_state.livre_source_reco_id = work_id
            aller_vers("recommandations")

    with col_resume:
        st.markdown("### Résumé")
        resume = str(livre.get("resume", "")).strip()
        if resume and resume.lower() != "nan":
            st.write(resume)
        else:
            st.info("Aucun résumé disponible dans la base pour cet ouvrage.")

        # Affichage discret des sujets/catégories s'ils existent
        if str(livre.get("categories", "")).strip():
            st.caption(f"**Catégories :** {livre['categories']}")
        if str(livre.get("sujets", "")).strip():
            st.caption(f"**Sujets :** {livre['sujets']}")


# ==============================================================================
# ÉCRAN 5 : MES FAVORIS (Maquette 5)
# ==============================================================================
elif st.session_state.page == "favoris":
    st.markdown("### ♡ Mes favoris")
    df_fav = df_livres[df_livres["work_id"].isin(st.session_state.favoris)]
    afficher_grille_livres(df_fav, prefixe_cle="fav")


# ==============================================================================
# ÉCRAN 6 : MA LISTE DE LECTURE (Maquette 6)
# ==============================================================================
elif st.session_state.page == "liste_lecture":
    st.markdown("### 🔖 Ma liste de lecture")
    df_liste = df_livres[df_livres["work_id"].isin(st.session_state.liste_lecture)]
    afficher_grille_livres(df_liste, prefixe_cle="reading_list")


# ==============================================================================
# ÉCRAN BONUS : FILTRE PAR GENRE DU BANDEAU TERRACOTTA
# ==============================================================================
elif st.session_state.page == "genre":
    genre = st.session_state.genre_actif or ""
    st.markdown(f"### Sélection : **{genre}**")
    masque_genre = (
        df_livres["categories"].fillna("").str.contains(genre, case=False, na=False)
        | df_livres["sujets"].fillna("").str.contains(genre, case=False, na=False)
    )
    top_genre = (
        df_livres[masque_genre]
        .sort_values(by=["note_ponderee", "nb_notes"], ascending=False)
        .head(10)
    )
    afficher_grille_livres(top_genre, prefixe_cle=f"genre_{genre}")