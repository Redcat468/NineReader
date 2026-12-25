<p align="center">
  <img src="assets/logo/ninereader-logo.png" alt="NineReader" width="150">
</p>

<h1 align="center">NineReader</h1>

<p align="center">
  <strong>Your comics, at home.</strong><br>
  A home comics-library server that files and enhances your books,<br>
  and an Android app to read them on your tablet, online or offline.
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

> The screenshots show the French interface; NineReader is available in English and French.

---

## Philosophy

1. **A server at home, for your local network only.** Nothing leaves the house: no online account, no telemetry. The server is not designed to be exposed to the Internet.
2. **Tablets sync when they are home.** When the app opens on your Wi-Fi, the tablet fetches what's new, sends your reading progress and downloads the books you picked. Elsewhere, you read what's downloaded; progress is sent when you're back.
3. **The app manages the files.** Every book gets a stable identifier written inside the archive; NineReader files, renames, trashes and keeps originals. You never touch the folders by hand again.
4. **Two ways to bring a book in:** manual import (you fill in series, volume, title) or automatic identification with **Claude Code**, an optional add-on that uses your own Claude subscription.
5. **Private copy.** NineReader provides, searches for and downloads no works. It is meant for reading your own digitized copies, within the private-copy exception.

## At a glance

| | |
|---|---|
| 👥 **Profiles** | Each reader has their own progress; PIN sign-in on the web and on the tablet. Administrators and readers. |
| 🗂️ **Import** | Drop CBZ, CBR, CB7, PDF, ZIP, RAR or image folders; converted to CBZ with `ComicInfo.xml`, filed as `Series\Series - T01 - Title.cbz`. |
| 📚 **Web library** | Home, series, book pages, search, metadata editing, built-in reader. |
| 📱 **Android app** | Online or offline reading, synced progress, sharp zoom, double pages, manga, webtoon. |
| ✨ **Scan enhancement** | AI upscaling on an NVIDIA GPU, with a before/after preview on a few pages before processing the book. |
| 🛡️ **Nothing gets lost** | 30-day trash, originals kept, full history, a unique identifier per book. |

## Install

1. **Download** `NineReader-Setup-1.0.0.exe` from the [latest release](https://github.com/Redcat468/NineReader/releases/latest) and run it. It installs for your account, without admin rights (Windows SmartScreen may warn you: the installer is not signed).
2. **The first-launch wizard** opens in your browser: language, library folder, your administrator profile and PIN, PC check (and enhancement-module install if your GPU allows it), Claude Code add-on, tablets.
3. **On the tablet**, install the app (Play Store, or the APK through the QR code shown by the wizard). On the same Wi-Fi it finds the server; enter the pairing code, pick your profile, done.

NineReader then lives in the **system tray**: the icon starts the server with Windows, restarts it if it stops, and lets you open, restart or stop it. Your settings and database live in `%LOCALAPPDATA%\NineReader` and survive updates; your library stays where you put it.

## Server side: the web interface

The server (port 8420) is the only one touching the files. Its interface is for reading and, for administrators, managing.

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

Designed for tablets, in Kotlin and Jetpack Compose. Pair it with the server using a code, pick your profile, then read anywhere.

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
- **Offline**: downloaded books read without network; progress syncs when you're back.

## The scan-enhancement module

Optional, for an NVIDIA GPU (4 GB of video memory or more). It brings sharpness back to low-resolution scans by blending two models, **IllustrationJaNai V3** (faithful to the drawing) and **Real-ESRGAN animevideov3** (bolder lines), with a strength slider.

<p align="center">
  <img src="docs/captures/avant-apres.jpg" alt="Before / after enhancement" width="900"><br>
  <sub>Page detail: original scan on the left, enhanced version on the right.</sub>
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

<p align="center"><sub>Covers and pages visible in the screenshots belong to their respective authors and publishers; they are shown only to illustrate the software.</sub></p>
