<p align="center">
  <img src="assets/logo/ninereader-logo.png" alt="NineReader" width="150">
</p>

<h1 align="center">NineReader</h1>

<p align="center">
  <strong>Le 9ᵉ art, chez toi.</strong><br>
  Une vraie bibliothèque pour tes BD : un serveur pour la maison qui range tes albums et les présente avec soin,<br>
  et une application Android pour les lire dans les meilleures conditions, chez toi comme en voyage.
</p>

<p align="center">
  <a href="README.md">English</a> · <b>Français</b> · <a href="https://redcat468.github.io/NineReader/">Site</a> · <a href="https://github.com/Redcat468/NineReader/releases/latest">Télécharger</a>
</p>

<p align="center">
  <img alt="Licence GPL-3.0" src="https://img.shields.io/badge/licence-GPL--3.0-E8B04B">
  <img alt="Windows" src="https://img.shields.io/badge/serveur-Windows-0078D4?logo=windows&logoColor=white">
  <img alt="Android" src="https://img.shields.io/badge/app-Android-3DDC84?logo=android&logoColor=white">
  <img alt="Claude Code" src="https://img.shields.io/badge/module-Claude%20Code-D97757?logo=anthropic&logoColor=white">
  <img alt="CUDA" src="https://img.shields.io/badge/module-CUDA-76B900?logo=nvidia&logoColor=white">
</p>

<p align="center">
  <img src="docs/captures/web-accueil.jpg" alt="Accueil de l'interface web" width="900">
</p>

> Les captures peuvent montrer l'interface en français ; NineReader est disponible en français et en anglais.

---

## La philosophie

NineReader veut être une vraie bibliothèque, pas un dossier de fichiers. Les BD méritent d'être présentées comme dans une bonne librairie : les couvertures en avant, les séries dans l'ordre, un résumé et le nom des auteurs sur chaque album. Derrière, une idée simple : donner à tous accès à la richesse du 9ᵉ art, dans les meilleures conditions de lecture possibles. L'app fonctionne hors ligne : tes albums partent avec toi, comme une pile de livres glissée dans la valise. Et quand un scan a souffert, le module d'amélioration élimine les artefacts de compression en préservant au maximum le trait original de l'œuvre : il restaure, il ne repeint jamais.

**Ce pour quoi NineReader existe**

1. **Une bibliothèque qui met les BD en valeur.** Couvertures, séries, tomes dans l'ordre, résumés, auteurs, genres : chaque album est présenté avec soin, sur le web comme sur la tablette.
2. **Les meilleures conditions de lecture.** Net à tous les zooms, doubles pages, manga, webtoon, marges rognées automatiquement, filtre chaud pour le soir, une interface qui s'efface : la planche, rien d'autre.
3. **Une pile de livres dans la valise.** Télécharge des albums ou des séries entières sur la tablette et lis-les partout, sans réseau. Ta progression se synchronise au retour à la maison.
4. **Restaurer, pas repeindre.** L'amélioration des scans est conçue pour retrouver le trait d'origine en éliminant les blocs JPEG, le bruit autour des traits, les dégradés en escalier et le flou des scans basse définition. Aucun détail inventé, aucun « style IA ».

**Ce qui la garde chez toi**

5. **Un serveur chez toi, pour ton réseau local uniquement.** Rien ne sort de la maison : pas de compte en ligne, pas de télémétrie. Le serveur n'est pas conçu pour être exposé sur Internet.
6. **C'est l'app qui gère les fichiers.** Chaque album reçoit un identifiant stable inscrit dans l'archive ; NineReader range, renomme, met à la corbeille et garde les originaux. Tu ne touches plus aux dossiers à la main.
7. **Deux façons de faire entrer un album :** l'ingest manuel (tu renseignes série, tome, titre) ou l'identification automatique par **Claude Code**, module complémentaire qui utilise ton propre abonnement Claude.
8. **Copie privée.** NineReader ne fournit, ne cherche et ne télécharge aucune œuvre. Il sert à lire tes propres exemplaires numérisés, dans le cadre de l'exception de copie privée.

## En bref

