"""Source : sites web des clubs d'Ille-et-Vilaine.

La liste des clubs est dans collector/clubs_35.json (modifiable à la main) :
  nom, commune, site, flux (adresse du flux RSS, si le site en a un),
  actif (false pour ignorer le club), note.
Elle a été construite à partir de la liste officielle du Comité 35
(https://cdtt35.com/Clubs35.aspx).

Pour chaque club actif, et seulement si son robots.txt l'autorise :
  - avec un flux RSS : on lit les articles dont le titre parle de tournoi ;
  - sans flux : on cherche sur la page d'accueil les phrases qui parlent
    d'un tournoi avec une date.
On ne garde que les tournois organisés dans le 35 (les articles du type
« nos joueurs au tournoi de Lorient » sont écartés).
"""
from __future__ import annotations

import html
import json
import re
from datetime import date
from email.utils import parsedate_to_datetime
from pathlib import Path

from common import (commune, html_vers_texte, normaliser, telecharger_poliment,
                    tournoi, trouver_commune, trouver_dates, trouver_heure)

NOM = "Sites des clubs du 35"
LISTE = Path(__file__).resolve().parent.parent / "clubs_35.json"

A_IGNORER = re.compile(r"r[ée]sultat|classement|bilan|interne|retour sur|photos", re.I)
ORGANISE = re.compile(
    r"organis|accueill|notre tournoi|son tournoi|au club|[àa] la salle|ouvert [àa] tous|"
    r"inscri|venez|rendez-vous|rdv|loisir|tous niveaux|non[- ]licenci|"
    r"convivial|caritati|solidaire|amical|t[ée]l[ée]thon|f[êe]te|soir[ée]e|vacances|[ée]t[ée]", re.I)
AILLEURS = re.compile(r"\b(?:au|aux) tournois? (?:de|d'|du)\s+[A-ZÉ]", re.U)
MOTS_FFTT = re.compile(r"homolog|national [ab]|\bnational\b|r[ée]gional|d[ée]partemental", re.I)


def _date_article(bloc: str) -> date:
    brut = re.search(r"<(?:pubDate|published|updated|dc:date)>(.*?)<", bloc)
    if brut:
        try:
            return parsedate_to_datetime(brut.group(1)).date()
        except Exception:
            try:
                return date.fromisoformat(brut.group(1)[:10])
            except Exception:
                pass
    return date.today()


def _html(bloc: str, *balises: str) -> str:
    """Contenu HTML brut des balises demandées (le HTML encodé est décodé)."""
    morceaux = []
    for b in balises:
        for m in re.findall(rf"<{b}\b[^>]*>(.*?)</{b}>", bloc, re.S):
            m = re.sub(r"<!\[CDATA\[|\]\]>", "", m)
            morceaux.append(html.unescape(m) if "&lt;" in m else m)
    return " ".join(morceaux)


def candidat(club: dict, titre: str, contenu_html: str, lien: str, reference: date) -> dict | None:
    """Décide si un article / paragraphe annonce un tournoi dans le 35."""
    texte = html_vers_texte(contenu_html)
    if not re.search(r"tournoi|\bopen\b", titre, re.I) or A_IGNORER.search(titre):
        return None
    debut, fin = trouver_dates(titre, reference)
    if not debut:
        debut, fin = trouver_dates(texte, reference)
    if not debut:
        return None
    ville, cp = trouver_commune(titre + "\n" + texte[:800])
    if not ville:
        # Pas de commune écrite : c'est celle du club… si le club organise.
        if AILLEURS.search(titre) or not ORGANISE.search(titre + " " + texte[:800]):
            return None
        ville = commune(club["commune"])
        if not ville:
            return None
        cp = ville["cp"][0] if ville["cp"] else ""
    liens = re.findall(r"https?://[^\s\"'<>)]+", contenu_html)
    inscription = next((l for l in liens if re.search(r"helloasso|inscri|form", l, re.I)), "")
    pdf = next((l for l in liens if l.lower().endswith(".pdf")), "")
    prix = re.search(r"[^.\n]{0,60}\d+(?:[,.]\d+)?\s?(?:€|euros?)[^.\n]{0,40}", texte, re.I)
    return tournoi(
        nom=titre if normaliser(club["nom"])[:6] in normaliser(titre) else f"{titre} – {club['nom']}",
        type="fftt" if MOTS_FFTT.search(titre + " " + texte[:600]) else "loisir",
        date_debut=debut, date_fin=fin,
        heure=trouver_heure(texte),
        ville=ville["nom"], code_postal=cp,
        prix=prix.group(0).strip() if prix and not re.search(r"dotation|vainqueur", prix.group(0), re.I) else "",
        lien_inscription=inscription, lien_reglement=pdf, lien_source=lien,
        description=texte[:500],
        sources=[f"Site du club {club['nom']}"],
    )


def depuis_flux(club: dict) -> list[dict]:
    flux = telecharger_poliment(club["flux"], pause=0.5)
    resultats = []
    for bloc in re.findall(r"<(?:item|entry)\b(.*?)</(?:item|entry)>", flux, re.S):
        premier_titre = re.search(r"<title\b[^>]*>(.*?)</title>", bloc, re.S)
        titre = html_vers_texte(html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", premier_titre.group(1)))
                                if premier_titre else "")
        lien = (re.search(r"<link>(.*?)</link>", bloc) or re.search(r'<link[^>]+href="([^"]+)"', bloc))
        contenu = _html(bloc, "content:encoded", "content", "description", "summary")
        t = candidat(club, titre, contenu, lien.group(1).strip() if lien else club["site"], _date_article(bloc))
        if t:
            resultats.append(t)
    return resultats


def depuis_accueil(club: dict) -> list[dict]:
    page = telecharger_poliment(club["site"], pause=0.5)
    page = re.sub(r"(?is)<(script|style|nav|header|footer)\b.*?</\1>", " ", page)
    resultats = []
    # On découpe en blocs (paragraphes, titres, éléments de liste) et on ne
    # garde que ceux qui parlent de tournoi.
    for bloc in re.split(r"(?i)</(?:p|li|h\d|div|article|section)>", page):
        texte = html_vers_texte(bloc)
        if len(texte) < 15 or len(texte) > 1500 or not re.search(r"tournoi", texte, re.I):
            continue
        t = candidat(club, texte.split("\n")[0][:120], bloc, club["site"], date.today())
        if t:
            resultats.append(t)
    return resultats


def recuperer() -> list[dict]:
    clubs = json.loads(LISTE.read_text(encoding="utf-8"))
    resultats, erreurs = [], 0
    for club in clubs:
        if not club.get("actif", True) or not club.get("site"):
            continue
        try:
            trouves = depuis_flux(club) if club.get("flux") else depuis_accueil(club)
        except Exception as e:  # un club en panne ne bloque pas les autres
            erreurs += 1
            print(f"  ! {club['nom']} : {type(e).__name__} {str(e)[:80]}")
            continue
        if trouves:
            print(f"  {club['nom']} : {len(trouves)} annonce(s)")
        resultats.extend(trouves)
    actifs = sum(1 for c in clubs if c.get("actif", True) and c.get("site"))
    if actifs and erreurs == actifs:
        raise RuntimeError("aucun site de club n'a répondu")
    return resultats
