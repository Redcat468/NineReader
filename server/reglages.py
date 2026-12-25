"""Réglages modifiables depuis l'interface : chemin de la bibliothèque.

Changer de bibliothèque = réécrire config.json puis redémarrer le serveur (tous les modules lisent le chemin au
démarrage). Avant, on vérifie que le nouveau dossier contient bien LA MÊME bibliothèque (disque qui a changé de
lettre, collection copiée ailleurs) : la base de données suit les albums par chemin relatif et par UUID, elle se
recale toute seule au premier scan. Une collection différente mélangerait deux bibliothèques dans la même base :
c'est refusé tant que la bibliothèque actuelle contient des albums.
"""
from __future__ import annotations

import json
import os
import random
import string
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import db
from .config import BASE, BIBLIO, DATA, FICHIER_CONFIG

EXT = {".cbz", ".cbr", ".cb7", ".pdf", ".zip", ".rar", ".7z", ".epub"}
ECHANTILLON = 400


def _norm(p: Path) -> Path:
    try:
        return p.resolve()
    except OSError:
        return p.absolute()


def _interdit(p: Path) -> str | None:
    """Dossiers où NineReader ne doit jamais ranger ni renommer de fichiers."""
    if p.parent == p:
        return "La racine d'un disque ne peut pas servir de bibliothèque : choisir un dossier (ex. D:\\COMICS)."
    sensibles = [BASE, DATA, Path(os.environ.get("SystemRoot", r"C:\Windows")),
                 Path(os.environ.get("ProgramFiles", r"C:\Program Files")),
                 Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")), Path.home()]
    for s in sensibles:
        s = _norm(s)
        if p == s or s in p.parents:
            if s == _norm(Path.home()) and p != s:
                continue            # un sous-dossier du profil (Documents\BD…) est permis, pas le profil lui-même
            return f"Dossier réservé ({s}) : choisir un dossier dédié aux BD."
    return None


def _compter_fichiers(p: Path, limite: int = 3000) -> int:
    n = 0
    for racine, dossiers, fichiers in os.walk(p):
        dossiers[:] = [d for d in dossiers if not d.startswith((".", "$"))]
        n += sum(1 for f in fichiers if Path(f).suffix.lower() in EXT)
        if n >= limite:
            break
    return n


def etat() -> dict:
    return {"library": str(BIBLIO), "accessible": BIBLIO.is_dir(), "config_file": str(FICHIER_CONFIG)}


def verifier(chemin: str) -> dict:
    """Diagnostic d'un dossier candidat, sans rien y écrire."""
    brut = (chemin or "").strip().strip('"')
    if not brut:
        return {"ok": False, "verdict": "invalide", "message": "Indiquer un dossier."}
    p = Path(os.path.expandvars(brut)).expanduser()
    if not p.is_absolute():
        return {"ok": False, "verdict": "invalide", "message": "Le chemin doit être complet (ex. D:\\COMICS)."}
    p = _norm(p)
    res: dict = {"path": str(p)}
    if p == _norm(BIBLIO):
        return {**res, "ok": False, "verdict": "identique", "message": "C'est déjà la bibliothèque actuelle."}
    if (m := _interdit(p)):
        return {**res, "ok": False, "verdict": "interdit", "message": m}
    if not p.is_dir():
        return {**res, "ok": False, "verdict": "introuvable",
                "message": "Ce dossier n'existe pas ou n'est pas accessible (disque débranché ?)."}
    if not os.access(p, os.W_OK):
        return {**res, "ok": False, "verdict": "lecture_seule",
                "message": "Dossier en lecture seule : NineReader doit pouvoir y ranger et renommer les albums."}

    c = db.lire()
    actifs = [r["path"] for r in c.execute("SELECT path FROM books WHERE status = 'active' AND path IS NOT NULL")]
    c.close()
    ech = actifs if len(actifs) <= ECHANTILLON else random.sample(actifs, ECHANTILLON)
    trouves = sum(1 for rel in ech if (p / rel).is_file())
    taux = trouves / len(ech) if ech else 0.0
    fichiers = _compter_fichiers(p)
    res.update(actifs=len(actifs), echantillon=len(ech), trouves=trouves, fichiers=fichiers,
               estimation_absents=round((1 - taux) * len(actifs)) if ech else 0,
               systeme=[d for d in ("_INBOX", "_CORBEILLE", "_ORIGINAUX", "_A_VERIFIER", "_AMELIORATIONS") if (p / d).is_dir()])

    if not actifs:
        msg = (f"{fichiers} fichier(s) BD trouvé(s) : ils seront ajoutés à la bibliothèque."
               if fichiers else "Dossier vide : la bibliothèque démarrera vide.")
        return {**res, "ok": True, "verdict": "nouvelle", "message": msg}
    if trouves and taux >= 0.5:
        absent = res["estimation_absents"]
        msg = (f"Même bibliothèque : {trouves} album(s) sur {len(ech)} vérifiés sont bien là."
               + (f" Environ {absent} album(s) manquent dans ce dossier : ils seront marqués « disparus »."
                  if absent else " Progression, historique et appareils sont conservés."))
        return {**res, "ok": True, "verdict": "meme", "message": msg, "avertissement": bool(absent)}
    if not fichiers:
        return {**res, "ok": False, "verdict": "vide",
                "message": f"Ce dossier ne contient aucune BD, alors que la bibliothèque actuelle compte {len(actifs)} "
                           "album(s). Copier d'abord la collection dedans, puis choisir à nouveau ce dossier."}
    return {**res, "ok": False, "verdict": "autre",
            "message": f"Ce dossier contient une autre collection ({fichiers} fichier(s), seulement {trouves} album(s) "
                       f"sur {len(ech)} en commun) : la mélanger à la bibliothèque actuelle n'est pas pris en charge."}


def enregistrer(chemin: str) -> dict:
    v = verifier(chemin)
    if not v["ok"]:
        return v
    cfg = json.loads(FICHIER_CONFIG.read_text(encoding="utf-8")) if FICHIER_CONFIG.exists() else {}
    ancien = cfg.get("bibliotheque")
    cfg["bibliotheque"] = v["path"]
    tmp = FICHIER_CONFIG.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, FICHIER_CONFIG)
    with db.transaction() as c:
        db.historique(c, "bibliothèque changée", f"{ancien or BIBLIO} → {v['path']}")
    return {**v, "restarting": True}


