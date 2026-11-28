"""Liste des sources utilisées par le collecteur.

Pour ajouter une source : créer un fichier dans ce dossier qui définit
NOM (texte) et recuperer() -> liste de tournois, puis l'ajouter ci-dessous.
L'ordre compte : en cas de doublon, les informations de la première
source sont prioritaires (les suivantes complètent les champs vides).
"""
from . import cdtt35, clubs35, ligue_bretagne, tennis2table, tournois_tt

SOURCES = [
    tennis2table,     # le plus détaillé (tableaux, prix, liens)
    cdtt35,           # officiel : n° d'homologation
    tournois_tt,      # données FFTT (flux RSS)
    ligue_bretagne,
    clubs35,          # tournois loisirs annoncés par les clubs
]
