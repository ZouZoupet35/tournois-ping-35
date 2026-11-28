"""Source : Ligue de Bretagne de Tennis de Table (lbretagnett.com).

On lit le flux officiel WordPress (API REST publique) de la catégorie
« Tournois » (id 39) : https://lbretagnett.com/wp-json/wp/v2/posts?categories=39
Ce sont des articles en texte libre : on en extrait date, commune, liens…
au mieux, et on ne garde que ceux situés en Ille-et-Vilaine.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta

from common import (html_vers_texte, normaliser, telecharger, tournoi,
                    trouver_commune, trouver_dates, trouver_heure)

NOM = "Ligue de Bretagne (lbretagnett.com)"
API = ("https://lbretagnett.com/wp-json/wp/v2/posts?categories=39&per_page=50"
       "&_fields=date,link,title,content&after={apres}")

MOTS_FFTT = re.compile(r"homolog|national|regional|departemental|criterium", re.I)
SALLE_RE = re.compile(
    r"((?:salle|gymnase|complexe|halle|espace|palais des sports)[^\n.]{0,80}?"
    r"\b35\d{3}\s+[A-Za-zÀ-ÿ' \-]+)", re.I)
LIMITE_RE = re.compile(
    r"(?:avant le|jusqu.au|date limite[^\n.]{0,30}?:?|cl[oô]tur\w*[^\n.]{0,20}?le)\s+"
    r"((?:\w+\s+)?\d{1,2}(?:er)?\s+\w+(?:\s+20\d\d)?|\d{1,2}/\d{1,2}/20\d\d)", re.I)


def _phrases(texte: str):
    return [p.strip() for p in re.split(r"(?<=[.!?\n])\s+", texte) if p.strip()]


def analyser_article(article: dict) -> dict | None:
    titre = html_vers_texte(article["title"]["rendered"])
    contenu_html = article["content"]["rendered"]
    contenu = html_vers_texte(contenu_html)
    publie = datetime.fromisoformat(article["date"]).date()

    debut, fin = trouver_dates(titre, publie)
    if not debut:
        debut, fin = trouver_dates(contenu, publie)
    # Commune : d'abord le titre, puis le début de l'article
    ville, cp = trouver_commune(titre)
    if not ville:
        ville, cp = trouver_commune(contenu[:700])
    if not debut or not ville:
        return None

    liens = re.findall(r'href="([^"]+)"', contenu_html)
    pdfs = [l for l in liens if l.lower().endswith(".pdf")]
    inscr = [l for l in liens if re.search(r"helloasso|inscri|engag", l, re.I)]
    externes = [l for l in liens if "lbretagnett.com" not in l and l not in pdfs]

    salle = SALLE_RE.search(contenu)
    tableaux = " ".join(p for p in _phrases(contenu)
                        if re.search(r"tableau", p, re.I))[:400]
    prix = next((p for p in _phrases(contenu)
                 if re.search(r"\d\s?(€|euros?)", p, re.I)
                 and re.search(r"inscri|engag|tableau", p, re.I)
                 and not re.search(r"dotation|r[ée]compense", p, re.I)), "")
    limite = ""
    m = LIMITE_RE.search(contenu)
    if m:
        limite, _ = trouver_dates(m.group(1), publie)
    homol = re.search(r"homologation\s*n°?\s*:?\s*([\w/\-]+)", contenu, re.I)
    texte_complet = normaliser(titre + " " + contenu)

    return tournoi(
        nom=titre,
        type="fftt" if MOTS_FFTT.search(texte_complet) else "loisir",
        date_debut=debut, date_fin=fin,
        heure=trouver_heure(contenu),
        ville=ville["nom"], code_postal=cp,
        adresse=salle.group(1).strip() if salle else "",
        tableaux=tableaux, prix=prix[:200], date_limite=limite,
        homologation=homol.group(1) if homol else "",
        lien_inscription=(inscr or externes or [""])[0],
        lien_reglement=pdfs[0] if pdfs else "",
        lien_source=article["link"],
        description=contenu[:600],
        sources=[NOM],
    )


def recuperer() -> list[dict]:
    apres = (date.today() - timedelta(days=365)).isoformat() + "T00:00:00"
    articles = json.loads(telecharger(API.format(apres=apres)))
    if not isinstance(articles, list):
        raise ValueError("réponse inattendue de l'API WordPress")
    resultats = []
    for article in articles:
        try:
            t = analyser_article(article)
        except Exception as e:  # un article bizarre ne doit pas tout bloquer
            print(f"  ! article ignoré ({article.get('link')}) : {e}")
            continue
        if t:
            resultats.append(t)
    return resultats
