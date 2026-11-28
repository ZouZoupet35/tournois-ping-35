"""Source : Tournois TT (tournois-tt.fr) — flux RSS public des tournois FFTT.

https://tournois-tt.fr/rss.xml (cité dans le sitemap du site).
Le robots.txt interdit /api/ : on n'utilise QUE le flux RSS.
Remarque (28/11/2026) : ce flux contient surtout des tournois passés ; la
source est gardée car elle ne coûte rien et servira s'il est mis à jour.
"""
from __future__ import annotations

import re

from common import html_vers_texte, telecharger_poliment, tournoi, trouver_commune

NOM = "Tournois TT (tournois-tt.fr)"
URL = "https://tournois-tt.fr/rss.xml"


def _balise(bloc: str, nom: str) -> str:
    m = re.search(rf"<{nom}[^>]*>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</{nom}>", bloc, re.S)
    return m.group(1).strip() if m else ""


def analyser(flux: str) -> list[dict]:
    if "<rss" not in flux[:2000]:
        raise ValueError("ce n'est pas un flux RSS")
    resultats = []
    for bloc in re.findall(r"<item>(.*?)</item>", flux, re.S):
        lieu = html_vers_texte(_balise(bloc, "ev:location"))
        if not re.search(r"\b35\d{3}\b", lieu):
            continue
        ville, cp = trouver_commune(lieu)
        if not ville:
            continue
        titre = html_vers_texte(_balise(bloc, "title"))
        niveau = html_vers_texte(_balise(bloc, "category"))
        pdf = re.search(r'<enclosure url="([^"]+)"', bloc)
        # (les coordonnées georss du flux ne sont pas dans un ordre fiable :
        #  le collecteur utilisera celles de la commune)
        resultats.append(tournoi(
            nom=re.sub(r"\s*\|\s*FFTT\s*$", "", titre),
            type="fftt",
            date_debut=_balise(bloc, "ev:startdate")[:10],
            date_fin=_balise(bloc, "ev:enddate")[:10],
            ville=ville["nom"], code_postal=cp, adresse=lieu.strip(" ,"),
            lien_reglement=pdf.group(1).replace(" ", "%20") if pdf else "",
            lien_source=_balise(bloc, "link"),
            description=" · ".join(x for x in (niveau and f"Tournoi {niveau}",
                                               html_vers_texte(_balise(bloc, "ev:organizer"))) if x),
            sources=[NOM],
        ))
    return resultats


def recuperer() -> list[dict]:
    return analyser(telecharger_poliment(URL, pause=0, timeout=60))
