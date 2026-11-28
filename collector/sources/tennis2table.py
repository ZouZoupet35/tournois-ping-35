"""Source : Tennis2Table (tennis2table.com/tournois-tennis-de-table-2).

1. Liste de tous les tournois à venir en France : flux JSON public utilisé
   par la carte du site (https://tennis2table.com/wp-json/t2ttsi/v1/tournaments).
   Il donne dates, adresse, coordonnées GPS et type (National B, Régional,
   Ouvert à tous…).
2. Pour chaque tournoi d'Ille-et-Vilaine, on lit sa fiche publique pour
   récupérer les liens d'inscription / règlement et le détail des tableaux.

robots.txt du site : « User-agent: * Allow: / » (seuls certains robots
d'IA sont exclus ; ce collecteur personnel n'en fait pas partie).
"""
from __future__ import annotations

import json
import re

from common import (html_vers_texte, telecharger_poliment, tournoi,
                    trouver_commune)

NOM = "Tennis2Table (tennis2table.com)"
API = "https://tennis2table.com/wp-json/t2ttsi/v1/tournaments"
CATEGORIES_FFTT = {"departemental", "regional", "national a", "national b", "international"}


def _norm(s: str) -> str:
    from common import normaliser
    return normaliser(s)


def analyser_fiche(page: str) -> dict:
    """Lit la fiche HTML d'un tournoi : liens et tableaux."""
    infos: dict = {}
    for libelle, cle in (("Inscription", "lien_inscription"), ("R[èe]glement", "lien_reglement")):
        m = re.search(rf'<a[^>]+href="(https?://[^"]+)"[^>]*>\s*{libelle}\s*</a>', page, re.I)
        if m:
            infos[cle] = m.group(1)

    lignes, prix, heures = [], [], []
    jour_actuel = ""
    morceaux = page.split('t2tFicheTournoi-card"')
    for avant, carte in zip(morceaux, morceaux[1:]):
        # Titre de journée placé avant la carte : « Les tableaux du samedi 2 janvier 2027 »
        jours = re.findall(r"tableaux du ((?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)[^<]{0,25})",
                           avant, re.I)
        if jours and jours[-1].strip() != jour_actuel:
            jour_actuel = jours[-1].strip()
            lignes.append(f"— {jour_actuel[0].upper()}{jour_actuel[1:]} —")
        carte = carte.split("</article>")[0]
        lettre = re.search(r'class="letter">([^<]+)<', carte)
        lettre = lettre.group(1).strip() if lettre and lettre.group(1).strip() not in ("S", "D") else ""
        heure = re.search(r'class="time">([^<]+)<', carte)
        titre = re.search(r'class="t2tFicheTournoi-title">(.*?)</', carte, re.S)
        badges = [html_vers_texte(b) for b in re.findall(r'class="t2tFicheTournoi-badge">(.*?)</span>', carte, re.S)]
        meta = html_vers_texte((re.search(r'class="t2tFicheTournoi-meta">(.*?)</div>\s*$', carte, re.S)
                                or re.search(r'class="t2tFicheTournoi-meta">(.*)', carte, re.S) or ["", ""])[1])
        tarif = re.search(r"(?:Tarif|Prix|Inscription)\s*:\s*([\d.,]+\s?€)", meta)
        tarif = tarif.group(1) if tarif else next((b for b in badges if re.fullmatch(r"[\d.,]+\s?€", b)), "")
        places = next((b for b in badges if "place" in b), "")
        if not titre:
            continue
        h = heure.group(1).strip() if heure else ""
        heures.append(h)
        details = ", ".join(x for x in (places, tarif) if x)
        debut = " · ".join(x for x in (lettre and f"Tableau {lettre}", h) if x)
        lignes.append(f"{debut} · {html_vers_texte(titre.group(1))}" + (f" ({details})" if details else ""))
        if tarif:
            prix.append(tarif.replace(" ", ""))
    if not lignes:
        lignes, prix, heures = _programme_texte(page)
    if lignes:
        infos["tableaux"] = "\n".join(lignes)
        infos["heure"] = heures[0] if heures else ""
    if prix:
        uniques = sorted(set(prix), key=lambda p: float(re.sub(r"[^\d.]", "", p.replace(",", ".")) or 0))
        infos["prix"] = (f"{uniques[0]} par tableau" if len(uniques) == 1
                         else f"de {uniques[0]} à {uniques[-1]} par tableau")
    return infos


