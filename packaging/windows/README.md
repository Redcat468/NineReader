# Installeur Windows

`build.py` assemble le programme dans `build/windows/NineReader/` puis compile `NineReader.iss`
avec Inno Setup 6 → `build/windows/NineReader-Setup-<version>.exe` (≈ 110 Mo).

## Construire en local

Prérequis : Windows 10/11 x64, Python 3.12 (n'importe lequel, seulement la bibliothèque standard),
Node 22+, [Inno Setup 6](https://jrsoftware.org/isdl.php) (`choco install innosetup`), `curl.exe` (fourni avec Windows).

```powershell
cd web; npm ci; npm run build; cd ..
python packaging/windows/build.py                       # sans APK
python packaging/windows/build.py --apk android/app/build/outputs/apk/sideload/release/app-sideload-release.apk
python packaging/windows/build.py --sans-installeur     # assembler seulement (test du dossier)
```

- Les téléchargements sont **épinglés et vérifiés (SHA-256)**, gardés en cache dans `build/windows/cache/` :
  Python 3.12 complet ([python-build-standalone](https://github.com/astral-sh/python-build-standalone),
  `x86_64-pc-windows-msvc-install_only`), 7-Zip x64 (installeur officiel de 7-zip.org, ouvert avec `7zr.exe`).
  Pour changer de version : modifier les constantes en tête de `build.py` (URL + SHA-256).
- `requirements.txt` est installé directement dans `runtime\` (pas de venv). Ce Python garde `venv` et `pip` :
  il sert aussi à créer l'environnement du module d'amélioration.
- Jamais copiés : `config.json`, `data/`, `android/keystore.properties`, `*.jks` (le script vérifie).
- `--apk` : l'APK est livré dans `apk\ninereader.apk` + `apk\version.json` (versionCode / versionName lus dans
  `output-metadata.json` à côté de l'APK, sinon `--apk-version-code` / `--apk-version-name`, sinon git / `VERSION`).
  Le serveur le propose aux tablettes (`server/app.py`, `_apk()`).

Tester le dossier assemblé sans toucher au serveur en service (port 8420) :

```powershell
python tests/make_test_lib.py C:\Temp\nr-pkg-test     # puis mettre "web": {"hote": "127.0.0.1", "port": 8433} dans son config.json
cd build\windows\NineReader
$env:NINEREADER_CONFIG = "C:\Temp\nr-pkg-test\config.json"; $env:NINEREADER_DATA = "C:\Temp\nr-pkg-test\data"
.\runtime\python.exe -m server                       # http://127.0.0.1:8433/api/auth/me
```

Installation de test silencieuse, sans tâche (ni démarrage auto, ni pare-feu), puis désinstallation :

```powershell
.\build\windows\NineReader-Setup-1.0.0.exe /VERYSILENT /SUPPRESSMSGBOXES /DIR="C:\Temp\nr-install-test" /TASKS="" /NORESTART
C:\Temp\nr-install-test\unins000.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
```

## Ce que fait l'installeur

- Installation **par utilisateur, sans droits administrateur** dans `%LOCALAPPDATA%\Programs\NineReader`
  (assistant en français ou en anglais selon Windows).
- Contenu : `runtime\` (Python + dépendances), `server\ tri\ enhance\ tray\ assets\ web\build\`, `tools\` (7-Zip),
  `apk\`, `NineReader.ico`, et le marqueur vide `installed` qui place les données hors du dossier programme.
- Raccourci menu Démarrer (toujours) et bureau (option) : `runtime\pythonw.exe tray\__main__.py`, l'icône de
  la zone de notification, qui démarre et surveille le serveur. Au premier lancement (aucun administrateur),
  l'icône ouvre l'assistant `http://localhost:<port>/setup`.
- Tâches :
  - **Lancer avec Windows** (cochée) : valeur `NineReader` de `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`,
    identique à celle écrite par le menu de l'icône (`commande_auto()` dans `tray/__main__.py`).
  - **Règle de pare-feu, réseau privé** (cochée) : à la fin, **une** demande UAC pour
    `netsh advfirewall firewall add rule name="NineReader" dir=in action=allow protocol=TCP localport=8420 profile=private`
    (l'ancienne règle du même nom est supprimée avant). Refusée → message expliquant comment l'ajouter plus tard.
    En installation silencieuse, la tâche cochée par défaut déclenche aussi la demande UAC : utiliser `/TASKS=""`
    (ou `/MERGETASKS="!firewall"`) pour l'éviter.
- Mise à jour : même `AppId`, même dossier. Les processus NineReader (exécutables sous `{app}\runtime`, et le
  module d'amélioration sous `%LOCALAPPDATA%\NineReader\enhance`) sont arrêtés, les dossiers de code sont
  supprimés puis réinstallés ; les données ne sont pas touchées.
- Fin de l'installation : « Lancer NineReader » (pas en mode silencieux).

## Où sont les données

| Quoi | Version installée | Dossier de développement |
|---|---|---|
| Réglages | `%LOCALAPPDATA%\NineReader\config.json` | `config.json` du projet |
| Base, couvertures, journaux | `%LOCALAPPDATA%\NineReader\data\` | `data\` du projet |
| Module d'amélioration (venv + modèles, plusieurs Go) | `%LOCALAPPDATA%\NineReader\enhance\` | `enhance\` du projet |
| Bibliothèque de BD | là où l'utilisateur l'a choisie | idem |

## Désinstallation

- Arrête NineReader, supprime le programme, les raccourcis et la valeur « Lancer avec Windows »
  (si elle pointe vers ce dossier d'installation).
- Demande (réponse par défaut : **Non**) s'il faut supprimer les données : `config.json`, `data\` et `enhance\`
  dans `%LOCALAPPDATA%\NineReader`. En mode silencieux : jamais. La bibliothèque de BD n'est **jamais** touchée.
- Règle de pare-feu : si elle existe, sa suppression demande une autorisation administrateur (UAC, accordée ou
  non par l'utilisateur). **En désinstallation silencieuse, elle est laissée en place** pour ne pas faire surgir
  de demande UAC inattendue : elle est inoffensive (port 8420, réseaux privés, plus rien n'y écoute).
  Suppression manuelle : `netsh advfirewall firewall delete rule name="NineReader"` (invite administrateur).

## SmartScreen (installeur non signé)

La version 1.0 n'est pas signée (pas de certificat de signature de code). Au premier lancement,
Windows SmartScreen affiche « Windows a protégé votre ordinateur » : cliquer sur **Informations
complémentaires** puis **Exécuter quand même**. Le navigateur peut aussi signaler un fichier « peu
téléchargé ». Vérifier la provenance : le fichier doit venir des releases GitHub du projet.

## Composants tiers embarqués

- **Python** (python-build-standalone 20261215, CPython 3.12.16) : licence PSF ; les dépendances de
  `requirements.txt` gardent leurs licences dans `runtime\Lib\site-packages\*.dist-info`.
- **7-Zip 26.06** (Igor Pavlov, https://www.7-zip.org) : `tools\7z.exe` et `tools\7z.dll`, sous licence
  GNU LGPL v2.1+, avec la restriction unRAR pour le code de décompression RAR (licence unRAR : il est interdit
  d'utiliser ce code pour recréer l'algorithme de compression RAR) ; certaines parties de `7z.dll` sous licences BSD 3 clauses
  et BSD 2 clauses.
  Texte complet livré dans `tools\7-Zip-License.txt`. Binaires officiels non modifiés ; sources sur https://www.7-zip.org.
  Utilisé par `tri/tri_bd.py` pour ouvrir les CBR / RAR / 7z (ordre de recherche : `tools\7z.exe`,
  `C:\Program Files\7-Zip\7z.exe`, puis `7z` dans le PATH).