| | |
|---|---|
| 👥 **Profils** | Chaque lecteur a sa progression ; connexion par code PIN, sur le web comme sur la tablette. Administrateurs et lecteurs. |
| 🗂️ **Ingest** | Dépôt de CBZ, CBR, CB7, PDF, ZIP, RAR ou dossiers d'images ; conversion en CBZ avec `ComicInfo.xml`, rangement `Série\Série - T01 - Titre.cbz`. |
| 📚 **Bibliothèque web** | Accueil, fiches série et album avec couvertures, résumés et auteurs, recherche, édition des métadonnées, lecteur intégré. |
| 📱 **App Android** | Lecture en ligne ou hors ligne, progression synchronisée, zoom net, doubles pages, manga, webtoon. |
| ✨ **Amélioration des scans** | Élimine les artefacts de compression et le flou des scans basse définition en préservant le trait original, sur carte NVIDIA, avec avant/après sur quelques planches avant de traiter l'album. |
| 🛡️ **Rien ne se perd** | Corbeille 30 jours, originaux conservés, historique complet, identifiant unique par album. |

## Installer

1. **Télécharge** `NineReader-Setup-1.0.0.exe` depuis la [dernière release](https://github.com/Redcat468/NineReader/releases/latest) et lance-le. Il s'installe pour ton compte, sans droits administrateur (Windows SmartScreen peut afficher un avertissement : l'installeur n'est pas signé).
2. **L'assistant de premier lancement** s'ouvre dans ton navigateur : langue, dossier de la bibliothèque, ton profil administrateur et son PIN, analyse du PC (et installation du module d'amélioration si ta carte graphique le permet), module Claude Code, tablettes.
3. **Sur la tablette**, scanne le QR code affiché par l'assistant pour installer l'app directement depuis ton serveur, puis appaire-la (détails ci-dessous).

NineReader vit ensuite dans la **zone de notification** : l'icône démarre le serveur avec Windows, le relance s'il s'arrête, et permet de l'ouvrir, le redémarrer ou l'arrêter. Tes réglages et ta base sont dans `%LOCALAPPDATA%\NineReader` et survivent aux mises à jour ; ta bibliothèque reste où tu l'as mise.

### Installer l'app Android

NineReader n'est pas sur le Play Store : l'app s'installe en APK, directement depuis ton serveur ou depuis GitHub. Au choix :

1. **Le plus simple : depuis ton serveur.** L'assistant de premier lancement, puis **Gestion › Appareils**, affichent un **QR code**. Scanne-le avec la tablette : l'APK se télécharge directement depuis ton serveur NineReader, sur ton réseau local.
2. **Depuis GitHub.** Télécharge `NineReader-<version>.apk` dans la [dernière release](https://github.com/Redcat468/NineReader/releases/latest).
3. **Avec [Obtainium](https://github.com/ImranR98/Obtainium)** (facultatif, mises à jour automatiques depuis les releases GitHub) : ajoute `https://github.com/Redcat468/NineReader`.

Ensuite :

1. Quand Android le demande, autorise **« Installer des applis inconnues »** pour ton navigateur ou ton gestionnaire de fichiers. C'est normal pour toute app installée en dehors du Play Store ; tu peux retirer l'autorisation ensuite.
2. Ouvre NineReader sur le même Wi-Fi que le serveur : il le trouve tout seul.
3. Saisis le **code d'appairage à 6 chiffres** généré dans **Gestion › Appareils**.
4. Choisis ton profil et entre ton code PIN. C'est prêt.

**Mises à jour :** l'app se met à jour depuis ton serveur (**Réglages › mise à jour disponible**) ; le serveur fournit l'APK qui correspond à sa propre version.
**Configuration requise :** Android 10 ou plus récent. Pensée pour la tablette, fonctionne aussi sur téléphone.

## Côté serveur : l'interface web

Le serveur (port 8420) est le seul à toucher aux fichiers. Son interface présente ta bibliothèque comme une librairie le ferait ; elle sert à lire et, pour les administrateurs, à gérer.

<table>
  <tr>
    <td width="50%"><img src="docs/captures/web-bibliotheque.jpg" alt="Bibliothèque"><br><sub><b>Bibliothèque</b> : toutes les séries, filtres par genre, tri par nom, date ou année.</sub></td>
    <td width="50%"><img src="docs/captures/web-serie.jpg" alt="Fiche série"><br><sub><b>Fiche série</b> : résumé, auteurs, albums dans l'ordre, reprise de lecture.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/captures/web-album.jpg" alt="Fiche album"><br><sub><b>Fiche album</b> : métadonnées complètes, tâches en cours avec temps restant.</sub></td>
    <td><img src="docs/captures/web-lecteur.jpg" alt="Lecteur web"><br><sub><b>Lecteur</b> : clavier, clic ou balayage ; pages préchargées ; bascule version améliorée / originale.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/captures/web-inbox.jpg" alt="Inbox"><br><sub><b>Inbox</b> : glisser-déposer, ingest manuel, ou identification par Claude Code suivie en direct.</sub></td>
    <td><img src="docs/captures/web-gestion.jpg" alt="Gestion"><br><sub><b>Gestion</b> : tâches, corbeille, originaux, maintenance, utilisateurs, appareils, historique, réglages.</sub></td>
  </tr>
</table>

### Le module Claude Code (facultatif)

- Chaque fichier déposé dans l'inbox est identifié : série, tome, titre, auteurs, éditeur, année, genres, résumé ; les cas douteux sont mis de côté pour vérification.
- Il utilise le programme **Claude Code officiel**, installé et connecté par toi avec **ton abonnement Claude** (Pro ou Max). Gestion → Réglages → Ingest le détecte, l'installe (installeur officiel d'Anthropic) et ouvre la fenêtre de connexion sur le PC serveur.
- NineReader **ne voit ni ne stocke jamais** tes identifiants, et n'utilise **jamais de clé API** : les variables `ANTHROPIC_*` sont retirées de l'environnement des appels.
- Sans lui, l'ingest manuel fait tout le reste.

### Des fichiers qui ne se perdent jamais

Chaque album porte un **identifiant unique** stocké dans le commentaire du zip : renommer ou déplacer un fichier ne fait perdre ni sa progression ni ses métadonnées. Toute suppression passe par une corbeille de 30 jours, et chaque opération est inscrite dans l'historique.

## Côté client : l'application Android

Pensée pour la tablette, en Kotlin et Jetpack Compose, avec un seul but : les meilleures conditions de lecture possibles. On l'appaire au serveur avec un code, on choisit son profil, puis on emporte ses albums où on veut.

<table>
  <tr>
    <td width="50%"><img src="docs/captures/android-accueil.jpg" alt="Accueil Android"><br><sub><b>Accueil</b> : à découvrir, reprendre la lecture, ajoutés récemment.</sub></td>
    <td width="50%"><img src="docs/captures/android-biblio.jpg" alt="Bibliothèque Android"><br><sub><b>Bibliothèque</b> : recherche, filtres non lus / en cours / lus / sur la tablette, genres.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/captures/android-serie.jpg" alt="Série Android"><br><sub><b>Série</b> : reprise en un geste, téléchargement des albums pour le hors-ligne.</sub></td>
    <td><img src="docs/captures/android-album.jpg" alt="Album Android"><br><sub><b>Album</b> : fiche complète, progression, téléchargement.</sub></td>
  </tr>
</table>

<table>
  <tr>
    <td width="50%"><img src="docs/captures/android-lecteur.jpg" alt="Lecteur Android"><br><sub><b>Le lecteur</b> : la planche en plein écran, marges rognées automatiquement, interface masquée.</sub></td>
    <td width="50%"><img src="docs/captures/android-reglages-lecteur.jpg" alt="Réglages du lecteur"><br><sub><b>Ses réglages</b> : pages, manga, vertical ou webtoon ; ajustement, zones de navigation, zoom du double-toucher, fond, rotation, filtre chaud. Mémorisables par série.</sub></td>
  </tr>
</table>

- **Net à tous les zooms** (jusqu'à ×6) : la zone visible est relue à pleine résolution dans le fichier d'origine.
- **Moins de moirés** sur les trames d'impression quand la page est réduite.
- **Hors ligne, comme une pile de livres glissée dans la valise** : les albums téléchargés se lisent sans réseau ; la progression se synchronise au retour à la maison.

## Le module d'amélioration des scans

Facultatif, pour une carte NVIDIA (4 Go de mémoire vidéo ou plus). Beaucoup de BD numérisées portent les traces de la compression : blocs JPEG, bruit autour des traits (effet « moustique »), dégradés et aplats en escalier, flou des scans basse définition. Le module est conçu pour **préserver au maximum le trait original de l'œuvre en éliminant ces artefacts**. Il restaure ; il ne repeint pas, ne redessine pas et n'applique aucun « style IA ».

Il mélange deux modèles, **IllustrationJaNai V3** (fidèle au dessin) et **Real-ESRGAN animevideov3** (trait plus franc), et un curseur de force te laisse choisir jusqu'où aller.

<p align="center">
  <img src="docs/captures/avant-apres.jpg" alt="Avant / après amélioration" width="900"><br>
  <sub>Détail d'une planche de <i>Little Nemo</i> (1907) : scan basse définition et compressé à gauche (réduit pour l'exemple), version restaurée à droite.</sub>
</p>

- **Installation** : proposée par l'assistant si ton PC est compatible, ou Gestion → Réglages (≈ 4 Go : PyTorch CUDA + modèles vérifiés par SHA-256).
- **Utilisation** : quelques planches de test pour choisir la force, puis l'album est traité en tâche de fond (≈ 2 à 3 s par planche sur une RTX 4060).
- **Retour arrière** : l'original est conservé ; le lecteur web permet de basculer entre les deux versions, et « Retirer l'amélioration » remet l'original en place.
- **Licences** : IllustrationJaNai est sous licence non commerciale (CC BY-NC-SA 4.0), Real-ESRGAN sous BSD-3. Les modèles sont téléchargés à l'installation, pas distribués avec NineReader.

## Comment ça marche

```mermaid
flowchart LR
    subgraph PC["PC Windows (réseau local)"]
        TRAY["Icône de notification"] -. démarre, surveille .-> SRV
        IN["_INBOX<br>fichiers en vrac"] --> ING["Ingest manuel<br>ou Claude Code"]
        ING --> LIB[("Bibliothèque<br>CBZ + ComicInfo.xml")]
        SRV["Serveur NineReader<br>FastAPI · SQLite · :8420"] <--> LIB
        SRV -. à la demande .-> ENH["Module d'amélioration<br>PyTorch CUDA · :8421"]
    end
    SRV <--> WEB["Navigateur<br>profil + PIN"]
    SRV <--> APP["Tablette Android<br>profil + PIN, hors ligne"]
```

## Développement

Prérequis : Windows, Python 3.12, Node.js 22, JDK 21 (pour l'app), 7-Zip (pour les CBR/RAR).

```powershell
git clone https://github.com/Redcat468/NineReader.git
cd NineReader
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt -r requirements-dev.txt
cd web; npm ci; npm run build; cd ..
scripts\NineReader.cmd                            # icône de notification + serveur sur :8420
.venv\Scripts\python -m pytest -q tests           # tests
cd web; npm run dev                               # interface avec rechargement à chaud
```

En mode développement, `config.json` et `data/` restent dans le dossier du projet. Les tests ne touchent jamais une vraie bibliothèque : `tests/conftest.py` recrée une bibliothèque synthétique dans `C:\Temp\nrtest` et refuse de démarrer si la configuration pointe ailleurs.

```powershell
cd android
.\gradlew.bat :app:installSideloadDebug           # version de test « NineReader dev »
```

Builds de release : `packaging/windows/` (installeur Inno Setup avec Python embarqué) et `.github/workflows/release.yml` (un tag `vX.Y.Z` construit l'installeur, l'APK et l'AAB et crée la release).

<details>
<summary><b>Arborescence</b></summary>

```
server/      API FastAPI, utilisateurs, gestion des fichiers, base SQLite, assistant, module Claude Code
tri/         script d'identification + prompt
web/         interface SvelteKit (npm run build → web/build, servie par le serveur)
android/     application Android
enhance/     module d'amélioration (installé et lancé à part)
tray/        icône de la zone de notification
packaging/   installeur Windows
site/        site GitHub Pages
tests/       tests (bibliothèque synthétique dans C:\Temp\nrtest)
docs/        captures, spécification
```

</details>

## Licence

NineReader est un logiciel libre sous licence **GNU GPL v3.0** (voir [LICENSE](LICENSE)) ; les composants tiers sont listés dans [THIRD_PARTY.md](THIRD_PARTY.md).
NineReader ne fournit aucune œuvre : il est destiné à la lecture de tes propres exemplaires numérisés, dans le cadre de l'exception de copie privée.

<p align="center"><sub>Les BD visibles sur les captures sont des œuvres du domaine public ; crédits dans <a href="docs/CREDITS.md">docs/CREDITS.md</a>.</sub></p>
