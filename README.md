<p align="center">
  <img src="assets/logo/ninereader-logo.png" alt="NineReader" width="150">
</p>

<h1 align="center">NineReader</h1>

<p align="center">
  <strong>Le 9ᵉ art, chez toi.</strong><br>
  Un serveur de bibliothèque BD personnel qui trie, range et améliore tes albums,<br>
  et une application Android pour les lire sur tablette, en ligne ou hors ligne.
</p>

<p align="center">
  <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white">
  <img alt="SvelteKit" src="https://img.shields.io/badge/SvelteKit-Svelte%205-FF3E00?logo=svelte&logoColor=white">
  <img alt="Kotlin" src="https://img.shields.io/badge/Kotlin-Jetpack%20Compose-7F52FF?logo=kotlin&logoColor=white">
  <img alt="Claude Code" src="https://img.shields.io/badge/Tri-Claude%20Code-D97757?logo=anthropic&logoColor=white">
  <img alt="CUDA" src="https://img.shields.io/badge/Am%C3%A9lioration-CUDA-76B900?logo=nvidia&logoColor=white">
</p>

<p align="center">
  <img src="docs/captures/web-accueil.jpg" alt="Accueil de l'interface web" width="900">
</p>

---

## En bref

Tu déposes des fichiers en vrac (CBZ, CBR, PDF, ZIP, RAR, 7Z, dossiers d'images) dans une **inbox**. NineReader les identifie avec Claude, récupère les métadonnées, les convertit en CBZ propres et les range dans ta bibliothèque. Tu les lis ensuite depuis le navigateur ou la tablette.

| | |
|---|---|
| 🗂️ **Tri automatique** | Identification par Claude, conversion en CBZ avec `ComicInfo.xml`, rangement `Série\Série - T01 - Titre.cbz` |
| 📚 **Bibliothèque web** | Accueil, séries, fiches album, recherche, édition des métadonnées, lecteur intégré |
| 📱 **App Android** | Lecture en ligne ou hors ligne, progression synchronisée, zoom net, doubles pages, mode webtoon |
| ✨ **Amélioration des scans** | Agrandissement par IA sur GPU NVIDIA, avec un avant/après sur quelques planches avant de traiter l'album |
| 🛡️ **Rien ne se perd** | Corbeille 30 jours, originaux conservés, historique complet, identifiant unique par album |

## Côté serveur : l'interface web

Le serveur (Windows, port 8420) est le seul à toucher aux fichiers. Son interface web sert à la fois à lire et à administrer.

<table>
  <tr>
    <td width="50%"><img src="docs/captures/web-bibliotheque.jpg" alt="Bibliothèque"><br><sub><b>Bibliothèque</b> : toutes les séries, filtres par genre, tri par nom, date ou année.</sub></td>
    <td width="50%"><img src="docs/captures/web-serie.jpg" alt="Fiche série"><br><sub><b>Fiche série</b> : résumé, auteurs, albums dans l'ordre, reprise de lecture.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/captures/web-album.jpg" alt="Fiche album"><br><sub><b>Fiche album</b> : métadonnées complètes, tâches en cours avec progression et temps restant.</sub></td>
    <td><img src="docs/captures/web-lecteur.jpg" alt="Lecteur web"><br><sub><b>Lecteur</b> : clavier, clic ou balayage ; pages préchargées, sans flash entre deux pages.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/captures/web-inbox.jpg" alt="Inbox"><br><sub><b>Inbox</b> : glisser-déposer, tri par Claude suivi en direct, ingest manuel sans IA.</sub></td>
    <td><img src="docs/captures/web-gestion.jpg" alt="Gestion"><br><sub><b>Gestion</b> : tâches, corbeille, originaux, maintenance, appareils appairés, historique, réglages.</sub></td>
  </tr>
</table>

### Le tri par Claude

- Chaque fichier déposé dans `_INBOX` est analysé : série, tome, titre, auteurs, éditeur, année, genres, résumé.
- Il est converti en CBZ avec un `ComicInfo.xml` et rangé dans `<Série>\<Série> - T01 - Titre.cbz`.
- Les cas douteux vont dans `_A_VERIFIER`, l'original est gardé dans `_ORIGINAUX`.
- Si Claude est indisponible (déconnecté, quota atteint), le tri s'arrête proprement et laisse les fichiers dans l'inbox.

> **IA via l'abonnement, jamais via clé API** : le tri appelle `claude -p` (Claude Code), donc sur l'abonnement claude.ai. Les variables `ANTHROPIC_*` sont retirées de l'environnement.

### Des fichiers qui ne se perdent jamais

Chaque album porte un **identifiant unique** stocké dans le commentaire du zip : renommer ou déplacer un fichier ne fait perdre ni sa progression ni ses métadonnées. Toute suppression passe par une corbeille de 30 jours, et chaque opération est inscrite dans l'historique.

## Côté client : l'application Android

Pensée pour la tablette (développée sur une Xiaomi Pad 7), en Kotlin et Jetpack Compose. On l'appaire au serveur avec un code, puis on lit où on veut.

<table>
  <tr>
    <td width="50%"><img src="docs/captures/android-accueil.jpg" alt="Accueil Android"><br><sub><b>Accueil</b> : à découvrir, reprendre la lecture, ajoutés récemment.</sub></td>
    <td width="50%"><img src="docs/captures/android-biblio.jpg" alt="Bibliothèque Android"><br><sub><b>Bibliothèque</b> : recherche, filtres non lus / en cours / lus / sur la tablette, genres.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/captures/android-serie.jpg" alt="Série Android"><br><sub><b>Série</b> : reprise en un geste, téléchargement des albums manquants pour le hors-ligne.</sub></td>
    <td><img src="docs/captures/android-album.jpg" alt="Album Android"><br><sub><b>Album</b> : fiche complète, progression, téléchargement.</sub></td>
  </tr>
</table>

<table>
  <tr>
    <td width="50%"><img src="docs/captures/android-lecteur.jpg" alt="Lecteur Android"><br><sub><b>Le lecteur</b> : la planche en plein écran, marges rognées automatiquement, interface masquée.</sub></td>
    <td width="50%"><img src="docs/captures/android-reglages-lecteur.jpg" alt="Réglages du lecteur"><br><sub><b>Ses réglages</b> : pages, manga (droite à gauche), vertical ou webtoon ; ajustement, zones de navigation, zoom du double-toucher, fond, rotation, filtre chaud pour le soir. Mémorisables par série.</sub></td>
  </tr>
</table>

**Un affichage soigné**

- **Net à tous les zooms** (jusqu'à ×6 en mode paginé) : la zone visible est relue à pleine résolution dans le fichier d'origine.
- **Moins de moirés** sur les trames d'impression quand la page est réduite (paysage, double page).
- **Hors ligne** : les albums téléchargés se lisent sans réseau ; la progression se synchronise au retour.
- **Mises à jour** directement depuis le serveur, sans passer par un store.

## Le module d'amélioration des scans

Facultatif, pour Windows avec une carte NVIDIA. Il redonne du net aux scans basse définition en mélangeant deux modèles : **IllustrationJaNai V3** (fidèle au dessin) et **Real-ESRGAN animevideov3** (trait plus franc), avec un curseur de force.

<p align="center">
  <img src="docs/captures/avant-apres.jpg" alt="Avant / après amélioration" width="900"><br>
  <sub>Détail d'une planche : scan d'origine à gauche, version améliorée à droite.</sub>
</p>

<p align="center">
  <img src="docs/captures/web-amelioration.jpg" alt="Panneau de test de l'amélioration" width="820"><br>
  <sub>Avant de lancer un album entier, quelques planches de test permettent de choisir la force et de comparer avec l'original.</sub>
</p>

- **Installation** : Gestion → Réglages → « Installer le module » (≈ 4 Go : PyTorch CUDA + modèles vérifiés par SHA-256), ou à la main : `py -3.12 enhance\install.py`.
- **Fonctionnement** : processus séparé (`enhance/service.py`, port local 8421) lancé à la demande, arrêté seul après 10 min d'inactivité. Le serveur fonctionne normalement sans lui.
- **Utilisation** : bouton « Améliorer » dans Inbox → Ingérés récemment, ou menu « ⋯ » d'un album. L'album est ensuite traité en tâche de fond (≈ 2 à 3 s par planche sur une RTX 4060), avec un temps restant estimé à partir des mesures réelles.
- **Retour arrière** : l'original est gardé dans `<bibliothèque>/_AMELIORATIONS/` ; « Retirer l'amélioration » le remet en place. L'album garde son identifiant et la tablette retélécharge la nouvelle version.
- **Licences** : IllustrationJaNai est sous licence non commerciale (CC BY-NC-SA 4.0), Real-ESRGAN sous BSD-3. Les modèles sont téléchargés à l'installation, pas distribués avec NineReader.

## Comment ça marche

```mermaid
flowchart LR
    subgraph PC["PC Windows"]
        IN["_INBOX<br>fichiers en vrac"] --> TRI["Tri<br>claude -p"]
        TRI --> LIB[("Bibliothèque<br>CBZ + ComicInfo.xml")]
        SRV["Serveur NineReader<br>FastAPI · SQLite · :8420"] <--> LIB
        SRV -. à la demande .-> ENH["Module d'amélioration<br>PyTorch CUDA · :8421"]
        SRV --- FTP["FTP lecture seule<br>:2121 (option)"]
    end
    SRV <--> WEB["Navigateur<br>interface SvelteKit"]
    SRV <--> APP["Tablette Android<br>Kotlin · Compose"]
```

## Installation

**Prérequis**

- Windows, Python 3.12
- Node.js (seulement pour recompiler l'interface web)
- [Claude Code](https://claude.com/claude-code) connecté (`claude` puis `/login`) pour le tri automatique
- 7-Zip (`C:\Program Files\7-Zip`) pour les archives RAR/7Z
- Android Studio / JDK 21 pour compiler l'application (facultatif)

```powershell
git clone https://github.com/Redcat468/NineReader.git C:\DEV\NineReader
cd C:\DEV\NineReader
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy config.example.json config.json      # mot de passe FTP, ports
cd web; npm install; npm run build; cd ..
scripts\NineReader.cmd                     # icône dans la zone de notification
```

Ouvre ensuite http://localhost:8420, puis choisis le dossier de ta bibliothèque dans **Gestion → Réglages**.

NineReader s'installe dans la **zone de notification** : l'icône démarre le serveur, le relance s'il s'arrête, et son menu permet de l'ouvrir, de le redémarrer ou de l'arrêter, de stopper le module d'amélioration et de consulter les journaux. Coche **Lancer avec Windows** dans ce menu pour un démarrage automatique.

Pour un accès depuis la tablette, ouvre le pare-feu (PowerShell administrateur) :

```powershell
New-NetFirewallRule -DisplayName "NineReader" -Direction Inbound -Protocol TCP -LocalPort 8420,2121,60000-60050 -Action Allow -Profile Private
```

**Application Android** : `scripts\Publier l'app Android.cmd` compile l'APK signé et le publie sur le serveur ; les tablettes appairées voient la mise à jour dans leurs Réglages.

## Développement

```powershell
.venv\Scripts\python -m server                  # serveur sur :8420
cd web; npm run dev                              # interface avec rechargement à chaud
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest -q tests          # tests
```

Les tests ne touchent jamais la vraie bibliothèque : `tests/conftest.py` recrée une bibliothèque synthétique dans `C:\Temp\nrtest` et refuse de démarrer si la configuration pointe ailleurs.

```powershell
cd android
.\gradlew.bat :app:installSideloadDebug          # version de test « NineReader dev » sur l'appareil branché
```

<details>
<summary><b>Arborescence</b></summary>

```
server/     API FastAPI, gestion des fichiers, base SQLite, tri, FTP
tri/        script de tri + prompt d'identification
web/        interface SvelteKit (npm run build → web/build, servie par le serveur)
android/    application Android
enhance/    module d'amélioration (installé et lancé à part)
tests/      tests (bibliothèque synthétique dans C:\Temp\nrtest)
scripts/    raccourcis : démarrer, trier, recompiler l'interface, publier l'APK, logo
assets/     logo (source + déclinaisons générées par scripts/logo_assets.py)
docs/       captures d'écran
```

Non versionnés : `config.json` (réglages locaux), `data/` (base, miniatures, journaux), `android/keystore.properties` et la clé de signature.

</details>

## Stack

| Partie | Technologies |
| --- | --- |
| Serveur | Python 3.12, FastAPI, Uvicorn, SQLite, Pillow, pyftpdlib |
| Interface | SvelteKit (Svelte 5), Tailwind CSS 4, aucune dépendance en ligne |
| Tri | Claude Code (`claude -p`), PyMuPDF, 7-Zip |
| Android | Kotlin, Jetpack Compose, Navigation 3, Coil, Telephoto |
| Amélioration | PyTorch CUDA, spandrel, IllustrationJaNai V3, Real-ESRGAN |

<p align="center"><sub>Les couvertures et planches visibles sur les captures appartiennent à leurs auteurs et éditeurs ; elles ne servent qu'à illustrer le fonctionnement du logiciel.</sub></p>
