"""Construit l'installeur Windows de NineReader.

    python packaging/windows/build.py [--apk chemin/vers/app.apk] [--sans-installeur]

1. assemble build/windows/NineReader/ :
   - runtime\\        Python 3.12 complet (python-build-standalone), avec venv et pip, + requirements.txt
   - server\\ tri\\ enhance\\ tray\\ assets\\ web\\build\\ VERSION LICENSE config.example.json
   - tools\\          7-Zip (7z.exe + 7z.dll + licence) pour les CBR / RAR / 7z
   - apk\\            APK Android livré avec l'installeur (option --apk)
   - installed        marqueur : données dans %LOCALAPPDATA%\\NineReader (voir server/config.py)
   - NineReader.ico   icône générée depuis assets/logo/ninereader-logo.png
2. compile packaging/windows/NineReader.iss avec Inno Setup 6 (ISCC.exe)
   → build/windows/NineReader-Setup-<version>.exe

Tous les téléchargements sont épinglés (version + SHA-256) et gardés en cache dans build/windows/cache.
Jamais copiés : config.json, data/, keystore.properties, *.jks (secrets / données de l'utilisateur).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent.parent
SORTIE = RACINE / "build" / "windows"
ASSEMBLAGE = SORTIE / "NineReader"
CACHE = SORTIE / "cache"

# --------------------------------------------------------------------------- versions épinglées
# Python : https://github.com/astral-sh/python-build-standalone/releases (archive « install_only », non strippée :
# garde venv, pip, ensurepip, les en-têtes et les .pdb inutiles sont absents de cette variante).
PYTHON_URL = ("https://github.com/astral-sh/python-build-standalone/releases/download/20261215/"
              "cpython-3.12.16%2B20261215-x86_64-pc-windows-msvc-install_only.tar.gz")
PYTHON_SHA256 = "b5bd28026facbca690b9bd546d98e638a1fa9351298de0896f0d31073c4e7a81"

# 7-Zip 26.06 x64 : installeur officiel (archive 7z auto-extractible) ouvert avec 7zr.exe de la même version.
# 7zr.exe est pris sur le dépôt GitHub officiel (ip7z/7zip) car https://www.7-zip.org/a/7zr.exe n'est pas versionné.
SEVENZIP_URL = "https://www.7-zip.org/a/7z2606-x64.exe"
SEVENZIP_SHA256 = "9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec"
SEVENZR_URL = "https://github.com/ip7z/7zip/releases/download/26.06/7zr.exe"
SEVENZR_SHA256 = "e80db2dad715a6c5adabe292d31ed54e11f4e9b99ca349827b50573b175891bc"

ISCC_CANDIDATS = [Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Inno Setup 6" / "ISCC.exe",
                  Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Inno Setup 6" / "ISCC.exe",
                  Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe"]

# --------------------------------------------------------------------------- contenu copié
DOSSIERS_CODE = ["server", "tri", "enhance", "tray", "assets"]
FICHIERS_RACINE = ["VERSION", "LICENSE", "config.example.json"]
EXCLUS = shutil.ignore_patterns("__pycache__", "*.pyc", "*.log", ".venv", "models", ".installed", "data",
                                "config.json", "keystore.properties", "*.jks", ".pytest_cache")


def etape(texte: str) -> None:
    print(f"\n== {texte}", flush=True)


def sha256(fichier: Path) -> str:
    h = hashlib.sha256()
    with open(fichier, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def telecharger(url: str, empreinte: str) -> Path:
    """Télécharge (ou reprend du cache) un fichier et vérifie son SHA-256."""
    CACHE.mkdir(parents=True, exist_ok=True)
    nom = url.rsplit("/", 1)[1].replace("%2B", "+")
    dest = CACHE / nom
    if dest.exists() and sha256(dest) == empreinte:
        print(f"   (cache) {nom}")
        return dest
    print(f"   téléchargement {url}")
    tmp = dest.with_suffix(dest.suffix + ".part")
    curl = shutil.which("curl.exe") or shutil.which("curl")
    if curl:
        # curl de Windows utilise le magasin de certificats du système (proxy / antivirus d'entreprise compris)
        subprocess.run([curl, "-fsSL", "--retry", "3", "-A", "NineReader-build", "-o", str(tmp), url], check=True)
    else:
        requete = urllib.request.Request(url, headers={"User-Agent": "NineReader-build"})
        with urllib.request.urlopen(requete, timeout=120) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f)
    recu = sha256(tmp)
    if recu != empreinte:
        tmp.unlink(missing_ok=True)
        sys.exit(f"SHA-256 inattendu pour {nom}\n  attendu {empreinte}\n  reçu    {recu}")
    os.replace(tmp, dest)
    return dest


def lancer(*cmd, **kw) -> None:
    print("   $ " + " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kw)


# --------------------------------------------------------------------------- étapes
def python_embarque() -> Path:
    etape("Python embarqué (python-build-standalone)")
    archive = telecharger(PYTHON_URL, PYTHON_SHA256)
    runtime = ASSEMBLAGE / "runtime"
    with tarfile.open(archive) as tar:
        # l'archive contient un dossier « python/ » : on le renomme en runtime/
        tar.extractall(ASSEMBLAGE, filter="data")
    (ASSEMBLAGE / "python").rename(runtime)
    # inutile pour NineReader et lourd : la suite de tests de CPython (si présente)
    for inutile in ("Lib/test", "Lib/idlelib/idle_test", "Lib/tkinter/test"):
        shutil.rmtree(runtime / inutile, ignore_errors=True)
    for symboles in runtime.rglob("*.pdb"):   # symboles de débogage (≈ 60 Mo)
        symboles.unlink()
    python = runtime / "python.exe"
    env = {**os.environ, "PYTHONNOUSERSITE": "1", "PIP_DISABLE_PIP_VERSION_CHECK": "1"}
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    etape("Dépendances (requirements.txt) dans le runtime")
    lancer(python, "-I", "-m", "pip", "install", "--no-warn-script-location", "--no-cache-dir",
           "-r", RACINE / "requirements.txt", env=env)
    lancer(python, "-I", "-c", "import venv, ensurepip, fastapi, uvicorn, fitz, PIL, psutil, pystray; print('   runtime OK')",
           env=env)
    return python


def copier_code() -> None:
    etape("Code et interface web")
    for d in DOSSIERS_CODE:
        shutil.copytree(RACINE / d, ASSEMBLAGE / d, ignore=EXCLUS)
    web = RACINE / "web" / "build"
    if not (web / "index.html").exists():
        sys.exit("web/build absent : lancer d'abord « npm ci && npm run build » dans web/")
    shutil.copytree(web, ASSEMBLAGE / "web" / "build", ignore=EXCLUS)
    for f in FICHIERS_RACINE:
        if (RACINE / f).exists():
            shutil.copy2(RACINE / f, ASSEMBLAGE / f)
    # garde-fou : aucun secret ni donnée utilisateur dans l'installeur
    interdits = [p for motif in ("config.json", "keystore.properties", "*.jks", "*.keystore")
                 for p in ASSEMBLAGE.rglob(motif) if "runtime" not in p.relative_to(ASSEMBLAGE).parts]
    if interdits:
        sys.exit(f"Fichiers interdits dans l'assemblage : {interdits}")
    # marqueur « version installée » : server/config.py et tray placent alors les données dans %LOCALAPPDATA%
    (ASSEMBLAGE / "installed").write_bytes(b"")


def sept_zip() -> None:
    etape("7-Zip (tools)")
    installeur = telecharger(SEVENZIP_URL, SEVENZIP_SHA256)
    sevenzr = telecharger(SEVENZR_URL, SEVENZR_SHA256)
    tmp = SORTIE / "7z-extrait"
    shutil.rmtree(tmp, ignore_errors=True)
    lancer(sevenzr, "x", "-y", f"-o{tmp}", installeur, stdout=subprocess.DEVNULL)
    outils = ASSEMBLAGE / "tools"
    outils.mkdir()
    for nom, dest in (("7z.exe", "7z.exe"), ("7z.dll", "7z.dll"), ("License.txt", "7-Zip-License.txt")):
        shutil.copy2(tmp / nom, outils / dest)
    shutil.rmtree(tmp, ignore_errors=True)


def apk(chemin: Path, version_code: int | None, version_nom: str | None) -> None:
    etape(f"APK Android ({chemin.name})")
    if not chemin.exists():
        sys.exit(f"APK introuvable : {chemin}")
    # métadonnées Gradle (output-metadata.json à côté de l'APK) si disponibles
    meta_fichier = chemin.with_name("output-metadata.json")
    if meta_fichier.exists() and (version_code is None or version_nom is None):
        meta = json.loads(meta_fichier.read_text(encoding="utf-8"))["elements"][0]
        version_code = version_code if version_code is not None else int(meta["versionCode"])
        version_nom = version_nom or meta["versionName"]
    if version_code is None:   # même règle que Gradle : nombre de commits
        r = subprocess.run(["git", "rev-list", "--count", "HEAD"], cwd=RACINE, capture_output=True, text=True)
        version_code = int(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip().isdigit() else 1
    version_nom = version_nom or lire_version()
    dest = ASSEMBLAGE / "apk"
    dest.mkdir()
    shutil.copy2(chemin, dest / "ninereader.apk")
    # même format que scripts/publier_apk.py (lu par server/app.py)
    (dest / "version.json").write_text(json.dumps({"versionCode": version_code, "versionName": version_nom, "notes": ""},
                                                  ensure_ascii=False), encoding="utf-8")
    print(f"   NineReader {version_nom} ({version_code})")


def icone(python: Path) -> Path:
    """Icône multi-tailles générée avec le Pillow du runtime (aucune dépendance sur la machine de build)."""
    etape("Icône")
    ico = ASSEMBLAGE / "NineReader.ico"
    script = (
        "import sys\n"
        "from PIL import Image\n"
        "img = Image.open(sys.argv[1]).convert('RGBA')\n"
        "cote = max(img.size)\n"
        "carre = Image.new('RGBA', (cote, cote), (0, 0, 0, 0))   # carré transparent : logo non déformé\n"
        "carre.paste(img, ((cote - img.width) // 2, (cote - img.height) // 2))\n"
        "carre.save(sys.argv[2], sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])\n"
    )
    lancer(python, "-I", "-c", script, RACINE / "assets" / "logo" / "ninereader-logo.png", ico)
    return ico


def iscc() -> Path:
    for c in ISCC_CANDIDATS:
        if c.exists():
            return c
    trouve = shutil.which("ISCC") or shutil.which("iscc")
    if trouve:
        return Path(trouve)
    sys.exit("Inno Setup 6 introuvable (ISCC.exe). Installer : https://jrsoftware.org/isdl.php ou « choco install innosetup »")


def installeur(version: str) -> Path:
    etape("Installeur Inno Setup")
    lancer(iscc(), "/Q", f"/DAppVersion={version}", f"/DSourceDir={ASSEMBLAGE}", f"/DOutputDir={SORTIE}",
           ICI / "NineReader.iss")
    sortie = SORTIE / f"NineReader-Setup-{version}.exe"
    print(f"   {sortie} ({sortie.stat().st_size / 1e6:.1f} Mo)")
    return sortie


def lire_version() -> str:
    return (RACINE / "VERSION").read_text(encoding="utf-8").strip()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apk", type=Path, help="APK sideload à livrer avec le serveur (servi aux tablettes)")
    ap.add_argument("--apk-version-code", type=int, help="versionCode de l'APK (sinon output-metadata.json ou git)")
    ap.add_argument("--apk-version-name", help="versionName de l'APK (sinon output-metadata.json ou VERSION)")
    ap.add_argument("--sans-installeur", action="store_true", help="assembler seulement, sans compiler l'installeur")
    args = ap.parse_args()
    for flux in (sys.stdout, sys.stderr):   # console Windows en cp1252 : pas d'erreur sur les accents / flèches
        flux.reconfigure(encoding="utf-8", errors="replace")

    if sys.platform != "win32":
        sys.exit("Ce script construit l'installeur Windows : à lancer sous Windows.")
    version = lire_version()
    print(f"NineReader {version} → {ASSEMBLAGE}")
    if ASSEMBLAGE.exists():
        shutil.rmtree(ASSEMBLAGE)
    ASSEMBLAGE.mkdir(parents=True)

    python = python_embarque()
    copier_code()
    sept_zip()
    if args.apk:
        apk(args.apk.resolve(), args.apk_version_code, args.apk_version_name)
    icone(python)
    if not args.sans_installeur:
        installeur(version)


if __name__ == "__main__":
    main()
