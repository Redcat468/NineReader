<p align="center">
  <img src="assets/logo/ninereader-logo.png" alt="NineReader" width="150">
</p>

<h1 align="center">NineReader</h1>

<p align="center">
  <strong>Your comics, at home.</strong><br>
  A real library for your comics: a home server that files your books and presents them with care,<br>
  and an Android app to read them in the best possible conditions, at home or on the road.
</p>

<p align="center">
  <b>English</b> · <a href="README.fr.md">Français</a> · <a href="https://redcat468.github.io/NineReader/en/">Website</a> · <a href="https://github.com/Redcat468/NineReader/releases/latest">Download</a>
</p>

<p align="center">
  <img alt="License GPL-3.0" src="https://img.shields.io/badge/license-GPL--3.0-E8B04B">
  <img alt="Windows" src="https://img.shields.io/badge/server-Windows-0078D4?logo=windows&logoColor=white">
  <img alt="Android" src="https://img.shields.io/badge/app-Android-3DDC84?logo=android&logoColor=white">
  <img alt="Claude Code" src="https://img.shields.io/badge/add--on-Claude%20Code-D97757?logo=anthropic&logoColor=white">
  <img alt="CUDA" src="https://img.shields.io/badge/add--on-CUDA-76B900?logo=nvidia&logoColor=white">
</p>

<p align="center">
  <img src="docs/captures/web-accueil.jpg" alt="Web interface home page" width="900">
</p>

> Screenshots may show the French interface; NineReader is available in English and French.

---

## Philosophy

NineReader sets out to be a real library, not a folder of files. Comics deserve to be shown the way a good bookshop shows them: covers up front, series in order, a summary and the authors' names on every book. Behind it lies a simple idea: everyone should have access to the richness of the ninth art, in the best reading conditions possible. The app works offline, so your books travel with you, like a stack of comics packed in your suitcase. And when a scan has suffered, the enhancement module removes compression artefacts while preserving the original line work as faithfully as possible: it restores, it never repaints.

**What NineReader is for**

1. **A library that showcases comics.** Covers, series, volumes in order, summaries, authors, genres: every book is presented with care, on the web as on the tablet.
2. **The best reading conditions.** Sharp at every zoom level, double pages, manga, webtoon, margins cropped automatically, warm filter for the evening, an interface that steps aside: just the page.
3. **A stack of books in your suitcase.** Download books or whole series to the tablet and read them anywhere, without a network. Your progress syncs back home when you return.
4. **Restore, don't repaint.** Scan enhancement is designed to bring back the original line work by removing JPEG blocks, mosquito noise, banding and the blur of low-resolution scans. No invented detail, no "AI style".

**How it stays yours**

5. **A server at home, for your local network only.** Nothing leaves the house: no online account, no telemetry. The server is not designed to be exposed to the Internet.
6. **The app manages the files.** Every book gets a stable identifier written inside the archive; NineReader files, renames, trashes and keeps originals. You never touch the folders by hand again.
7. **Two ways to bring a book in:** manual import (you fill in series, volume, title) or automatic identification with **Claude Code**, an optional add-on that uses your own Claude subscription.
8. **Private copy.** NineReader provides, searches for and downloads no works. It is meant for reading your own digitized copies, within the private-copy exception.

## At a glance

| | |
|---|---|
| 👥 **Profiles** | Each reader has their own progress; PIN sign-in on the web and on the tablet. Administrators and readers. |
| 🗂️ **Import** | Drop CBZ, CBR, CB7, PDF, ZIP, RAR or image folders; converted to CBZ with `ComicInfo.xml`, filed as `Series\Series - T01 - Title.cbz`. |
| 📚 **Web library** | Home, series and book pages with covers, summaries and authors, search, metadata editing, built-in reader. |
| 📱 **Android app** | Online or offline reading, synced progress, sharp zoom, double pages, manga, webtoon. |
| ✨ **Scan enhancement** | Removes compression artefacts and low-resolution blur while preserving the original line work, on an NVIDIA GPU, with a before/after preview on a few pages before processing the book. |
| 🛡️ **Nothing gets lost** | 30-day trash, originals kept, full history, a unique identifier per book. |

## Install

