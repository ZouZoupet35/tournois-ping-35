"""Collecteur de tournois de tennis de table en Ille-et-Vilaine (35).

Usage :  python collector/collect.py
Résultat : docs/data/tournois.json (lu par l'application).

Si une source est en panne ou a changé de format, on garde les tournois
qu'elle avait fournis la dernière fois : l'application ne perd rien.
"""
from __future__ import annotations

import json
import shutil
import sys
import traceback
from datetime import date, datetime, timezone
from pathlib import Path

from common import commune, fusionner
from sources import SOURCES

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "docs" / "data" / "tournois.json"


def charger_precedent() -> dict:
    try:
        return json.loads(SORTIE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {"tournois": [], "sources": []}


def main() -> int:
    aujourd_hui = date.today().isoformat()
    precedent = charger_precedent()
    tous, etats = [], []

    for source in SOURCES:
        print(f"→ {source.NOM}")
        try:
            trouves = source.recuperer()
            etats.append({"nom": source.NOM, "ok": True, "nb": len(trouves), "erreur": ""})
            print(f"  {len(trouves)} tournoi(s) trouvé(s) en Ille-et-Vilaine")
        except Exception as e:
            traceback.print_exc()
            trouves = [t for t in precedent.get("tournois", []) if source.NOM in t.get("sources", [])]
            etats.append({"nom": source.NOM, "ok": False, "nb": len(trouves),
                          "erreur": f"{type(e).__name__}: {e}"[:200]})
            print(f"  ÉCHEC – on garde les {len(trouves)} tournoi(s) de la dernière fois")
        tous.extend(trouves)

    tournois = []
    for t in fusionner(tous):
        if not t["code_postal"].startswith("35"):
            continue                      # hors Ille-et-Vilaine
        if (t["date_fin"] or t["date_debut"]) < aujourd_hui:
            continue                      # déjà passé
        c = commune(t["ville"])
        if c and t["lat"] is None:
            t["lat"], t["lon"] = c["lat"], c["lon"]
        tournois.append(t)
    tournois.sort(key=lambda t: (t["date_debut"], t["ville"]))

    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    # Liste des communes du 35, utilisée par le formulaire de l'application
    shutil.copyfile(Path(__file__).parent / "communes_35.json", SORTIE.parent / "communes_35.json")
    SORTIE.write_text(json.dumps({
        "maj": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sources": etats,
        "tournois": tournois,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"✔ {len(tournois)} tournoi(s) à venir écrits dans {SORTIE.relative_to(RACINE)}")
    # On ne fait échouer la tâche que si TOUTES les sources sont en panne.
    return 0 if any(e["ok"] for e in etats) else 1


if __name__ == "__main__":
    sys.exit(main())