# --------------------------------------------------------------------------- redémarrage
def redemarrer(delai: float = 0.8) -> None:
    """Relance le serveur (même interpréteur, même dossier) puis quitte ce processus.
    Le nouveau processus attend la fin de celui-ci avant d'ouvrir les ports (voir __main__)."""
    def _go():
        time.sleep(delai)
        env = {**os.environ, "NINEREADER_ATTENDRE_PID": str(os.getpid())}
        drapeaux = 0x00000008 | 0x00000200 | 0x08000000 if os.name == "nt" else 0  # détaché, sans fenêtre
        subprocess.Popen([sys.executable, "-m", "server"], cwd=BASE, env=env, creationflags=drapeaux,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         close_fds=True)
        os._exit(0)
    threading.Thread(target=_go, daemon=True, name="redemarrage").start()


def attendre_ancien_processus() -> None:
    pid = os.environ.pop("NINEREADER_ATTENDRE_PID", "")
    if not pid or os.name != "nt":
        return
    import ctypes
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x00100000, False, int(pid))  # SYNCHRONIZE
    if h:
        k.WaitForSingleObject(h, 20000)
        k.CloseHandle(h)


# --------------------------------------------------------------------------- choix d'un dossier
def dossiers(chemin: str = "") -> dict:
    """Sous-dossiers d'un dossier (sans chemin : les disques), pour choisir la bibliothèque dans l'interface."""
    if not chemin:
        disques = [f"{l}:\\" for l in string.ascii_uppercase if os.path.isdir(f"{l}:\\")] if os.name == "nt" else ["/"]
        return {"path": "", "parent": None, "dirs": [{"name": d, "path": d} for d in disques]}
    if len(chemin) == 2 and chemin[1] == ":":
        chemin += "\\"            # « D: » seul = dossier courant du disque, pas sa racine
    p = Path(chemin)
    if not p.is_dir():
        return {"path": chemin, "parent": None, "dirs": [], "error": "Dossier inaccessible"}
    try:
        sous = sorted((d for d in p.iterdir() if d.is_dir() and not d.name.startswith((".", "$"))
                       and d.name not in ("System Volume Information",)), key=lambda d: d.name.lower())
    except OSError as e:
        return {"path": str(p), "parent": str(p.parent) if p.parent != p else "", "dirs": [], "error": str(e)}
    return {"path": str(p), "parent": str(p.parent) if p.parent != p else "",
            "dirs": [{"name": d.name, "path": str(d)} for d in sous[:500]]}
