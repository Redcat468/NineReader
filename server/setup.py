"""Premier lancement : langue, matériel, réseau (l'assistant web /setup s'appuie dessus)."""
from __future__ import annotations

import json
import os
import platform
import shutil
import socket
import subprocess

from .config import BIBLIO, CFG, DATA, FICHIER_CONFIG, INSTALLE, VERSION

SANS_FENETRE = 0x08000000 if os.name == "nt" else 0
LANGUES = ("fr", "en")
VRAM_MIN_MO = 4096


def langue() -> str:
    return CFG.get("langue") if CFG.get("langue") in LANGUES else "fr"


def _ecrire_config(**champs) -> None:
    cfg = json.loads(FICHIER_CONFIG.read_text(encoding="utf-8")) if FICHIER_CONFIG.exists() else {}
    cfg.update(champs)
    FICHIER_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = FICHIER_CONFIG.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, FICHIER_CONFIG)
    CFG.update(champs)


def definir_langue(l: str) -> None:
    _ecrire_config(langue=l if l in LANGUES else "fr")


def etat() -> dict:
    return {"lang": langue(), "library": CFG.get("bibliotheque") or None, "library_path": str(BIBLIO),
            "library_ok": bool(CFG.get("bibliotheque")) and BIBLIO.is_dir(), "version": VERSION, "installed": INSTALLE}


def _gpu() -> list[dict]:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return []
    try:
        r = subprocess.run([exe, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=15, creationflags=SANS_FENETRE)
    except (OSError, subprocess.TimeoutExpired):
        return []
    gpus = []
    for l in r.stdout.splitlines():
        p = [x.strip() for x in l.split(",")]
        if len(p) >= 3:
            gpus.append({"name": p[0], "vram_mb": int(float(p[1] or 0)), "driver": p[2], "vendor": "NVIDIA"})
    return gpus


def _processeur() -> str:
    if os.name == "nt":
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor).Name"],
                               capture_output=True, text=True, timeout=15, creationflags=SANS_FENETRE)
            if r.stdout.strip():
                return r.stdout.strip().splitlines()[0]
        except (OSError, subprocess.TimeoutExpired):
            pass
    return platform.processor() or platform.machine()


def materiel() -> dict:
    import psutil
    disque = BIBLIO if BIBLIO.exists() else DATA
    libre = shutil.disk_usage(disque)
    gpus = _gpu()
    meilleur = max(gpus, key=lambda g: g["vram_mb"], default=None)
    if os.name != "nt":
        reco, raison = False, "Le module d'amélioration n'existe pour l'instant que sous Windows."
    elif not meilleur:
        reco, raison = False, "Aucune carte graphique NVIDIA détectée : le module d'amélioration a besoin de CUDA."
    elif meilleur["vram_mb"] < VRAM_MIN_MO:
        reco, raison = False, f"{meilleur['name']} : {round(meilleur['vram_mb'] / 1024)} Go de mémoire vidéo, il en faut au moins 4."
    elif libre.free < 8e9:
        reco, raison = False, "Il faut environ 8 Go d'espace libre pour le module d'amélioration."
    else:
        reco, raison = True, f"{meilleur['name']} ({round(meilleur['vram_mb'] / 1024)} Go) : compatible avec le module d'amélioration."
    return {"os": f"{platform.system()} {platform.release()}", "cpu": _processeur(), "cores": os.cpu_count(),
            "ram_gb": round(psutil.virtual_memory().total / 2**30, 1), "disk_free_gb": round(libre.free / 1e9, 1),
            "disk_path": str(disque), "gpus": gpus, "enhance_recommended": reco, "enhance_reason": raison}


def adresses_lan() -> list[str]:
    ips: list[str] = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        if ip in ips:
            ips.remove(ip)
        ips.insert(0, ip)        # l'adresse de la route par défaut d'abord
    except OSError:
        pass
    return ips


def regle_pare_feu() -> bool | None:
    if os.name != "nt":
        return None
    try:
        r = subprocess.run(["netsh", "advfirewall", "firewall", "show", "rule", "name=NineReader"],
                           capture_output=True, text=True, timeout=10, creationflags=SANS_FENETRE)
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return None


def reseau() -> dict:
    port = CFG.get("web", {}).get("port", 8420)
    ips = adresses_lan()
    return {"port": port, "addresses": ips, "urls": [f"http://{ip}:{port}" for ip in ips],
            "firewall_rule": regle_pare_feu(), "apk": (DATA / "apk" / "ninereader.apk").exists()}
