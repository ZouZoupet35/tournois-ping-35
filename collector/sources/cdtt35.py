"""Source : Comité d'Ille-et-Vilaine de Tennis de Table (cdtt35.com).

Page publique « Les tournois homologués d'Ille-et-Vilaine » :
https://cdtt35.com/Competitions/Tournois.aspx
(robots.txt du site : seule la galerie photo est interdite.)

Chaque tournoi y est un tableau HTML :
  <td class="titre">CLUB (n° club) (homologation n°:XXXX/AAAA-B)</td>
  Type: / Date: / Lieu: / Juge-Arbitre: / <infoinscription> / Site WEB:
"""
from __future__ import annotations

import re
from datetime import date
from urllib.parse import urljoin

from common import html_vers_texte, telecharger, tournoi, trouver_commune, trouver_dates

NOM = "Comité 35 (cdtt35.com)"
URL = "https://cdtt35.com/Competitions/Tournois.aspx"


def _champ(bloc: str, libelle: str) -> str:
    m = re.search(
        rf'class="titrebold">\s*{libelle}\s*:?\s*</td>\s*<td[^>]*>(.*?)</td>',
        bloc, re.S | re.I)
    return html_vers_texte(m.group(1)) if m else ""


def analyser(page: str, aujourd_hui: date | None = None) -> list[dict]:
    aujourd_hui = aujourd_hui or date.today()
    morceaux = re.split(r'<td[^>]*class="titre"[^>]*>', page)
    if len(morceaux) < 2:
        if "tournois homologu" in page.lower():
            return []          # page normale mais aucun tournoi publié
        raise ValueError("format de page inattendu (structure introuvable)")

    # La saison est écrite dans le titre ("Saison 2025/2026") : utile pour
    # deviner l'année si une date n'en contient pas.
    saison = re.search(r"Saison\s+(20\d\d)", page)
    reference = date(int(saison.group(1)), 8, 1) if saison else aujourd_hui

    resultats = []
    for bloc in morceaux[1:]:
        titre = html_vers_texte(bloc.split("</td>", 1)[0])
        club = re.sub(r"\s*\(.*", "", titre).strip()
        homol = re.search(r"homologation\s*n°\s*:?\s*([\w/\-]+)", titre, re.I)
        type_txt = _champ(bloc, "Type")
        debut, fin = trouver_dates(_champ(bloc, "Date"), reference)
        lieu = _champ(bloc, "Lieu")
        ville, cp = trouver_commune(lieu)
        if not debut or not ville:
            continue
        info = re.search(r"<infoinscription[^>]*>(.*?)</infoinscription>", bloc, re.S)
        site = re.search(r'Site WEB.*?href="([^"]+)"', bloc, re.S | re.I)
        affiche = re.search(r'href="([^"]+\.(?:pdf|png|jpe?g))"', bloc, re.I)
        resultats.append(tournoi(
            nom=f"Tournoi {type_txt} – {club}".replace("  ", " ").strip(" –"),
            type="fftt",
            date_debut=debut, date_fin=fin,
            ville=ville["nom"], code_postal=cp, adresse=lieu,
            tableaux=html_vers_texte(info.group(1)) if info else "",
            homologation=homol.group(1) if homol else "",
            lien_inscription=site.group(1) if site else "",
            lien_reglement=urljoin(URL, affiche.group(1)) if affiche else "",
            lien_source=URL,
            description=f"Type : {type_txt}. Juge-arbitre : {_champ(bloc, 'Juge-Arbitre')}",
            sources=[NOM],
        ))
    return resultats


def recuperer() -> list[dict]:
    return analyser(telecharger(URL))
