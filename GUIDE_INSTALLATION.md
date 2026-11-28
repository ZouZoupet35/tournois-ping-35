# Installer « Tournois Ping 35 » sur votre Samsung Galaxy A22

Durée : environ 20 minutes, une seule fois. Tout est gratuit.
Vous aurez besoin de votre ordinateur, de votre compte GitHub et de votre téléphone.

---

## Étape 1 – Créer le dépôt sur GitHub (ordinateur)

1. Connectez-vous sur https://github.com.
2. En haut à droite, cliquez sur **＋** puis **New repository**.
3. Remplissez :
   - **Repository name** : `tournois-ping-35`
   - Cochez **Public**. GitHub Pages est gratuit pour les dépôts publics.
     Les données publiées sont des tournois publics. Vos ajouts manuels et
     vos favoris restent sur votre téléphone, jamais sur GitHub.
   - Ne cochez rien d'autre.
4. Cliquez sur **Create repository**.

## Étape 2 – Envoyer les fichiers (ordinateur)

### Méthode A : glisser-déposer (la plus simple)

1. Sur la page du dépôt vide, cliquez sur le lien **uploading an existing file**.
2. Ouvrez le dossier `tournois-ping-35` dans votre gestionnaire de fichiers.
   ⚠️ Appuyez sur **Ctrl + H** pour afficher les fichiers cachés : le dossier
   `.github` doit apparaître.
3. Sélectionnez **tout le contenu** du dossier (Ctrl + A) : `.github`,
   `collector`, `docs`, `README.md`, etc.
   Glissez le tout dans la page GitHub.
4. Attendez la fin du chargement, puis cliquez sur **Commit changes**.
5. Vérifiez que la page du dépôt affiche bien `.github`, `collector`
   et `docs`.
   S'il manque `.github`, voir « Problèmes fréquents » en bas de ce guide.

### Méthode B : avec le terminal (si vous êtes à l'aise)

Remplacez `VOTRE-PSEUDO` par votre nom d'utilisateur GitHub :

```bash
cd ~/Documents/"App Tournoi Tennis de table TEL"/tournois-ping-35
```
```bash
git init -b main && git add . && git commit -m "Première version"
```
```bash
git remote add origin https://github.com/VOTRE-PSEUDO/tournois-ping-35.git && git push -u origin main
```

## Étape 3 – Publier l'application (GitHub Pages)

1. Dans le dépôt, cliquez sur **Settings** (onglet tout à droite).
2. Menu de gauche : **Pages**.
3. Sous **Build and deployment** :
   - **Source** : `Deploy from a branch`
   - **Branch** : `main` et dossier **`/docs`**, puis **Save**.
4. Patientez 1 à 2 minutes et rechargez la page : l'adresse de votre
   application s'affiche, du type
   **`https://VOTRE-PSEUDO.github.io/tournois-ping-35/`**.
   Notez-la.

## Étape 4 – Lancer la première collecte

1. Onglet **Actions** du dépôt. Si GitHub demande d'activer les workflows,
   cliquez sur le bouton vert pour accepter.
2. À gauche, cliquez sur **Collecte des tournois**.
3. À droite, cliquez sur **Run workflow**, puis à nouveau sur **Run workflow**.
4. Après environ 1 minute, une coche verte ✅ apparaît : c'est réussi.
   Ensuite, la collecte se fait **toute seule chaque matin à 6h**.

> Si vous voyez une croix rouge ❌ avec « Permission denied » : **Settings** →
> **Actions** → **General** → en bas, **Workflow permissions** → cochez
> **Read and write permissions** → **Save**. Puis relancez l'étape 4.

## Étape 5 – Installer l'application sur le Samsung A22

1. Sur le téléphone, ouvrez **Google Chrome**. Évitez Samsung Internet, qui
   gère moins bien les notifications.
2. Tapez l'adresse notée à l'étape 3.
3. Touchez le menu **⋮** en haut à droite, puis **Ajouter à l'écran d'accueil**
   → **Installer**.
4. L'icône **Ping 35** (raquette rouge sur fond bleu) apparaît sur l'écran
   d'accueil. Ouvrez l'application depuis cette icône dorénavant.

## Étape 6 – Réglages conseillés dans l'application

- Menu **⋮** → **Activer les notifications** → **Autoriser**.
- Pour que Samsung ne bloque pas les vérifications en arrière-plan :
  **Paramètres Android → Applications → Chrome → Batterie → Non restreinte**.

### Ce que font les notifications

| Situation | Ce qui se passe |
|---|---|
| Vous ouvrez l'application | Bandeau en haut si un nouveau tournoi est arrivé, ou si la date limite d'inscription d'un favori est dans 3 jours ou moins. Une notification Android est aussi envoyée (une seule fois par événement). |
| Application fermée | Chrome vérifie de temps en temps, environ une fois par jour au mieux, et envoie la notification. **C'est Chrome qui décide du rythme** : cela peut ne pas fonctionner si l'application est peu utilisée ou si l'économie de batterie est active. Les bandeaux à l'ouverture, eux, fonctionnent toujours. |

## Utilisation au quotidien

- **Actualiser** : tirez la liste vers le bas, ou touchez ⟳.
- **Filtres** : Tous / Homologués FFTT / Loisir / ★ Favoris, puis mois,
  ville, distance. La distance utilise votre position : Android vous la
  demandera la première fois.
- **Recherche** : tapez un nom, une ville ou un club.
- **Détail** : touchez un tournoi. Vous y trouverez les boutons Google Maps,
  inscription, règlement, source et agenda.
- **Ajouter un tournoi** (vu sur Facebook, sur une affiche…) : bouton **＋**
  en bas à droite. Seules les communes d'Ille-et-Vilaine sont acceptées.
- **Hors ligne** : l'application affiche les dernières données téléchargées.
- **Sauvegarde** : menu ⋮ → **Sauvegarder dans un fichier**, à faire de
  temps en temps. Vos ajouts manuels et vos favoris sont enregistrés
  **uniquement sur ce téléphone**. Si vous effacez les données de Chrome ou
  changez de téléphone, utilisez **Restaurer depuis un fichier**.
- **Thème** : menu ⋮ → Automatique / Clair / Sombre.

---

## Problèmes fréquents

**Le dossier `.github` n'a pas été envoyé (méthode A).**
Dans le dépôt : **Add file** → **Create new file**. Dans le nom, tapez
exactement `.github/workflows/collecte.yml`. Copiez-collez le contenu du
fichier `collecte.yml` de votre ordinateur, puis cliquez sur **Commit changes**.

**La liste est vide.**
C'est normal s'il n'y a aucun tournoi à venir publié. Le 28/11/2026, le
Comité et la Ligue n'avaient pas encore publié de tournoi pour la saison
2026/2027. Menu ⋮ → **Sources des données** pour voir si les sources répondent.

**L'adresse GitHub Pages affiche « 404 ».**
Attendez 2 minutes après l'étape 3. Vérifiez que vous avez bien choisi le
dossier `/docs` et pas `/ (root)`.

**J'ai modifié l'application mais le téléphone affiche l'ancienne version.**
Voir « Modifier l'application » dans GUIDE_SOURCES.md : il faut augmenter le
numéro de version dans `docs/sw.js`.

**La collecte a échoué (croix rouge, e-mail de GitHub).**
GitHub vous écrit seulement si **toutes** les sources sont en panne. Si une
seule source est en panne, l'application garde ses anciennes données et le
menu affiche ⚠️ à côté de la source. Voir GUIDE_SOURCES.md.
