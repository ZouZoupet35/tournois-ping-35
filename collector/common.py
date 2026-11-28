"""Outils partagés par toutes les sources : format d'un tournoi, dates en
français, communes d'Ille-et-Vilaine, téléchargement et dédoublonnage.

Aucune bibliothèque externe : uniquement Python standard (3.10+).
"""
from __future__ import annotations

import hashlib
import html
import json
import math
import re
import time
import unicodedata
import urllib.parse
import urllib.request
import urllib.robotparser
from datetime import date
from pathlib import Path

ICI = Path(__file__).resolve().parent
USER_AGENT = "tournois-ping-35/1.0 (collecteur personnel, 1 passage par jour)"

# --------------------------------------------------------------------------
# Format d'un tournoi (tous les champs sont des chaînes, "" si inconnu)
# --------------------------------------------------------------------------
CHAMPS = {
    "id": "",
    "nom": "",
    "type": "fftt",            # "fftt" (homologué, points) ou "loisir"
    "date_debut": "",          # AAAA-MM-JJ
    "date_fin": "",            # AAAA-MM-JJ (= date_debut si un seul jour)
    "heure": "",               # ex. "9h00"
    "ville": "",
    "code_postal": "",
    "adresse": "",             # salle + adresse complète si connue
    "lat": None,
    "lon": None,
    "tableaux": "",            # catégories / tableaux
    "prix": "",                # droits d'engagement
    "date_limite": "",         # AAAA-MM-JJ, limite d'inscription
    "lien_inscription": "",
    "lien_source": "",         # page d'origine
    "lien_reglement": "",      # PDF du règlement
    "homologation": "",
    "description": "",
    "sources": [],
}


def tournoi(**valeurs) -> dict:
    t = {k: (list(v) if isinstance(v, list) else v) for k, v in CHAMPS.items()}
    for k, v in valeurs.items():
        if k in t and v not in (None, ""):
            t[k] = v
    if not t["date_fin"]:
        t["date_fin"] = t["date_debut"]
    return t


# --------------------------------------------------------------------------
# Texte
# --------------------------------------------------------------------------
def sans_accents(s: str) -> str:
    s = unicodedata.normalize("NFD", s)
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def normaliser(s: str) -> str:
    """'Saint-Malo' -> 'saint malo' (minuscules, sans accents ni tirets)."""
    s = sans_accents(s).lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return s.strip()


def html_vers_texte(fragment: str) -> str:
    fragment = re.sub(r"(?is)<(script|style).*?</\1>", " ", fragment)
    fragment = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</tr>|</h\d>", "\n", fragment)
    texte = html.unescape(re.sub(r"<[^>]+>", " ", fragment))
    texte = re.sub(r"[ \t\xa0]+", " ", texte)
    return re.sub(r"\n\s*\n+", "\n", texte).strip()


# --------------------------------------------------------------------------
# Dates en français
# --------------------------------------------------------------------------
MOIS = {
    "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6,
    "juillet": 7, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11,
    "decembre": 12,
}
_JOUR = r"(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)"
_MOIS_RE = "|".join(MOIS)
# "samedi 27 et dimanche 28 juin 2026", "13 & 14 mai 2026", "le 1er mars",
# "16-17 mai 2026", "du 3 au 4 janvier 2027"
DATE_RE = re.compile(
    rf"(?:{_JOUR}\s+)?(\d{{1,2}})(?:er)?"
    rf"(?:\s*(?:et|&|-|au|/)\s*(?:{_JOUR}\s+)?(\d{{1,2}})(?:er)?)?"
    rf"\s+({_MOIS_RE})(?:\s+(20\d\d))?\b"
)
DATE_NUM_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(20\d\d)\b")
HEURE_RE = re.compile(r"\b([0-2]?\d)\s?[hH]\s?([0-5]\d)?\b")


def _date_ok(a, m, j):
    try:
        return date(a, m, j)
    except ValueError:
        return None