_JOUR = r"(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)"


def _programme_texte(page: str):
    """Plan B pour les fiches écrites en texte libre :
         « Samedi 27 juin 2026 : 8 tableaux »  puis  « A 9h30 … Série : … Tarif : 8 € »"""
    i = page.find("t2ttsi-editor-zone")
    if i < 0:
        return [], [], []
    texte = html_vers_texte(page[i:i + 60000])
    lignes, prix, heures, courant = [], [], [], None

    def vider():
        if courant and courant.get("serie"):
            details = ", ".join(x for x in (courant.get("places"), courant.get("tarif")) if x)
            lignes.append(f"Tableau {courant['lettre']} · {courant['heure']} · {courant['serie']}"
                          + (f" ({details})" if details else ""))

    for ligne in (l.strip() for l in texte.split("\n")):
        if re.match(rf"{_JOUR}\s+\d{{1,2}}(?:er)?\s+\w+(?:\s+20\d\d)?\s*:", ligne, re.I):
            vider(); courant = None
            lignes.append(f"— {ligne.split(':')[0].strip()} —")
        elif m := re.match(r"([A-Z]{1,2})\s+(\d{1,2}h\d{0,2})\b", ligne):
            vider()
            courant = {"lettre": m.group(1), "heure": m.group(2)}
            heures.append(m.group(2))
        elif courant is not None and (m := re.match(r"S[ée]rie\s*:\s*(.+)", ligne)):
            serie, _, places = m.group(1).partition(",")
            courant["serie"], courant["places"] = serie.strip(), places.strip()
        elif courant is not None and (m := re.match(r"(?:Tarif|Prix|Engagement)\s*:\s*([\d.,]+\s?€)", ligne)):
            courant["tarif"] = m.group(1)
            prix.append(m.group(1).replace(" ", ""))
    vider()
    if not any(not l.startswith("—") for l in lignes):
        return [], [], []
    return lignes, prix, heures


def convertir(t: dict) -> dict | None:
    """Transforme une entrée du flux JSON en tournoi (ou None si hors 35)."""
    lieu = t.get("location") or ""
    if "(35)" not in (t.get("department") or "") and not re.search(r"\b35\d{3}\b", lieu):
        return None
    ville, cp = trouver_commune(lieu)
    if not ville:  # le classement par département du site n'est pas toujours juste
        return None
    categories = {_norm(c) for c in t.get("categories") or []}
    return tournoi(
        nom=html_vers_texte(t.get("title") or ""),
        type="fftt" if categories & CATEGORIES_FFTT else "loisir",
        date_debut=(t.get("date_start") or "")[:10],
        date_fin=(t.get("date_end") or "")[:10],
        ville=ville["nom"], code_postal=cp, adresse=lieu,
        lat=t.get("lat"), lon=t.get("lng"),
        lien_source=t.get("permalink") or "",
        description=" · ".join(x for x in (t.get("dates"), ", ".join(t.get("categories") or []),
                                           t.get("club") and f"Club : {t['club']}") if x),
        sources=[NOM],
    )


def recuperer() -> list[dict]:
    donnees = json.loads(telecharger_poliment(API, pause=0))
    if not isinstance(donnees, list):
        raise ValueError("réponse inattendue du flux JSON")
    resultats = []
    for brut in donnees:
        if brut.get("is_past") or brut.get("content_kind", "tournament") != "tournament":
            continue
        t = convertir(brut)
        if not t or not t["date_debut"]:
            continue
        if t["lien_source"]:
            try:
                t.update({k: v for k, v in analyser_fiche(telecharger_poliment(t["lien_source"])).items() if v})
            except Exception as e:  # la fiche est un bonus : on garde l'essentiel
                print(f"  ! fiche illisible ({t['lien_source']}) : {e}")
        resultats.append(t)
    return resultats
