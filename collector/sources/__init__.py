"""Liste des sources utilisées par le collecteur.

Pour ajouter une source : créer un fichier dans ce dossier qui définit
NOM (texte) et recuperer() -> liste de tournois, puis l'ajouter ci-dessous.
L'ordre compte : en cas de doublon, les informations de la première
source sont prioritaires.
"""
from . import cdtt35, ligue_bretagne

SOURCES = [
    cdtt35,
    ligue_bretagne,
]
