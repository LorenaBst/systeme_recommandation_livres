# Creuse ta lecture — Système de recommandation de livres

## Contexte

Le réseau de médiathèques d'une communauté de communes rurale de la Creuse voit sa fréquentation baisser et veut proposer à ses usagers un service en ligne : on saisit un livre qu'on a aimé, l'outil propose d'autres lectures, avec leur couverture.

## L'outil 

Après une étude de marché, les préférences de lecture du public de la Creuse ont été déterminées et réparties en 4 catégories : polar, BD/comics, Science Fiction et romance. 

La table finale regroupe tous les livres disponibles en français, identifiés par un work_id unique.

L'utilisateur pourra saisir un livre qui lui a plu, l'outil lui en recommandera 5 en prenant en compte différents paramètres du livre saisi : auteur, sujets, notes, nombre d'avis. Le nombre de livres recommandés ayant le même auteur est limité à 2 pour favoriser la découverte d'autres auteurs. L'utilisateur aura également la possibilité de parcourir le catalogue selon les 4 catégories déterminées, ou d'ajouter un livre à sa liste de lecture ou à ses favoris. Afin d'offrir une expérience personnalisée, une authentification sera nécessaire. 

## Fonctionnalités

**Exploration et nettoyage :** Les tables initiales sont auteurs.csv, livres_auteurs.csv, livres_sujets.csv, livres.csv, notes.csv. Réalisation de jointure left sur livres et suppression de colonnes pour créer la table finale. 
**Moteur de recommandation :** Filtrage basé sur les auteurs / similarité cosinus sur les sujets / tri par note pondérée.
**Interface utilisateur :** application développée avec Streamlit 

## Structure du dépôt

├──`outil_recommandation_VF2.ipynb` : notebook Jupyter de référence présentant la préparation des données, la construction du moteur hybride V2 (TF-IDF / KNN, règles métier, pondération des notes, anti-doublon) et des exemples de tests.
├──`moteur.py` : module Python encapsulant la logique de recherche et de recommandation pour l'application, avec mise en cache des ressources (`@st.cache_resource`).
├──`app.py` : interface utilisateur de l'application (Streamlit) qui appelle les fonctions de `moteur.py`.
├──`livres_recommandation.csv` : jeu de données catalogue utilisé par le moteur de recommandation.
├──`kpi.ipynb` : notebook reprenant les KPI calculés
├──`KPI_livres_recommandation-v2.ipynb` : notebook synthétisantles KPI essentiels qui apparaissent dans l'espace utilisateur
├──`requirements.txt` : liste des dépendances Python nécessaires pour exécuter le projet.
├── `.gitignore ` : Fichiers et dossiers exclus du suivi Git
└── `README.md `  : Documentation du projet