1. **Download** `NineReader-Setup-1.0.0.exe` from the [latest release](https://github.com/Redcat468/NineReader/releases/latest) and run it. It installs for your account, without admin rights (Windows SmartScreen may warn you: the installer is not signed).
2. **The first-launch wizard** opens in your browser: language, library folder, your administrator profile and PIN, PC check (and enhancement-module install if your GPU allows it), Claude Code add-on, tablets.
3. **On the tablet**, scan the QR code shown by the wizard to install the app straight from your server, then pair it (details below).

NineReader then lives in the **system tray**: the icon starts the server with Windows, restarts it if it stops, and lets you open, restart or stop it. Your settings and database live in `%LOCALAPPDATA%\NineReader` and survive updates; your library stays where you put it.

### Get the Android app

NineReader is not on the Play Store: the app is distributed as an APK, straight from your server or from GitHub. Pick one of these:

1. **Easiest: from your server.** The first-launch wizard, and **Manage → Devices** afterwards, show a **QR code**. Scan it with the tablet: the APK downloads straight from your NineReader server, over your local network.
2. **From GitHub.** Download `NineReader-<version>.apk` from the [latest release](https://github.com/Redcat468/NineReader/releases/latest).
3. **With [Obtainium](https://github.com/ImranR98/Obtainium)** (optional, automatic updates from GitHub releases): add `https://github.com/Redcat468/NineReader`.

Then:

1. When Android asks, allow **"Install unknown apps"** for your browser or file manager. This is normal for any app installed outside the Play Store; you can turn the permission off again afterwards.
2. Open NineReader on the same Wi-Fi as the server: it finds the server by itself.
3. Enter the **6-digit pairing code** generated in **Manage → Devices**.
4. Pick your profile and enter your PIN. That's it.

**Updates:** the app updates itself from your server (**Settings → update available**); the server ships the APK that matches its own version.
**Requirements:** Android 10 or newer. Designed for tablets, works on phones too.

## Server side: the web interface

The server (port 8420) is the only one touching the files. Its interface presents your library the way a bookshop would; it is for reading and, for administrators, managing.

<table>
  <tr>
    <td width="50%"><img src="docs/captures/web-bibliotheque.jpg" alt="Library"><br><sub><b>Library</b>: every series, genre filters, sort by name, date or year.</sub></td>
    <td width="50%"><img src="docs/captures/web-serie.jpg" alt="Series page"><br><sub><b>Series</b>: summary, authors, books in order, continue reading.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/captures/web-album.jpg" alt="Book page"><br><sub><b>Book</b>: full metadata, running tasks with time remaining.</sub></td>
    <td><img src="docs/captures/web-lecteur.jpg" alt="Web reader"><br><sub><b>Reader</b>: keyboard, click or swipe; preloaded pages; enhanced / original toggle.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/captures/web-inbox.jpg" alt="Inbox"><br><sub><b>Inbox</b>: drag and drop, manual import, or live Claude Code identification.</sub></td>
    <td><img src="docs/captures/web-gestion.jpg" alt="Manage"><br><sub><b>Manage</b>: tasks, trash, originals, maintenance, users, devices, history, settings.</sub></td>
  </tr>
</table>

### The Claude Code add-on (optional)

- Every file dropped in the inbox is identified: series, volume, title, authors, publisher, year, genres, summary; doubtful cases are set aside for review.
- It uses the **official Claude Code** program, installed and signed in by you with **your own Claude subscription** (Pro or Max). Manage → Settings → Import detects it, installs it (Anthropic's official installer) and opens the sign-in window on the server PC.
- NineReader **never sees or stores** your credentials and **never uses an API key**: `ANTHROPIC_*` variables are removed from the environment of every call.
- Without it, manual import does everything else.

### Files that never get lost

Every book carries a **unique identifier** stored in the zip comment: renaming or moving a file loses neither its progress nor its metadata. Every deletion goes through a 30-day trash, and every operation is logged in the history.

## Client side: the Android app

Designed for tablets, in Kotlin and Jetpack Compose, with one aim: the best possible reading conditions. Pair it with the server using a code, pick your profile, then take your books anywhere.

<table>
  <tr>
    <td width="50%"><img src="docs/captures/android-accueil.jpg" alt="Android home"><br><sub><b>Home</b>: discover, continue reading, recently added.</sub></td>
    <td width="50%"><img src="docs/captures/android-biblio.jpg" alt="Android library"><br><sub><b>Library</b>: search, unread / in progress / read / on this tablet filters, genres.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/captures/android-serie.jpg" alt="Android series"><br><sub><b>Series</b>: continue in one tap, download books for offline reading.</sub></td>
    <td><img src="docs/captures/android-album.jpg" alt="Android book"><br><sub><b>Book</b>: full details, progress, download.</sub></td>
  </tr>
</table>

<table>
  <tr>
    <td width="50%"><img src="docs/captures/android-lecteur.jpg" alt="Android reader"><br><sub><b>The reader</b>: full-screen page, margins cropped automatically, UI hidden.</sub></td>
    <td width="50%"><img src="docs/captures/android-reglages-lecteur.jpg" alt="Reader settings"><br><sub><b>Its settings</b>: pages, manga, vertical or webtoon; fit, tap zones, double-tap zoom, background, rotation, warm filter. Can be saved per series.</sub></td>
  </tr>
</table>

- **Sharp at every zoom level** (up to ×6): the visible area is re-read at full resolution from the original file.
- **Less moiré** on print screens when the page is scaled down.
- **Offline, like a stack of books in your suitcase**: downloaded books read without any network; progress syncs when you're back home.

## The scan-enhancement module

Optional, for an NVIDIA GPU (4 GB of video memory or more). Many digitized comics carry the scars of compression: JPEG blocks, mosquito noise around the lines, banding in flat colours and gradients, the blur of low-resolution scans. The module is designed to **preserve the original line work as faithfully as possible while removing those artefacts**. It restores; it does not repaint, redraw or apply an "AI style".

It blends two models, **IllustrationJaNai V3** (faithful to the drawing) and **Real-ESRGAN animevideov3** (bolder lines), and a strength slider lets you decide how far to go.

<p align="center">
  <img src="docs/captures/before-after.jpg" alt="Before / after enhancement" width="900"><br>
  <sub>Detail of a <i>Little Nemo</i> page (1907): low-resolution, compressed scan on the left (reduced for the example), restored version on the right.</sub>
</p>

- **Install**: offered by the wizard if your PC is compatible, or from Manage → Settings (≈ 4 GB: PyTorch CUDA + SHA-256-verified models).
- **Use**: a few test pages to choose the strength, then the book is processed in the background (≈ 2–3 s per page on an RTX 4060).
- **Undo**: the original is kept; the web reader can switch between both versions, and "Remove enhancement" puts the original back.
- **Licences**: IllustrationJaNai is non-commercial (CC BY-NC-SA 4.0), Real-ESRGAN is BSD-3. Models are downloaded at install time, not distributed with NineReader.

## How it works

```mermaid
flowchart LR
    subgraph PC["Windows PC (local network)"]
        TRAY["Tray icon"] -. starts, watches .-> SRV
        IN["_INBOX<br>loose files"] --> ING["Manual import<br>or Claude Code"]
        ING --> LIB[("Library<br>CBZ + ComicInfo.xml")]
        SRV["NineReader server<br>FastAPI · SQLite · :8420"] <--> LIB
        SRV -. on demand .-> ENH["Enhancement module<br>PyTorch CUDA · :8421"]
    end
    SRV <--> WEB["Browser<br>profile + PIN"]
    SRV <--> APP["Android tablet<br>profile + PIN, offline"]
```

## Development

Requirements: Windows, Python 3.12, Node.js 22, JDK 21 (for the app), 7-Zip (for CBR/RAR).

```powershell
git clone https://github.com/Redcat468/NineReader.git
cd NineReader
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt -r requirements-dev.txt
cd web; npm ci; npm run build; cd ..
scripts\NineReader.cmd                            # tray icon + server on :8420
.venv\Scripts\python -m pytest -q tests           # tests
cd web; npm run dev                               # UI with hot reload
```

In development mode, `config.json` and `data/` stay in the project folder. Tests never touch a real library: `tests/conftest.py` recreates a synthetic library in `C:\Temp\nrtest` and refuses to start if the configuration points elsewhere.

```powershell
cd android
.\gradlew.bat :app:installSideloadDebug           # "NineReader dev" test build
```

Release builds: `packaging/windows/` (Inno Setup installer with embedded Python) and `.github/workflows/release.yml` (a `vX.Y.Z` tag builds the installer, the APK and the AAB, and publishes the release).

<details>
<summary><b>Repository layout</b></summary>

```
server/      FastAPI API, users, file management, SQLite, setup wizard, Claude Code add-on
tri/         identification script + prompt
web/         SvelteKit interface (npm run build → web/build, served by the server)
android/     Android app
enhance/     enhancement module (installed and run separately)
tray/        system-tray icon
packaging/   Windows installer
site/        GitHub Pages website
tests/       tests (synthetic library in C:\Temp\nrtest)
docs/        screenshots, specification
```

</details>

## License

NineReader is free software under the **GNU GPL v3.0** (see [LICENSE](LICENSE)); third-party components are listed in [THIRD_PARTY.md](THIRD_PARTY.md).
NineReader provides no works: it is meant for reading your own digitized copies, within the private-copy exception.

<p align="center"><sub>The comics shown in the screenshots are public-domain works; credits in <a href="docs/CREDITS.md">docs/CREDITS.md</a>.</sub></p>
