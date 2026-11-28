# Tournois Ping 35

Application personnelle qui liste les tournois de tennis de table à venir en
**Ille-et-Vilaine (35)** : tournois homologués FFTT et tournois loisir.

- 📲 Installation sur le téléphone : voir **[GUIDE_INSTALLATION.md](GUIDE_INSTALLATION.md)**
- 🔧 Ajouter ou réparer une source de données : voir **[GUIDE_SOURCES.md](GUIDE_SOURCES.md)**

## Comment ça marche (architecture)

```
  Chaque jour à 6h (gratuit, chez GitHub)            Sur votre Samsung A22
 ┌─────────────────────────────────────────┐       ┌──────────────────────────┐
 │ GitHub Actions lance collector/collect.py│       │ Application « Ping 35 »  │
 │  1. lit le site du Comité 35             │       │ (PWA installée depuis    │
 │  2. lit le flux « Tournois » de la Ligue │ ───▶  │  Chrome)                 │
 │  3. garde le 35, enlève les doublons     │ JSON  │ - liste, filtres, favoris│
 │     et les tournois passés               │       │ - ajouts manuels (stockés│
 │  4. écrit docs/data/tournois.json        │       │   sur le téléphone)      │
 └─────────────────────────────────────────┘       │ - marche hors ligne      │
        GitHub Pages publie le dossier docs/  ───▶  └──────────────────────────┘
```

**Pourquoi une PWA (application web installable) plutôt qu'un APK ?**
- Rien à compiler, pas d'Android Studio, pas de signature d'APK.
- Installation en 3 touches depuis Chrome (« Ajouter à l'écran d'accueil »).
- Les mises à jour arrivent toutes seules : il suffit de modifier les fichiers sur GitHub.
- Hébergement gratuit (GitHub Pages) ; collecte gratuite (GitHub Actions).
- Limite : les notifications en arrière-plan dépendent de Chrome (voir le guide).

**Pourquoi Python sans bibliothèque ?** Le collecteur n'utilise que Python
standard : rien à installer, moins de choses qui peuvent casser.

## Sources de données (vérifiées le 28/11/2026)

Les sources sont lues dans cet ordre ; en cas de doublon, la première
fournit les informations et les suivantes complètent les champs vides.

| Source | Utilisée ? | Détail |
|---|---|---|
| Tennis2Table – [tennis2table.com](https://tennis2table.com/tournois-tennis-de-table-2) | ✅ | Flux JSON public de la carte des tournois (toute la France, on garde le 35), puis la fiche de chaque tournoi : tableaux par jour, heures, places, prix, liens d'inscription et de règlement. Les tournois « Ouvert à tous » sont classés Loisir. Le robots.txt autorise tous les robots sauf certains robots d'IA. |
| Comité d'Ille-et-Vilaine – [cdtt35.com](https://cdtt35.com/Competitions/Tournois.aspx) | ✅ | Page publique « Les tournois homologués d'Ille-et-Vilaine » (apporte le n° d'homologation). Le robots.txt n'interdit que la galerie photo. |
| Tournois TT – [tournois-tt.fr](https://tournois-tt.fr/rss.xml) | ✅ | Flux RSS public des tournois FFTT. Son `/api/` est interdit par le robots.txt, donc on ne l'utilise pas. Le 28/11/2026, ce flux contenait surtout des tournois passés. |
| Ligue de Bretagne – [lbretagnett.com](https://lbretagnett.com/category/tournois/) | ✅ | Flux officiel WordPress (API REST publique) de la catégorie « Tournois ». On garde les articles situés dans le 35. |
| Sites des clubs du 35 | ✅ | 32 clubs ont un site (liste officielle du Comité). Leur liste est dans `collector/clubs_35.json`, modifiable. On lit le flux RSS du club s'il existe, sinon sa page d'accueil, et seulement si le robots.txt l'autorise. On garde les annonces de tournois organisés par le club ; les « résultats » et les tournois internes sont écartés. 30 clubs sont actifs : Châteaugiron est exclu (son robots.txt l'interdit), Taillis aussi (Facebook). |
| Recherche de tournois FFTT (monclub.fftt.com) | ❌ | Nécessite une connexion SPID (identifiant de club). Non utilisable. |
| API officielle FFTT « SmartPing » | ❌ | Identifiants fournis par la FFTT aux développeurs, sur demande. Je n'ai pas pu vérifier qu'elle donne la liste des tournois. |
| HelloAsso | ❌ (pour l'instant) | Son API demande un compte et des clés. Peut être ajoutée plus tard (voir GUIDE_SOURCES.md). |
| Facebook, affiches | ✍️ | Bouton ＋ « Ajouter un tournoi » dans l'application. |

Le 28/11/2026, une seule de ces sources annonçait un tournoi à venir dans le
35 : Tennis2Table (Tournoi National Visual, Cesson-Sévigné, 2–3 janvier 2027).

## Contenu du dossier

```
collector/                 le collecteur (Python)
  collect.py               programme principal
  common.py                outils : dates, communes, doublons
  communes_35.json         les 332 communes du 35 (geo.api.gouv.fr)
  clubs_35.json            les sites web des clubs du 35 (modifiable)
  sources/                 une source = un fichier
  tests/                   tests automatiques
docs/                      l'application (publiée par GitHub Pages)
  index.html, style.css, app.js, sw.js, manifest.webmanifest, icons/
  data/tournois.json       les tournois (réécrit chaque jour)
.github/workflows/collecte.yml   la tâche quotidienne
```

## Tester sur l'ordinateur

```bash
python3 -m unittest discover collector/tests
python3 collector/collect.py
python3 -m http.server 8000 --directory docs
```
puis ouvrir http://localhost:8000 dans le navigateur.
