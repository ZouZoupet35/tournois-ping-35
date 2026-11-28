# Ajouter, réparer ou modifier une source de données

Toutes les modifications peuvent se faire directement sur le site GitHub
(ouvrir le fichier → icône ✏️ → modifier → **Commit changes**), ou sur
l'ordinateur puis renvoyer le fichier.

---

## 1. Comment le collecteur est organisé

- `collector/sources/` : **un fichier par source**. Chaque fichier définit :
  - `NOM` : le nom affiché dans l'application, par exemple `"Comité 35 (cdtt35.com)"` ;
  - `recuperer()` : une fonction qui renvoie la liste des tournois trouvés.
- `collector/sources/__init__.py` : la liste des sources utilisées. Les
  premières sont prioritaires en cas de doublon.
- `collector/common.py` : les outils prêts à l'emploi :
  - `telecharger_poliment(url)` vérifie le robots.txt du site, attend une
    seconde, puis télécharge la page (à préférer) ;
  - `telecharger(url)` télécharge une page sans vérification ;
  - `trouver_dates(texte, date_reference)` lit les dates en français,
    par exemple « samedi 27 et dimanche 28 juin 2026 » ;
  - `trouver_commune(texte)` trouve une commune du 35 et son code postal ;
  - `tournoi(...)` crée un tournoi au bon format ;
  - `html_vers_texte(html)` enlève les balises HTML.

Le collecteur s'occupe ensuite tout seul de :
- retirer les tournois hors Ille-et-Vilaine (code postal ≠ 35xxx) ;
- retirer les tournois passés ;
- fusionner les doublons : même date de début, et même commune ou
  communes à moins de 15 km avec un mot du nom en commun ;
- garder les anciennes données d'une source si elle tombe en panne.

## 2. Ajouter, retirer ou corriger un club (le plus simple)

Les sites des clubs sont listés dans `collector/clubs_35.json`. Chaque club
ressemble à ceci :

```json
{
 "nom": "LA MEZIERE A.S. T.T.",
 "commune": "La Mézière",
 "site": "https://asttlameziere.fr",
 "flux": "https://asttlameziere.fr/rss/articles",
 "actif": true,
 "note": ""
}
```

- **Ajouter un club** : copiez un bloc, avec la virgule qui le sépare du
  suivant, et changez les valeurs.
  `commune` doit être écrite comme sur la liste officielle, avec les accents
  et les tirets (« Saint-Malo »).
- **Flux** : adresse du flux RSS du site. Laissez `""` si vous ne la
  connaissez pas : la page d'accueil sera lue à la place. Sur un site
  WordPress, le flux est souvent `https://site/feed/`. Sur Sportsregions ou
  Clubeo, cherchez l'icône RSS en bas de page.
- **Ignorer un club** : mettez `"actif": false`.
- Facebook interdit la lecture automatique : un club présent seulement sur
  Facebook ne peut pas être suivi. Utilisez le bouton ＋ de l'application.

Le collecteur vérifie toujours le robots.txt du site avant de le lire.

## 3. Ajouter une nouvelle source

Exemple : un site qui publie ses tournois sur une page.

1. Vérifiez que c'est autorisé : ouvrez `https://le-site.fr/robots.txt`.
   La page voulue ne doit pas être listée après `Disallow:`.
   Préférez toujours un flux officiel (RSS, API) quand il existe.
   Pour un site WordPress, essayez `https://site/wp-json/wp/v2/posts`.
2. Créez le fichier `collector/sources/mon_club.py` :