def trouver_dates(texte: str, reference: date) -> tuple[str, str]:
    """Renvoie (date_debut, date_fin) au format ISO, ou ("", "").

    `reference` sert à deviner l'année quand elle n'est pas écrite :
    on prend la première occurrence de ce jour/mois après la référence
    (moins 2 mois de tolérance)."""
    t = texte.replace("&", " et ")
    t = re.sub(r"(\d)(?:er)?\s*-\s*(\d)", r"\1 au \2", t)
    t = normaliser(t)
    m = DATE_RE.search(t)
    if m:
        j1 = int(m.group(1))
        j2 = int(m.group(2)) if m.group(2) else j1
        mois = MOIS[m.group(3)]
        if m.group(4):
            annee = int(m.group(4))
        else:
            annee = reference.year
            essai = _date_ok(annee, mois, j1)
            if essai and (reference - essai).days > 60:
                annee += 1
        d1, d2 = _date_ok(annee, mois, j1), _date_ok(annee, mois, j2)
        if d1:
            if not d2 or d2 < d1:
                d2 = d1
            return d1.isoformat(), d2.isoformat()
    m = DATE_NUM_RE.search(texte)
    if m:
        d = _date_ok(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        if d:
            return d.isoformat(), d.isoformat()
    return "", ""


def trouver_heure(texte: str) -> str:
    m = HEURE_RE.search(texte)
    if not m or int(m.group(1)) > 23:
        return ""
    return f"{int(m.group(1))}h{m.group(2) or '00'}"


# --------------------------------------------------------------------------
# Communes d'Ille-et-Vilaine (liste officielle geo.api.gouv.fr)
# --------------------------------------------------------------------------
_COMMUNES = json.loads((ICI / "communes_35.json").read_text(encoding="utf-8"))
_PAR_NOM = {normaliser(c["nom"]): c for c in _COMMUNES}
_PAR_CP: dict[str, list] = {}
for _c in _COMMUNES:
    for _cp in _c["cp"]:
        _PAR_CP.setdefault(_cp, []).append(_c)
# Les noms les plus longs d'abord ("saint malo de phily" avant "saint malo")
_NOMS_TRIES = sorted(_PAR_NOM, key=len, reverse=True)
_NOMS_RE = re.compile(r"\b(" + "|".join(re.escape(n) for n in _NOMS_TRIES) + r")\b")
CP_RE = re.compile(r"\b(\d{5})\s+([A-Za-zÀ-ÿ' \-]+)")


def commune(nom: str) -> dict | None:
    return _PAR_NOM.get(normaliser(nom))


def trouver_commune(texte: str) -> tuple[dict | None, str]:
    """Cherche une commune du 35 dans un texte.

    Renvoie (commune, code_postal). Priorité aux adresses "35xxx Ville".
    Si le texte contient un code postal d'un autre département et aucun
    code 35, on considère que le tournoi est hors 35 -> (None, "")."""
    codes = CP_RE.findall(texte)
    for cp, nom in codes:
        if not cp.startswith("35"):
            continue
        n = normaliser(nom)
        for c in _PAR_CP.get(cp, []):
            if n.startswith(normaliser(c["nom"])):
                return c, cp
        if _PAR_CP.get(cp):
            return _PAR_CP[cp][0], cp
    if any(not cp.startswith("35") and cp[:2] in {"22", "29", "56", "44", "53", "50", "49"}
           for cp, _ in codes):
        return None, ""
    m = _NOMS_RE.search(normaliser(texte))
    if m:
        c = _PAR_NOM[m.group(1)]
        return c, (c["cp"][0] if c["cp"] else "")
    return None, ""


# --------------------------------------------------------------------------
# Réseau
# --------------------------------------------------------------------------
def telecharger(url: str, timeout: int = 30) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as rep:
        charset = rep.headers.get_content_charset() or "utf-8"
        return rep.read().decode(charset, errors="replace")


_ROBOTS: dict[str, urllib.robotparser.RobotFileParser | None] = {}


def autorise(url: str) -> bool:
    """Le robots.txt du site autorise-t-il notre collecteur à lire cette page ?"""
    p = urllib.parse.urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in _ROBOTS:
        rp = urllib.robotparser.RobotFileParser()
        try:
            rp.parse(telecharger(base + "/robots.txt", timeout=15).splitlines())
            _ROBOTS[base] = rp
        except Exception:
            _ROBOTS[base] = None          # pas de robots.txt : lecture autorisée
    rp = _ROBOTS[base]
    return rp is None or rp.can_fetch(USER_AGENT, url)


def telecharger_poliment(url: str, pause: float = 1.0, timeout: int = 30) -> str:
    """Vérifie le robots.txt, attend un peu (pour ne pas surcharger le site),
    puis télécharge. Lève PermissionError si le site refuse."""
    if not autorise(url):
        raise PermissionError(f"robots.txt interdit {url}")
    time.sleep(pause)
    return telecharger(url, timeout=timeout)


# --------------------------------------------------------------------------
# Identifiant stable et dédoublonnage
# --------------------------------------------------------------------------
def cle_doublon(t: dict) -> str:
    return f"{t['date_debut']}|{normaliser(t['ville'])}"


def calculer_id(t: dict) -> str:
    return hashlib.sha1(cle_doublon(t).encode()).hexdigest()[:12]


MOTS_VIDES = set("""tournoi tournois national nationale regional regionale departemental
    tennis table tt ping club de du des la le les et a au en b c edition eme er
    open annuel 1er 2eme 3eme 4eme 5eme 6eme 7eme 8eme 9eme 10eme fftt""".split())


def _mots(t: dict) -> set[str]:
    return {m for m in normaliser(t["nom"] + " " + t.get("description", "")[:80]).split()
            if len(m) > 2 and m not in MOTS_VIDES and not m.isdigit()}


def _km(a: dict, b: dict) -> float:
    ca, cb = commune(a["ville"]), commune(b["ville"])
    if not ca or not cb:
        return 999.0
    r = math.pi / 180
    x = (math.sin((cb["lat"] - ca["lat"]) * r / 2) ** 2 + math.cos(ca["lat"] * r)
         * math.cos(cb["lat"] * r) * math.sin((cb["lon"] - ca["lon"]) * r / 2) ** 2)
    return 12742 * math.asin(math.sqrt(x))


def meme_tournoi(a: dict, b: dict) -> bool:
    """Même date de début, et même commune — ou communes voisines (< 15 km)
    avec un mot du nom en commun (ex. « Fougères » / « Javené »)."""
    if a["date_debut"] != b["date_debut"]:
        return False
    if normaliser(a["ville"]) == normaliser(b["ville"]):
        return True
    return _km(a, b) < 15 and bool(_mots(a) & _mots(b))


def fusionner(tournois: list[dict]) -> list[dict]:
    """Regroupe les doublons. On garde la première valeur non vide de chaque
    champ (les sources sont passées dans l'ordre de priorité) et on cumule
    les sources."""
    resultat: list[dict] = []
    for t in tournois:
        base = next((r for r in resultat if meme_tournoi(r, t)), None)
        if base is None:
            resultat.append(dict(t, sources=list(t["sources"])))
            continue
        for champ, valeur in t.items():
            if champ == "sources":
                base["sources"] += [s for s in valeur if s not in base["sources"]]
            elif base.get(champ) in (None, "") and valeur not in (None, ""):
                base[champ] = valeur
    for t in resultat:
        t["id"] = calculer_id(t)
    return resultat
