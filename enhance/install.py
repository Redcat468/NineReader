"""Installation du module d'amélioration (Windows + carte NVIDIA).

Lancé par le serveur (Gestion → Réglages) ou à la main :
    py -3.12 enhance\\install.py

Crée enhance\\.venv (PyTorch CUDA, ≈ 4 Go), télécharge les deux modèles (vérifiés par SHA-256)
puis fait un essai sur le GPU. Chaque étape est annoncée sur stdout par une ligne JSON
{"step", "progress", "message"} que le serveur affiche.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
DONNEES = Path(os.environ.get("NINEREADER_MODULE_DIR") or ICI)   # environnement + modèles (voir server/config.py)
DONNEES.mkdir(parents=True, exist_ok=True)
VENV = DONNEES / ".venv"
PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
MODELES = DONNEES / "models"
MARQUEUR = DONNEES / ".installed"

# (index PyTorch, versions) : du plus récent au plus compatible avec les vieux pilotes
TORCH = [("cu130", "torch==2.14.1 torchvision==0.29.1"), ("cu128", "torch torchvision")]
DEPENDANCES = ["spandrel==0.4.2", "safetensors", "einops", "numpy", "pillow", "fastapi", "uvicorn"]

TELECHARGEMENTS = [
    {"fichier": "realesr-animevideov3.pth",
     "url": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-animevideov3.pth",
     "sha256": "b8a8376811077954d82ca3fcf476f1ac3da3e8a68a4f4d71363008000a18b75d"},
    {"fichier": "2x_IllustrationJaNai_V3detail_FDAT_M_unshuffle_40k_fp16.safetensors",
     "url": "https://github.com/the-database/MangaJaNai/releases/download/3.0.0/IllustrationJaNai_V3detail.zip",
     "membre": "2x_IllustrationJaNai_V3detail_FDAT_M_unshuffle_40k_fp16.safetensors",
     "sha256": "8ff2ba0b970e6939f3711077f5260fcded16b8388a939a27f153c687ff5da3e0"},
]


def dire(etape: str, progres: float, message: str) -> None:
    print(json.dumps({"step": etape, "progress": round(progres, 3), "message": message}, ensure_ascii=False), flush=True)


def lancer(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode:
        raise RuntimeError(f"{' '.join(cmd[:4])}… a échoué :\n{(r.stderr or r.stdout)[-1500:]}")


def sha256(f: Path) -> str:
    h = hashlib.sha256()
    with open(f, "rb") as fp:
        for bloc in iter(lambda: fp.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def telecharger(url: str, dest: Path, debut: float, fin: float, libelle: str) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "NineReader-installer"})
    with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        lu = 0
        dernier = -1
        while bloc := r.read(1 << 20):
            f.write(bloc)
            lu += len(bloc)
            if total:
                pc = int(lu * 100 / total)
                if pc != dernier and pc % 5 == 0:
                    dernier = pc
                    dire("modeles", debut + (fin - debut) * lu / total, f"{libelle} : {lu >> 20} / {total >> 20} Mo")


def pip_suivi(cmd: list[str], debut: float, fin: float, attendu: float, libelle: str) -> None:
    """pip avec sa barre de progression « raw » : on traduit les octets reçus en avancement."""
    p = subprocess.Popen(cmd + ["--progress-bar", "raw"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding="utf-8", errors="replace",
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    termine, courant, dernier, sortie = 0, 0, -1.0, []
    for ligne in p.stdout:
        ligne = ligne.strip()
        sortie.append(ligne)
        if ligne.startswith("Progress ") and " of " in ligne:
            try:
                lu, total = (int(x) for x in ligne[9:].split(" of "))
            except ValueError:
                continue
            courant = lu
            if lu >= total:
                termine, courant = termine + total, 0
            fait = termine + courant
            pr = debut + (fin - debut) * min(1.0, fait / attendu)
            if pr - dernier >= 0.002:
                dernier = pr
                dire("torch", pr, f"{libelle} : {fait / 1e9:.2f} Go téléchargés")
        elif ligne.startswith("Installing collected packages"):
            dire("torch", fin, f"{libelle} : installation (une à deux minutes)")
    if p.wait():
        raise RuntimeError(f"{' '.join(cmd[:4])}… a échoué :\n" + "\n".join(sortie[-25:])[-1500:])


def installer_python() -> None:
    if not PY.exists():
        dire("venv", 0.02, "Création de l'environnement Python")
        lancer([sys.executable, "-m", "venv", str(VENV)])
    lancer([str(PY), "-m", "pip", "install", "-q", "--upgrade", "pip"])
    erreur = None
    for i, (index, paquets) in enumerate(TORCH):
        dire("torch", 0.05, f"Téléchargement de PyTorch CUDA ({index}, ≈ 3 Go, plusieurs minutes)")
        try:
            pip_suivi([str(PY), "-m", "pip", "install", *paquets.split(),
                       "--index-url", f"https://download.pytorch.org/whl/{index}"], 0.05, 0.50, 3.0e9, "PyTorch CUDA")
            break
        except RuntimeError as e:
            erreur = e
    else:
        raise RuntimeError(f"Impossible d'installer PyTorch CUDA : {erreur}")
    # les autres dépendances ne doivent pas remplacer le PyTorch CUDA par la version CPU de PyPI
    versions = subprocess.run([str(PY), "-c", "import torch, torchvision; print(torch.__version__); print(torchvision.__version__)"],
                              capture_output=True, text=True).stdout.split()
    contraintes = Path(tempfile.gettempdir()) / "ninereader-contraintes.txt"
    contraintes.write_text(f"torch=={versions[0]}\ntorchvision=={versions[1]}\n")
    dire("deps", 0.55, "Installation des dépendances")
    lancer([str(PY), "-m", "pip", "install", "-q", *DEPENDANCES, "-c", str(contraintes)])


def installer_modeles() -> None:
    MODELES.mkdir(exist_ok=True)
    for i, t in enumerate(TELECHARGEMENTS):
        dest = MODELES / t["fichier"]
        debut, fin = 0.6 + 0.15 * i, 0.6 + 0.15 * (i + 1)
        if dest.exists() and sha256(dest) == t["sha256"]:
            continue
        with tempfile.TemporaryDirectory() as d:
            brut = Path(d) / "telechargement"
            telecharger(t["url"], brut, debut, fin, t["fichier"].split("_")[0] if "membre" in t else "Real-ESRGAN")
            if "membre" in t:
                with zipfile.ZipFile(brut) as z, z.open(t["membre"]) as src, open(dest, "wb") as out:
                    shutil.copyfileobj(src, out)
            else:
                shutil.move(str(brut), dest)
        if sha256(dest) != t["sha256"]:
            dest.unlink(missing_ok=True)
            raise RuntimeError(f"Empreinte invalide pour {t['fichier']} (téléchargement corrompu ?)")


def essai() -> str:
    dire("essai", 0.92, "Essai sur la carte graphique")
    code = ("import sys; sys.path.insert(0, r'%s'); import recette, torch; from PIL import Image; "
            "assert torch.cuda.is_available(), 'CUDA indisponible'; "
            "v = recette.variantes(Image.new('RGB', (64, 96), 'white')); assert v; print(recette.appareil())") % ICI
    r = subprocess.run([str(PY), "-c", code], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("Essai échoué : " + (r.stderr or r.stdout)[-800:])
    return r.stdout.strip().splitlines()[-1]


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # le serveur lit la sortie en UTF-8
    try:
        installer_python()
        installer_modeles()
        gpu = essai()
        MARQUEUR.write_text(json.dumps({"device": gpu}), encoding="utf-8")
        dire("fini", 1.0, f"Module installé ({gpu})")
        return 0
    except Exception as e:
        dire("erreur", 0, str(e))
        return 1


if __name__ == "__main__":
    sys.exit(main())
