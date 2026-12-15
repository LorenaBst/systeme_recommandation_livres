from pathlib import Path
from collections import Counter
import re
import unicodedata

import numpy as np
import pandas as pd
import streamlit as st
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.neighbors import NearestNeighbors

# Paramètres figés après les essais V2
CHEMIN_DONNEES = Path(__file__).parent / "donnees_livres" / "livres_recommandation.csv"
SEUIL_SUJET_GENERIQUE = 0.10
SEUIL_PONDERATION_NOTES = 6
POIDS_CATEGORIE_V2 = 0.0
POIDS_NOTE_V2 = 0.1
MAX_MEME_AUTEUR_V2 = 2
NB_RECOMMANDATIONS_V2 = 5
NB_VOISINS_CANDIDATS_V2 = 100

PARAMETRES_TFIDF = dict(
    lowercase=True,
    strip_accents="unicode",
    min_df=2,
    max_df=0.85,
    ngram_range=(1, 2),
    max_features=20000,
)


def normaliser_titre(texte):
    if pd.isna(texte):
        return ""
    texte = str(texte).lower().strip()
    texte = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode("utf-8")
    texte = re.sub(r"[^a-z0-9\s]", " ", texte)
    return re.sub(r"\s+", " ", texte).strip()


def _decouper_liste(val):
    if pd.isna(val) or not str(val).strip():
        return set()
    # Gère les séparateurs courants ('|', ',', ';')
    elements = re.split(r"\s*[|,;]\s*", str(val).strip())
    return {e.strip().lower() for e in elements if e.strip()}


@st.cache_resource(show_spinner="Chargement du catalogue et entraînement du moteur...")
def initialiser_moteur():
    """Charge les données et entraîne les modèles TF-IDF / KNN une seule fois."""
    df = pd.read_csv(CHEMIN_DONNEES)
    df["work_id"] = df["work_id"].astype(str)
    df = df.drop_duplicates(subset=["work_id"]).reset_index(drop=True)

    # Colonnes de secours si absentes du CSV
    for col in ["titre", "auteurs", "categories", "sujets", "resume"]:
        if col not in df.columns:
            df[col] = ""

    df["titre_normalise"] = df["titre"].apply(normaliser_titre)
    df["auteurs_set"] = df["auteurs"].apply(_decouper_liste)
    df["categories_set"] = df["categories"].apply(_decouper_liste)
    df["sujets_set"] = df["sujets"].apply(_decouper_liste)

    # Filtrage des sujets trop génériques
    compteur_sujets = Counter(s for s_set in df["sujets_set"] for s in s_set)
    seuil_max = len(df) * SEUIL_SUJET_GENERIQUE
    sujets_generiques = {s for s, c in compteur_sujets.items() if c > seuil_max}
    df["sujets_pertinents_set"] = df["sujets_set"].apply(lambda s: s - sujets_generiques)

    # Notes pondérées (formule bayésienne)
    df["note_moyenne"] = pd.to_numeric(df.get("note_moyenne", np.nan), errors="coerce")
    df["nb_notes"] = pd.to_numeric(df.get("nb_notes", 0), errors="coerce").fillna(0)
    moyenne_globale = float(df["note_moyenne"].dropna().mean()) if df["note_moyenne"].notna().any() else 4.0

    df["note_ponderee"] = (
        (df["nb_notes"] * df["note_moyenne"].fillna(moyenne_globale) + SEUIL_PONDERATION_NOTES * moyenne_globale)
        / (df["nb_notes"] + SEUIL_PONDERATION_NOTES)
    )

    df["cle_oeuvre_V2"] = df["titre_normalise"] + "__" + df["auteurs"].fillna("").str.lower()
    df["sujets_texte"] = df["sujets"].fillna("").astype(str)
    df["texte_tfidf"] = (
        df["titre"].fillna("") + " " + df["sujets"].fillna("") + " " + df["resume"].fillna("")
    ).str.strip()

    # Vectorisation TF-IDF & KNN
    vectoriseur_tfidf = TfidfVectorizer(**PARAMETRES_TFIDF)
    matrice_tfidf = vectoriseur_tfidf.fit_transform(df["texte_tfidf"])
    modele_knn = NearestNeighbors(n_neighbors=31, metric="cosine", algorithm="brute").fit(matrice_tfidf)

    vectoriseur_sujets = TfidfVectorizer(**PARAMETRES_TFIDF)
    matrice_tfidf_sujets = vectoriseur_sujets.fit_transform(df["sujets_texte"])
    modele_knn_sujets = NearestNeighbors(n_neighbors=31, metric="cosine", algorithm="brute").fit(matrice_tfidf_sujets)

    return {
        "df": df,
        "moyenne_globale": moyenne_globale,
        "matrice_tfidf": matrice_tfidf,
        "modele_knn": modele_knn,
        "matrice_tfidf_sujets": matrice_tfidf_sujets,
        "modele_knn_sujets": modele_knn_sujets,
    }


