# NineReader

Bibliothèque de BD personnelle : tri automatique par IA, interface web façon Plex/Jellyfin, FTP pour la tablette.

La bibliothèque elle-même est un dossier au choix (ex. `D:\COMICS`), réglable dans l'interface web : **Gestion → Réglages** (enregistré dans `config.json`, le serveur redémarre tout seul). Ce dépôt ne contient que le code.

## Ce que ça fait

- **Tri** (`tri/tri_bd.py`) : chaque fichier déposé dans `<bibliothèque>\_INBOX` (CBZ, CBR, PDF, ZIP, RAR, 7Z, dossier d'images) est identifié par Claude, puis :
  - les métadonnées sont récupérées (bedetheque, etc.) ;
  - le fichier est converti en CBZ avec un `ComicInfo.xml`, puis rangé dans `<bibliothèque>\<Série>\<Série> - T01 - Titre.cbz` ;
  - l'original est archivé dans `_ORIGINAUX\<date>` ;
  - les cas douteux vont dans `_A_VERIFIER` avec un rapport.

  Claude est appelé via `claude -p`, donc sur l'abonnement claude.ai. Jamais par clé API : les variables `ANTHROPIC_*` sont retirées de l'environnement.
- **Interface web** (http://localhost:8420, ou `http://<ip-du-pc>:8420` depuis la tablette). Elle fonctionne entièrement hors ligne :
  - accueil avec séries à la une, reprise de lecture et ajouts récents ;
  - bibliothèque filtrable, fiches série et album ;
  - lecteur intégré : clavier, balayage, mode manga, progression enregistrée ;
  - page **Inbox** : bouton « Analyser l'inbox », journal en direct, dépôt de fichiers par glisser-déposer, liste « À vérifier ».
- **FTP lecture seule** (port 2121) pour Comic Drive. Les dossiers commençant par `_` sont masqués.

## Stack

| Partie | Choix |
| --- | --- |
| Serveur | Python 3.12 · FastAPI · Uvicorn · SQLite (index incrémental) · Pillow (miniatures WebP + couleur d'ambiance) · pyftpdlib |
| Interface | SvelteKit 3 (Svelte 5, runes) en SPA statique · Tailwind CSS 4 · polices et icônes embarquées (aucun CDN) |
| Tri | PyMuPDF (PDF) · 7-Zip (RAR/7Z) · Claude Code headless (`claude -p`, abonnement) |

Le serveur Python sert l'interface déjà compilée (`web/build`). Node.js n'est nécessaire que pour recompiler l'interface.

## Arborescence

```
server/    API FastAPI, index de la bibliothèque, lanceur de tri, FTP
tri/       script de tri + prompt d'identification
web/       interface SvelteKit (npm run build → web/build)
scripts/   raccourcis .cmd (démarrer, trier, recompiler)
data/      (non versionné) base SQLite, miniatures, journaux
config.json (non versionné) chemins, ports, identifiants FTP — voir config.example.json
```

## Installation

```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy config.example.json config.json   # puis renseigner le mot de passe FTP
cd web; npm install; npm run build; cd ..
scripts\"Démarrer NineReader.cmd"
```

Le démarrage automatique passe par le raccourci `NineReader.lnk` du dossier Démarrage de Windows, qui lance `pythonw -m server`.

Pare-feu, pour un accès depuis la tablette (PowerShell administrateur) :

```powershell
New-NetFirewallRule -DisplayName "NineReader" -Direction Inbound -Protocol TCP -LocalPort 8420,2121,60000-60050 -Action Allow -Profile Private
```

## Développement

```powershell
.venv\Scripts\python -m server        # API sur :8420
cd web; npm run dev                    # interface avec rechargement à chaud, /api proxifié vers :8420
```
