# Third-party software / Logiciels tiers

NineReader is distributed under the **GNU General Public License v3.0** (see `LICENSE`).
It relies on the following open-source components, each under its own licence.
*NineReader est distribué sous licence GNU GPL v3.0 et s'appuie sur les composants libres ci-dessous, chacun sous sa propre licence.*

## Server (Windows installer) / Serveur

| Component | Licence |
|---|---|
| CPython 3.12 (python-build-standalone) | PSF License |
| FastAPI | MIT |
| Starlette | BSD-3-Clause |
| Uvicorn | BSD-3-Clause |
| httpx | BSD-3-Clause |
| python-multipart | Apache-2.0 |
| Pillow | MIT-CMU (HPND) |
| **PyMuPDF** | **AGPL-3.0** (or Artifex commercial licence) |
| pyftpdlib | MIT |
| python-zeroconf | LGPL-2.1-or-later |
| pystray | LGPL-3.0 |
| psutil | BSD-3-Clause |
| 7-Zip (`7z.exe`, `7z.dll`) | GNU LGPL-2.1-or-later + BSD-3-Clause; the RAR decoder is under the unRAR licence restriction (extraction only) |

**About PyMuPDF (AGPL-3.0):** PyMuPDF is used, unmodified, to read PDF comics. Section 13 of the GPL-3.0
explicitly allows combining GPL-3.0 code with AGPL-3.0 code; the PyMuPDF part remains under the AGPL-3.0.
Its source is available at https://github.com/pymupdf/PyMuPDF.

## Enhancement module (optional, downloaded at install time) / Module d'amélioration

Installed on demand on the user's PC; **not redistributed** by NineReader.

| Component | Licence |
|---|---|
| PyTorch, torchvision | BSD-3-Clause |
| spandrel | MIT |
| safetensors | Apache-2.0 |
| einops | MIT |
| NumPy | BSD-3-Clause |
| Real-ESRGAN model `realesr-animevideov3` | BSD-3-Clause |
| IllustrationJaNai V3 model (MangaJaNai project) | CC BY-NC-SA 4.0 (non-commercial) — https://github.com/the-database/MangaJaNai |

## Web interface / Interface web

| Component | Licence |
|---|---|
| Svelte, SvelteKit | MIT |
| Vite | MIT |
| Tailwind CSS | MIT |
| Lucide icons | ISC |
| qrcode-generator | MIT |
| Bricolage Grotesque, Inter (fonts) | SIL Open Font License 1.1 |

## Android app / Application Android

| Component | Licence |
|---|---|
| Kotlin, kotlinx.coroutines, kotlinx.serialization | Apache-2.0 |
| AndroidX (Compose, Material 3, Navigation 3, Room, WorkManager, DataStore, Lifecycle, SplashScreen) | Apache-2.0 |
| Coil | Apache-2.0 |
| OkHttp, Retrofit | Apache-2.0 |
| Telephoto | Apache-2.0 |
| MaterialKolor | MIT |

## Optional external tool / Outil externe facultatif

**Claude Code** (Anthropic) is *not* bundled. When the user enables the "identification by Claude Code" add-on,
NineReader runs the user's own, unmodified `claude` program, installed with Anthropic's official installer and
signed in with the user's own Claude subscription. NineReader never sees or stores these credentials.
Claude Code is subject to Anthropic's terms: https://code.claude.com/docs/en/legal-and-compliance