```python
"""Source : TT Mon Club (https://www.mon-club.fr/tournois)."""
import re
from datetime import date

from common import html_vers_texte, telecharger_poliment, tournoi, trouver_commune, trouver_dates

NOM = "TT Mon Club"
URL = "https://www.mon-club.fr/tournois"


def recuperer():
    page = telecharger_poliment(URL)
    texte = html_vers_texte(page)
    resultats = []
    # Exemple : un tournoi par paragraphe contenant le mot « tournoi »
    for paragraphe in texte.split("\n"):
        if "tournoi" not in paragraphe.lower():
            continue
        debut, fin = trouver_dates(paragraphe, date.today())
        ville, cp = trouver_commune(paragraphe)
        if not debut or not ville:
            continue
        resultats.append(tournoi(
            nom=paragraphe[:100],
            type="loisir",              # ou "fftt" s'il est homologué
            date_debut=debut, date_fin=fin,
            ville=ville["nom"], code_postal=cp,
            lien_source=URL,
            sources=[NOM],
        ))
    return resultats
```

3. Ajoutez-la dans `collector/sources/__init__.py` :

```python
from . import cdtt35, ligue_bretagne, mon_club

SOURCES = [
    cdtt35,
    ligue_bretagne,
    mon_club,
]
```

4. Testez-la sur l'ordinateur :

```bash
cd ~/Documents/"App Tournoi Tennis de table TEL"/tournois-ping-35
```
```bash
python3 collector/collect.py
```
   Le nombre de tournois trouvés pour chaque source s'affiche.

5. Envoyez les fichiers sur GitHub, puis lancez la collecte à la main :
   **Actions → Collecte des tournois → Run workflow**.

Astuce : vous pouvez demander à Claude d'écrire le fichier de la nouvelle
source en lui donnant l'adresse de la page.

## 4. Une source est en panne (⚠️ dans le menu de l'application)

1. Sur GitHub : **Actions** → dernière exécution → étape **Collecte**.
   Le message d'erreur s'affiche sous le nom de la source.
2. Causes fréquentes :
   - **Site temporairement hors service** : rien à faire, la collecte du
     lendemain réessaiera. Les anciennes données restent affichées.
   - **« format de page inattendu »** : le site a changé de présentation.
     Ouvrez la page dans un navigateur et regardez ce qui a changé. Adaptez
     ensuite le fichier de la source, ou demandez à Claude en lui donnant le
     fichier et l'adresse de la page.
   - **Adresse changée** : modifiez la ligne `URL = ...` (ou `API = ...`)
     dans le fichier de la source.
3. Pour désactiver une source, retirez-la de la liste `SOURCES` dans
   `collector/sources/__init__.py`.

## 5. Sources possibles pour plus tard

- **HelloAsso** : son API officielle (https://api.helloasso.com) permet de
  chercher des événements. Il faut créer un compte et obtenir des clés
  (client_id / client_secret). Ces clés se rangent dans GitHub, dans
  **Settings → Secrets and variables → Actions**, **jamais** dans le code.
  Ajoutez ensuite une source qui les lit avec `os.environ`.
- **API FFTT (SmartPing)** : identifiants délivrés par la FFTT sur demande,
  auprès de son service informatique. À n'envisager que si la FFTT confirme
  que la liste des tournois y est disponible.
- **UFOLEP 35 / FSGT 35** : s'ils publient un calendrier de tennis de table
  en ligne, même méthode qu'au point 3.

## 6. Modifier l’application (couleurs, textes…)

Les fichiers sont dans `docs/` : `index.html` (structure), `style.css`
(couleurs, tailles), `app.js` (fonctionnement).
⚠️ Après **chaque** modification de ces fichiers, ouvrez `docs/sw.js` et
augmentez le numéro de version :

```js
const VERSION = "v2";   // était "v1"
```

Sans cela, le téléphone continue d'afficher l'ancienne version enregistrée
pour le mode hors ligne. Fermez puis rouvrez l'application deux fois pour
voir la nouvelle version.

Les **données** (`docs/data/tournois.json`), elles, se mettent à jour toutes
seules, sans changer la version.

## 7. Changer l’heure de la collecte

Dans `.github/workflows/collecte.yml`, la ligne `- cron: "0 5 * * *"` veut
dire « tous les jours à 5h UTC », soit 6h en hiver et 7h en été à Paris.
Par exemple, `"0 5,17 * * *"` lance la collecte deux fois par jour.
