<p align="center"><img src="assets/logo/ninereader-logo.png" alt="NineReader" width="320"></p>

# NineReader

Serveur de bibliothèque BD personnelle pour Windows, avec une interface web et une application Android de lecture.

Tu déposes des fichiers dans une « inbox ». NineReader les identifie (avec Claude), les convertit en CBZ avec leurs métadonnées, les range proprement, puis tu les lis depuis le navigateur ou la tablette.

## Fonctionnalités

- **Tri automatique** : CBZ, CBR, PDF, ZIP, RAR, 7Z ou dossier d'images déposés dans `_INBOX` sont identifiés et rangés dans `<Série>\<Série> - T01 - Titre.cbz`, avec un `ComicInfo.xml`.
  - Les cas douteux vont dans `_A_VERIFIER`. L'original est gardé dans `_ORIGINAUX`.
  - Si Claude est indisponible (déconnecté, quota atteint), le tri s'arrête et laisse les fichiers dans l'inbox.
- **Ingest manuel** : saisie des champs à la main, sans IA (série existante ou nouvelle).
- **Interface web** (port 8420) :
  - accueil, bibliothèque, fiches série et album, lecteur intégré ;
  - édition complète des métadonnées, d'un album ou de toute une série ;
  - corbeille (30 jours), historique de toutes les opérations, maintenance ;
  - réglage du dossier de la bibliothèque.
- **Application Android** (`android/`, Kotlin + Jetpack Compose) :
  - lecture en ligne ou hors ligne (albums téléchargés sur la tablette) ;
  - synchronisation de la progression de lecture ;
  - appairage par code.
- **FTP en lecture seule** (port 2121), optionnel.

Le serveur est le seul à toucher aux fichiers de la bibliothèque. Chaque album porte un identifiant unique (stocké dans le commentaire du zip) : renommer ou déplacer un fichier ne fait perdre ni sa progression ni ses métadonnées.

> **IA via l'abonnement, jamais via clé API** : le tri appelle `claude -p` (Claude Code), donc sur l'abonnement claude.ai. Les variables `ANTHROPIC_*` sont retirées de l'environnement.

## Prérequis

- Windows, Python 3.12
- Node.js (seulement pour recompiler l'interface web)
- [Claude Code](https://claude.com/claude-code) connecté (`claude` puis `/login`) pour le tri automatique
- 7-Zip (`C:\Program Files\7-Zip`) pour les archives RAR/7Z
- Android Studio / JDK 21 pour compiler l'application (facultatif)

## Installation

```powershell
git clone https://github.com/Redcat468/NineReader.git C:\DEV\NineReader
cd C:\DEV\NineReader
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy config.example.json config.json      # mot de passe FTP, ports
cd web; npm install; npm run build; cd ..
scripts\"Démarrer NineReader.cmd"
```

Ouvre ensuite http://localhost:8420, puis choisis le dossier de ta bibliothèque dans **Gestion → Réglages**.

Pour un démarrage automatique, place un raccourci vers `scripts\Démarrer NineReader.cmd` (ou `.venv\Scripts\pythonw.exe -m server`, dossier de travail = le projet) dans le dossier Démarrage de Windows.

Pour un accès depuis la tablette, ouvre le pare-feu (PowerShell administrateur) :

```powershell
New-NetFirewallRule -DisplayName "NineReader" -Direction Inbound -Protocol TCP -LocalPort 8420,2121,60000-60050 -Action Allow -Profile Private
```

## Module d'amélioration des scans (facultatif, Windows + NVIDIA)

Redonne du net aux scans basse définition : mélange d'IllustrationJaNai V3 (fidèle au dessin) et de Real-ESRGAN animevideov3 (trait plus franc), réglable par un curseur de force.

- **Installation** : Gestion → Réglages → « Installer le module » (≈ 4 Go : PyTorch CUDA + modèles vérifiés par SHA-256), ou à la main : `py -3.12 enhance\install.py`.
- **Fonctionnement** : processus séparé (`enhance/service.py`, port local 8421) lancé à la demande par le serveur, arrêté seul après 10 min d'inactivité. Le serveur fonctionne normalement sans lui.
- **Utilisation** (interface web) : bouton « Améliorer » dans Inbox → Ingérés récemment, ou menu « ⋯ » d'un album. Un panneau montre quelques planches avant/après pour choisir la force, puis l'album est traité en tâche de fond (≈ 2 à 3 s par planche sur une RTX 4060).
- **Retour arrière** : l'original est gardé dans `<bibliothèque>/_AMELIORATIONS/` ; « Retirer l'amélioration » le remet en place. L'album garde son identifiant (progression conservée) et la tablette retélécharge la nouvelle version.
- **Licences** : IllustrationJaNai est sous licence non commerciale (CC BY-NC-SA 4.0), Real-ESRGAN sous BSD-3. Les modèles sont téléchargés à l'installation, pas distribués avec NineReader.

## Arborescence

```
server/     API FastAPI, gestion des fichiers, base SQLite, tri, FTP
tri/        script de tri + prompt d'identification
web/        interface SvelteKit (npm run build → web/build, servie par le serveur)
android/    application Android
enhance/    module d'amélioration (installé et lancé à part)
tests/      tests (bibliothèque synthétique dans C:\Temp\nrtest)
scripts/    raccourcis : démarrer, trier, recompiler l'interface, publier l'APK
assets/     logo
```

Non versionnés : `config.json` (réglages locaux), `data/` (base, miniatures, journaux), `android/keystore.properties` et la clé de signature.

## Développement

```powershell
.venv\Scripts\python -m server                  # serveur sur :8420
cd web; npm run dev                              # interface avec rechargement à chaud
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest -q tests          # tests
```

Les tests ne touchent jamais la vraie bibliothèque : `tests/conftest.py` recrée une bibliothèque synthétique dans `C:\Temp\nrtest` et refuse de démarrer si la configuration pointe ailleurs.

Application Android :

```powershell
cd android
.\gradlew.bat :app:installSideloadDebug          # compile et installe sur l'appareil branché
```

## Stack

| Partie | Technologies |
| --- | --- |
| Serveur | Python 3.12, FastAPI, Uvicorn, SQLite, Pillow, pyftpdlib |
| Interface | SvelteKit (Svelte 5), Tailwind CSS 4, aucune dépendance en ligne |
| Tri | Claude Code (`claude -p`), PyMuPDF, 7-Zip |
| Android | Kotlin, Jetpack Compose, Navigation 3 |