def _position_livre_V2(moteur, work_id):
    df = moteur["df"]
    positions = np.flatnonzero(df["work_id"].eq(str(work_id)).to_numpy())
    if len(positions) == 0:
        raise ValueError(f"work_id introuvable : {work_id}")
    return int(positions[0])


def _matrice_et_modele_V2(moteur, position):
    if moteur["matrice_tfidf_sujets"][position].nnz > 0:
        return moteur["matrice_tfidf_sujets"], moteur["modele_knn_sujets"], "sujets"
    if moteur["matrice_tfidf"][position].nnz > 0:
        return moteur["matrice_tfidf"], moteur["modele_knn"], "sujets_et_resume"
    return None, None, "aucun_texte"


def rechercher_voisins_V2(moteur, work_id, nb_resultats=10):
    df = moteur["df"]
    position = _position_livre_V2(moteur, work_id)
    matrice, modele, origine = _matrice_et_modele_V2(moteur, position)
    colonnes = [
        "work_id", "titre", "auteurs", "similarite_texte", "source_knn",
        "note_moyenne", "nb_notes", "note_ponderee"
    ]
    if matrice is None or nb_resultats < 1:
        return pd.DataFrame(columns=colonnes)

    n = min(len(df), int(nb_resultats) + 1)
    _, positions = modele.kneighbors(matrice[position], n_neighbors=n)
    indices = [int(i) for i in positions[0] if int(i) != position][:nb_resultats]
    resultats = df.iloc[indices][
        ["work_id", "titre", "auteurs", "note_moyenne", "nb_notes", "note_ponderee"]
    ].copy()
    resultats["similarite_texte"] = cosine_similarity(matrice[position], matrice[indices]).ravel()
    resultats["source_knn"] = origine
    return resultats[colonnes].reset_index(drop=True)


def calculer_score_metier_V2(livre_depart, livre_candidat):
    auteurs_communs = livre_depart["auteurs_set"] & livre_candidat["auteurs_set"]
    categories_communes = livre_depart["categories_set"] & livre_candidat["categories_set"]
    sujets_communs = livre_depart["sujets_pertinents_set"] & livre_candidat["sujets_pertinents_set"]
    return {
        "score_metier": 2 * bool(auteurs_communs) + bool(categories_communes) + bool(sujets_communs),
        "auteur_commun": bool(auteurs_communs),
        "categorie_commune": bool(categories_communes),
        "sujet_commun": bool(sujets_communs),
        "sujets_communs": sorted(sujets_communs),
    }


def construire_candidats_V2(moteur, work_id, nb_voisins=NB_VOISINS_CANDIDATS_V2):
    df = moteur["df"]
    position = _position_livre_V2(moteur, work_id)
    depart = df.iloc[position]
    voisins = rechercher_voisins_V2(moteur, work_id, nb_voisins)
    ids_knn = set(voisins["work_id"].astype(str))

    mask_metier = df.apply(
        lambda candidat: bool(
            (depart["auteurs_set"] & candidat["auteurs_set"])
            or (depart["categories_set"] & candidat["categories_set"])
            or (depart["sujets_pertinents_set"] & candidat["sujets_pertinents_set"])
        ),
        axis=1,
    )
    mask_knn = df["work_id"].isin(ids_knn)
    candidats = df[(mask_metier | mask_knn) & df["work_id"].ne(str(work_id))].copy()
    candidats["origine_knn"] = mask_knn.loc[candidats.index].to_numpy()
    candidats["origine_metier"] = mask_metier.loc[candidats.index].to_numpy()
    return candidats


