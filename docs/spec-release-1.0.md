# NineReader 1.0 : spécification de la première release publique

> Rédigée le 25/12/2026. Décisions prises avec Félix (questions du 25/12) :
> rôles admin + lecteurs, profils + PIN sur la tablette, programme de session plutôt que service,
> GPL-3.0, français + anglais, builds GitHub Actions sur tag, version 1.0.0.

## 0. Objectif et périmètre

Livrer une version **installable par quelqu'un d'autre que Félix** :

- un installeur Windows (`NineReader-Setup-1.0.0.exe`) téléchargeable sur la release GitHub ;
- une app Android en APK (release GitHub, mise à jour depuis le serveur) et en AAB (Play Store) ;
- plusieurs utilisateurs sur le LAN, chacun avec sa progression, connexion par PIN ;
- un premier lancement guidé (bibliothèque, administrateur, matériel, Claude, tablettes) ;
- une documentation bilingue et un site vitrine sur GitHub Pages ;
- une licence libre (GPL-3.0) et un cadre clair : lecture de ses propres copies (copie privée).

**Hors périmètre 1.0** : accès depuis Internet, HTTPS, serveur macOS/Linux packagé (le code reste
portable, pas d'installeur), iOS, comptes avec mot de passe, contrôle parental.

## 1. Philosophie (à reprendre dans le README et le site)

1. **Un serveur chez soi, pour le réseau local uniquement.** Rien ne sort de la maison, aucun compte
   en ligne, aucune télémétrie. Le serveur n'est pas conçu pour être exposé sur Internet.
2. **Les clients se synchronisent quand ils sont sur le LAN.** À l'ouverture de l'app (ou en arrière-plan),
   la tablette récupère les nouveautés, envoie ses progressions et télécharge les albums choisis ;
   hors de la maison, on lit ce qui est téléchargé, la progression part au retour.
3. **La gestion des fichiers est faite par l'app.** Chaque album reçoit un identifiant stable (UUID dans
   l'archive), le serveur range, renomme, met à la corbeille, garde les originaux : on ne touche plus
   aux dossiers à la main.
4. **Deux façons de faire entrer un album** : l'ingest manuel (on remplit série / tome / titre), ou
   l'identification automatique par **Claude Code**, module complémentaire qui utilise l'abonnement
   Claude de l'utilisateur.
5. **Copie privée.** NineReader ne fournit, ne recherche et ne télécharge aucune œuvre. Il sert à lire
   ses propres exemplaires numérisés, dans le cadre de l'exception de copie privée.

## 2. Utilisateurs

### 2.1 Modèle

- Rôles : **admin** (tout : inbox, tri, édition, corbeille, réglages, utilisateurs, appareils, amélioration)
  et **lecteur** (parcourir, lire, télécharger, sa progression, « arrêter de lire », son PIN).
- PIN de 4 à 8 chiffres, obligatoire. Haché en PBKDF2-SHA256 (200 000 itérations, sel aléatoire).
- Anti-force brute : après 5 échecs sur un profil, blocage 1 min, puis doublé à chaque nouvel échec
  (max 15 min). Compteur remis à zéro après une connexion réussie.
- On ne peut ni supprimer ni rétrograder le dernier admin.

### 2.2 Base de données (schéma v2)

```
users(id INTEGER PK, name TEXT UNIQUE NOCASE, role TEXT, pin_hash TEXT, color TEXT,
      created REAL, last_login REAL, fails INTEGER, locked_until REAL)
sessions(token_hash TEXT PK, user_id INTEGER, device_token TEXT NULL, kind TEXT, created REAL, last_seen REAL)
user_progress(user_id, book_uuid, page, pages, finished, updated, device, rev, PK(user_id, book_uuid))
user_series(user_id, series_uuid, stopped REAL, PK(user_id, series_uuid))
```

Migration automatique au démarrage (avec **sauvegarde préalable** `data/backups/library-v1-<date>.db`) :
l'ancienne table `progress` et `series.stopped` sont conservées telles quelles ; quand le **premier admin**
est créé (assistant de premier lancement), elles lui sont attribuées. Une base neuve n'a rien à migrer.

### 2.3 Web

- Cookie de session `nr_session` (HttpOnly, SameSite=Lax), 180 jours glissants.
- `/login` : choix du profil (pastilles de couleur), puis PIN sur un pavé numérique.
- Menu du profil (en haut à droite) : changer de profil, changer mon PIN, se déconnecter.
- Les écrans et boutons d'admin (Inbox, Gestion, édition, couverture, amélioration, suppression) sont
  masqués pour les lecteurs **et** refusés côté serveur (403).
- Gestion → Utilisateurs : créer, renommer, couleur, rôle, réinitialiser le PIN, supprimer.

### 2.4 Android

- L'appairage reste au niveau de l'**appareil** (code d'appairage généré par un admin) : il prouve que
  la tablette est de confiance.
- Ensuite, **choix du profil + PIN** (`/api/v1/users`, `/api/v1/login`) : le serveur rend un jeton de
  session lié à l'appareil et au profil. Révoquer l'appareil révoque ses sessions.
- L'app retient le dernier profil ; le PIN n'est redemandé qu'au changement de profil.
- Progressions locales par profil (`userId` dans Room) ; les téléchargements sont partagés par la tablette.
- Une app 0.x (sans profil) reçoit `426 Upgrade Required` avec un message : la mise à jour se fait
  depuis le serveur (route publique `/api/v1/app/*` inchangée).

## 3. Premier lancement (assistant web `/setup`)

Tant qu'aucun admin n'existe, le serveur est en **mode installation** : toutes les routes renvoient vers
`/setup`, **accessible uniquement depuis le PC serveur** (127.0.0.1 / ::1), pour qu'un autre appareil du
LAN ne puisse pas créer l'admin à sa place. L'icône de la zone de notification ouvre `/setup`
automatiquement. Étapes :

1. **Langue** (français / anglais) : langue du serveur (libellés de tâches, messages).
2. **Bibliothèque** : choix du dossier (sélecteur existant), aperçu du contenu, création possible.
   Déjà configurée (mise à jour d'une installation existante) : pré-remplie.
3. **Administrateur** : nom + PIN (deux fois).
4. **Matériel** : processeur, mémoire, espace disque, carte graphique (`nvidia-smi`). Si une carte NVIDIA
   avec au moins 4 Go de mémoire vidéo est présente, l'assistant propose d'installer le module
   d'amélioration (≈ 4 Go à télécharger, installation en arrière-plan) ; sinon il explique pourquoi pas.
5. **Ingest** : manuel (toujours disponible) et, en option, identification par Claude Code (voir §5).
6. **Tablettes** : adresse du serveur sur le LAN + QR code, lien de téléchargement de l'APK servi par le
   serveur, génération d'un code d'appairage, état du pare-feu Windows.

## 4. Distribution

### 4.1 Serveur Windows

- **Installeur Inno Setup**, installation **par utilisateur, sans droits admin**, dans
  `%LOCALAPPDATA%\Programs\NineReader`.
- Contenu : un **Python embarqué complet** (python-build-standalone 3.12, avec `venv` et `pip`, qui sert
  aussi à créer l'environnement du module d'amélioration), les dépendances préinstallées, le code
  (`server`, `tri`, `enhance`, `tray`), l'interface web compilée, l'APK de la release.
  Pas de PyInstaller : le serveur lance des scripts Python (tri, module) qui ont besoin d'un vrai interpréteur.
- **Données hors du dossier programme** : `%LOCALAPPDATA%\NineReader\` (`config.json`, `data\`,
  environnement et modèles du module d'amélioration). Une mise à jour remplace le programme sans
  toucher aux données ; la désinstallation propose de supprimer les données (jamais la bibliothèque).
  Le dossier de développement (`C:\DEV\NineReader`) garde son fonctionnement actuel (`data\` dans le projet).
- Options de l'installeur : raccourci menu Démarrer (toujours), bureau (option), lancement avec Windows
  (coché), règle de pare-feu pour le réseau privé (cochée, une demande UAC à la fin), lancer NineReader.
- Lancement = l'icône de la zone de notification (`pythonw tray`), qui démarre et surveille le serveur.
- Pas de signature de code en 1.0 : Windows SmartScreen affichera un avertissement (documenté).

### 4.2 Service Windows ou programme ? (réponse à la question)

Décision : **programme de session + icône, démarrage avec Windows**. Un service tournerait sous un compte
système : il n'aurait pas la connexion Claude Code de l'utilisateur, ne pourrait pas ouvrir de fenêtre
de connexion, et compliquerait l'accès au GPU et aux disques réseau. L'architecture (serveur séparé de
l'icône) permettra d'ajouter un mode service plus tard si le besoin d'un serveur « sans session » apparaît.

### 4.3 Android

- Version unique dans `VERSION` à la racine (lue par le serveur, Gradle et l'installeur).
- `versionCode` = nombre de commits (CI : `fetch-depth: 0`).
- **sideload** → APK (release GitHub + servi par le serveur, mise à jour intégrée) ;
  **play** → AAB (pas d'auto-mise à jour, interdite par Google).
- Textes de l'app extraits dans `strings.xml` : anglais par défaut, `values-fr` en français.
- Fiche Play Store préparée au format fastlane (`fastlane/metadata/android/{fr-FR,en-US}`) : titre,
  descriptions, captures, icône 512, bannière 1024×500. Politique de confidentialité sur le site.

### 4.4 Builds (GitHub Actions)

- `ci.yml` (push / PR) : tests Python, build web, compilation Android.
- `release.yml` (tag `v*`) : APK + AAB signés → installeur Windows (avec l'APK) → release GitHub avec
  notes tirées de `CHANGELOG.md`.
- Secrets à créer par Félix (je ne touche jamais aux secrets) : `ANDROID_KEYSTORE_BASE64`,
  `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD`.
- `pages.yml` : publication du site (`site/`) sur GitHub Pages.

## 5. Ingest et module Claude Code

Réglages → **Ingest** :

- **Manuel** : toujours disponible (formulaire série / tome / titre déjà présent dans l'Inbox).
- **Identification par Claude Code** (module complémentaire) avec un état clair :
  1. *Non installé* → bouton « Installer Claude Code » : le serveur lance l'installeur **officiel**
     (`irm https://claude.ai/install.ps1 | iex`, sans droits admin) et suit sa progression.
  2. *Installé, non connecté* → bouton « Se connecter » : ouvre sur le PC serveur une fenêtre où
     l'utilisateur se connecte lui-même (`claude auth login`, navigateur). Depuis un autre appareil,
     l'interface explique la marche à suivre sur le PC serveur.
  3. *Connecté* (abonnement claude.ai) → « Tester » (petite requête réelle) et « Se déconnecter ».
  - État lu par `claude auth status` (JSON). Une clé API détectée est signalée et **jamais utilisée** :
    les appels se font sans `ANTHROPIC_API_KEY` / `ANTHROPIC_AUTH_TOKEN` / Bedrock / Vertex, jamais avec `--bare`.
- Sans le module, l'Inbox masque « Analyser avec Claude » et propose l'ingest manuel + un lien vers les réglages.

**Écart volontaire avec la réponse « jeton collé dans l'interface »** : les conditions d'utilisation de
Claude Code interdisent à une application tierce de collecter, stocker ou relayer les identifiants ou
jetons claude.ai de l'utilisateur, mais autorisent l'utilisateur à se connecter lui-même au programme
`claude` officiel avec son abonnement. NineReader ne stocke donc aucun jeton : il lance le `claude`
de l'utilisateur, et la (re)connexion se fait par `claude auth login` sur le PC serveur. Un utilisateur
qui préfère un jeton longue durée (`claude setup-token`) le définit lui-même dans ses variables
d'environnement Windows (documenté, pas géré par l'app).
Source : https://code.claude.com/docs/en/legal-and-compliance.md et .../authentication.md

## 6. Langues

- Web : dictionnaire `en` dont les clés sont les textes français (`t('Lire')`) ; langue = préférence du
  profil, sinon celle du navigateur ; repli en français.
- Serveur : libellés de tâches et messages d'erreur courants traduits selon la langue choisie au setup.
- Android : ressources `strings.xml` (`values` = anglais, `values-fr` = français).
- Icône de notification : selon la langue du serveur.
- Le prompt d'identification envoyé à Claude reste en français (il produit des métadonnées, pas d'interface).

## 7. Documentation, site, licence

- `README.md` en anglais (vitrine GitHub), `README.fr.md` en français, liens croisés en tête.
  Nouvelle section **Philosophie** (§1), installation par l'installeur, développement à part.
- **Site GitHub Pages** (`site/`, HTML/CSS/JS statiques, sans framework) : héros avec maquettes tablette +
  navigateur, fonctionnalités, comparateur avant/après glissable pour l'amélioration, philosophie,
  téléchargements (dernière release), FAQ, mentions copie privée, politique de confidentialité (Play Store).
  Bilingue FR / EN.
- **Licence GPL-3.0** (`LICENSE`), `THIRD_PARTY.md` (dont PyMuPDF sous AGPL-3.0, combinable avec la GPL-3.0
  selon sa section 13 ; modèles d'IA téléchargés par l'utilisateur à l'installation du module, non redistribués).
- Mention copie privée dans le README, le site, l'écran « À propos » de l'app et l'assistant.
- `CHANGELOG.md` avec l'entrée 1.0.0.

## 8. Qualité et sécurité

- Tests pytest pour : migration v1 → v2, PIN (hachage, blocage), sessions, droits admin/lecteur sur
  toutes les routes de gestion, progression par profil, synchro v1 par profil, mode installation.
- **Jamais de test sur la vraie bibliothèque** (`tests/conftest.py` impose `C:\Temp\nrtest`).
- Essai de bout en bout sur une installation propre : installeur → assistant → appairage → lecture.
- L'installation de Félix (`C:\DEV\NineReader`, `D:\COMICS`) n'est mise à jour qu'avec son accord ;
  la migration fait une sauvegarde de la base avant tout changement.

## 9. Ordre de réalisation

1. Socle : `VERSION`, chemins de données (installé / développement), licence.
2. Utilisateurs côté serveur + tests.
3. Web : connexion, profils, droits, gestion des utilisateurs, assistant `/setup`.
4. Module Claude Code dans les réglages.
5. Android : profils + PIN, extraction des textes, traduction.
6. i18n web + serveur.
7. Packaging Windows (Python embarqué, Inno Setup), essai d'installation propre.
8. GitHub Actions (CI, release, Pages).
9. README FR/EN, site, fiche Play Store, CHANGELOG.

Le travail se fait sur la branche locale `release-1.0` (worktree `C:\DEV\NineReader-release`) ; le serveur
en service n'est pas touché. **Push, tag et publication uniquement après accord de Félix.**

## 10. Ce que Félix devra faire

- Créer les 4 secrets Android dans GitHub, activer GitHub Pages (source : GitHub Actions).
- Play Store : compte Play Console, premier envoi manuel de l'AAB, questionnaires (classification,
  sécurité des données : aucune donnée collectée), fiche (textes et images fournis).
- Valider le push et le tag `v1.0.0`.