def calculer_scores_hybrides_V2(moteur, work_id, nb_voisins=NB_VOISINS_CANDIDATS_V2):
    position = _position_livre_V2(moteur, work_id)
    depart = moteur["df"].iloc[position]
    candidats = construire_candidats_V2(moteur, work_id, nb_voisins=nb_voisins)
    if candidats.empty:
        return candidats

    scores_metier = candidats.apply(
        lambda candidat: calculer_score_metier_V2(depart, candidat), axis=1
    ).apply(pd.Series)
    candidats = pd.concat([candidats, scores_metier], axis=1)

    matrice, _, origine = _matrice_et_modele_V2(moteur, position)
    if matrice is not None:
        indices_candidats = candidats.index.to_numpy(dtype=int)
        candidats["similarite_texte"] = cosine_similarity(
            matrice[position], matrice[indices_candidats]
        ).ravel()
    else:
        candidats["similarite_texte"] = 0.0

    candidats["source_knn"] = origine
    candidats["score_texte"] = 2 * candidats["similarite_texte"]
    candidats["score_hybride"] = candidats["score_metier"] + candidats["score_texte"]
    return candidats.sort_values(
        by=["score_hybride", "note_ponderee", "nb_notes"],
        ascending=[False, False, False],
        na_position="last",
    ).reset_index(drop=True)


def recommander_V2(
    moteur,
    work_id,
    nb_recommandations=NB_RECOMMANDATIONS_V2,
    max_meme_auteur=MAX_MEME_AUTEUR_V2,
    poids_note=POIDS_NOTE_V2,
):
    df = moteur["df"]
    moyenne_globale = moteur["moyenne_globale"]
    position = _position_livre_V2(moteur, work_id)
    livre_depart = df.iloc[position]
    classement = calculer_scores_hybrides_V2(moteur, work_id).copy()
    if classement.empty:
        return classement

    classement["score_pertinence"] = (
        classement["score_hybride"]
        - classement["categorie_commune"].astype(int)
        + POIDS_CATEGORIE_V2 * classement["categorie_commune"].astype(int)
    )
    classement = classement.loc[classement["score_pertinence"] > 0].copy()
    if classement.empty:
        return classement

    notes_calcul = classement["note_ponderee"].fillna(moyenne_globale)
    classement["bonus_note"] = np.clip(poids_note * (notes_calcul - moyenne_globale), -0.20, 0.20)
    classement["score_final"] = classement["score_pertinence"] + classement["bonus_note"]
    classement = classement.sort_values(
        by=["score_final", "score_pertinence", "nb_notes"],
        ascending=[False, False, False],
        na_position="last",
    )

    recommandations = []
    cles_selectionnees = {livre_depart["cle_oeuvre_V2"]}
    compteur_meme_auteur = 0

    for _, livre in classement.iterrows():
        if livre["cle_oeuvre_V2"] in cles_selectionnees:
            continue
        meme_titre = livre["titre_normalise"] == livre_depart["titre_normalise"]
        meme_auteur = bool(livre["auteurs_set"] & livre_depart["auteurs_set"])
        if meme_titre and meme_auteur:
            continue
        if livre["auteur_commun"] and compteur_meme_auteur >= max_meme_auteur:
            continue
        if any(
            livre["titre_normalise"] == deja["titre_normalise"]
            and bool(livre["auteurs_set"] & deja["auteurs_set"])
            for deja in recommandations
        ):
            continue
        recommandations.append(livre)
        cles_selectionnees.add(livre["cle_oeuvre_V2"])
        if livre["auteur_commun"]:
            compteur_meme_auteur += 1
        if len(recommandations) >= nb_recommandations:
            break

    if not recommandations:
        return classement.iloc[0:0].copy()
    return pd.DataFrame(recommandations).reset_index(drop=True)


def rechercher_titre_V2(moteur, titre_saisi, max_resultats=15):
    df = moteur["df"]
    recherche = normaliser_titre(titre_saisi)
    if not recherche:
        return pd.DataFrame(columns=["work_id", "titre", "auteurs", "nb_notes"])
    masque = df["titre_normalise"].str.contains(recherche, regex=False, na=False)
    resultats = df.loc[masque].copy()
    resultats["titre_exact"] = resultats["titre_normalise"].eq(recherche)
    resultats = resultats.sort_values(by=["titre_exact", "nb_notes", "titre"], ascending=[False, False, True])
    return resultats.head(max_resultats).reset_index(drop=True)