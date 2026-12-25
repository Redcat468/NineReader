"""Module d'amélioration NineReader : petit service HTTP local, indépendant du serveur.

Lancé (et relancé) à la demande par le serveur ; s'arrête tout seul après quelques minutes
d'inactivité pour libérer la mémoire de la carte graphique. N'écoute que sur 127.0.0.1.

    .venv\\Scripts\\pythonw.exe service.py --port 8421
"""
from __future__ import annotations

import argparse
import itertools
import os
import threading
import time
import traceback
import zipfile
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

import recette

VERSION = "1.0"
INACTIVITE_MAX = 10 * 60
EXT_IMAGES = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

app = FastAPI(title="NineReader — module d'amélioration")
_derniere_activite = time.time()
_ids = itertools.count(1)
_taches: dict[int, dict] = {}
_verrou_gpu = threading.Lock()   # un seul traitement GPU à la fois


def _activite() -> None:
    global _derniere_activite
    _derniere_activite = time.time()


def _pages(z: zipfile.ZipFile) -> list[zipfile.ZipInfo]:
    import re

    def cle(s: str):
        return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]
    infos = [i for i in z.infolist() if not i.is_dir() and "__MACOSX" not in i.filename
             and not Path(i.filename).name.startswith(".") and Path(i.filename).suffix.lower() in EXT_IMAGES]
    return sorted(infos, key=lambda i: cle(i.filename))


@app.get("/health")
def sante():
    _activite()
    return {"ok": True, "version": VERSION, "device": recette.appareil(),
            "loaded": bool(recette._modeles), "busy": any(t["status"] == "running" for t in list(_taches.values()))}


class Apercu(BaseModel):
    src: str
    pages: list[int]
    out_dir: str


def _nouvelle_tache(**extra) -> dict:
    tid = next(_ids)
    _taches[tid] = {"id": tid, "status": "pending", "phase": "attente", "done": 0, "total": 0, "improved": 0,
                    "error": "", "cancel": False, "started": time.time(), "finished": None, **extra}
    # ménage : on oublie les tâches terminées depuis plus d'une heure
    for k in [k for k, t in _taches.items() if t["finished"] and time.time() - t["finished"] > 3600]:
        _taches.pop(k, None)
    return _taches[tid]


def _apercu(t: dict, a: Apercu) -> None:
    from PIL import Image
    import io
    out = Path(a.out_dir)
    try:
        out.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(a.src) as z:
            pages = _pages(z)
            t["pages_album"] = len(pages)
            demandees = [n for n in a.pages if 0 <= n < len(pages)]
            t["total"] = len(demandees)
            t["status"] = "running"
            if not recette._modeles:
                t["phase"] = "modeles"
                with _verrou_gpu:
                    recette.charger()
            for n in demandees:
                if t["cancel"]:
                    raise InterruptedError("annulé")
                img = Image.open(io.BytesIO(z.read(pages[n]))).convert("RGB")
                t["phase"] = "planche"
                t["current_mp"] = img.width * img.height / 1e6
                t["current_skip"] = recette.taille_cible(*img.size) is None
                t["current_started"] = time.time()
                t0 = time.time()
                with _verrou_gpu:        # par planche : passe entre deux planches d'un album en cours
                    v = recette.variantes(img)
                if v is None:   # déjà en haute définition : on montre l'original pour les trois
                    v = {k: img for k in ("original", "janai", "esrgan")}
                secondes = time.time() - t0
                for k, im in v.items():
                    recette.jpeg(im, out / f"{n}_{k}.jpg")
                mini = v["original"].copy()
                mini.thumbnail((240, 360))
                recette.jpeg(mini, out / f"{n}_thumb.jpg", 85)
                t["results"].append({"n": n, "width": v["original"].width, "height": v["original"].height,
                                     "source": list(img.size), "skipped": recette.taille_cible(*img.size) is None,
                                     "seconds": round(secondes, 2), "mp": round(img.width * img.height / 1e6, 3),
                                     "wall": round(time.time() - t["current_started"], 2),
                                     "bytes": sum((out / f"{n}_{k}.jpg").stat().st_size for k in v)})
                t["done"] += 1
                _activite()
        t["status"] = "done"
    except Exception as e:
        t["status"] = "cancelled" if isinstance(e, InterruptedError) else "error"
        t["error"] = str(e) if isinstance(e, InterruptedError) else traceback.format_exc(limit=3)
    finally:
        t["finished"] = time.time()
        _activite()


@app.post("/preview")
def apercu(a: Apercu):
    """Lance le calcul des trois images de base de quelques planches (le mélange se fait dans le
    navigateur) ; l'avancement se suit par GET /jobs/{id}."""
    _activite()
    if not Path(a.src).is_file():
        raise HTTPException(404, "Fichier source introuvable")
    t = _nouvelle_tache(kind="preview", results=[], models_loaded=bool(recette._modeles))
    threading.Thread(target=_apercu, args=(t, a), daemon=True).start()
    return {"id": t["id"]}


class Demande(BaseModel):
    src: str
    dest: str
    force: float = recette.FORCE_DEFAUT


def _traiter(tid: int, d: Demande) -> None:
    t = _taches[tid]
    tmp = Path(d.dest)
    try:
        t["status"] = "running"
        with zipfile.ZipFile(d.src) as zin, zipfile.ZipFile(tmp, "w", allowZip64=True) as zout:
            pages = {i.filename for i in _pages(zin)}
            t["total"] = len(pages)
            noms = set(zin.namelist())
            for info in zin.infolist():
                if t["cancel"]:
                    raise InterruptedError("annulé")
                if info.is_dir():
                    continue
                donnees = zin.read(info.filename)
                if info.filename in pages:
                    t["phase"] = "planche"
                    with _verrou_gpu:   # par planche : un aperçu peut s'intercaler
                        nouveau = recette.ameliorer_image(donnees, d.force)
                    if nouveau is not None:
                        nom = str(Path(info.filename).with_suffix(".jpg")).replace("\\", "/")
                        if nom != info.filename and nom in noms:
                            nom = info.filename   # collision improbable : on garde le nom d'origine
                        zout.writestr(zipfile.ZipInfo(nom, info.date_time), nouveau, compress_type=zipfile.ZIP_STORED)
                        t["improved"] += 1
                    else:
                        zout.writestr(info, donnees)
                    t["done"] += 1
                    _activite()
                else:
                    zout.writestr(info, donnees)
            zout.comment = zin.comment     # l'UUID de l'album est dans le commentaire
        with zipfile.ZipFile(tmp) as z:
            if z.testzip() is not None:
                raise RuntimeError("archive produite invalide")
        t["status"] = "done"
    except Exception as e:
        t["status"] = "cancelled" if isinstance(e, InterruptedError) else "error"
        t["error"] = str(e) if isinstance(e, InterruptedError) else traceback.format_exc(limit=3)
        tmp.unlink(missing_ok=True)
    finally:
        t["finished"] = time.time()
        _activite()


@app.post("/enhance")
def ameliorer(d: Demande):
    _activite()
    if not Path(d.src).is_file():
        raise HTTPException(404, "Fichier source introuvable")
    t = _nouvelle_tache(kind="enhance")
    threading.Thread(target=_traiter, args=(t["id"], d), daemon=True).start()
    return {"id": t["id"]}


@app.get("/jobs/{tid}")
def tache(tid: int):
    _activite()
    if tid not in _taches:
        raise HTTPException(404, "Tâche inconnue")
    return {k: v for k, v in _taches[tid].items() if k != "cancel"}


@app.post("/jobs/{tid}/cancel")
def annuler(tid: int):
    if tid in _taches:
        _taches[tid]["cancel"] = True
    return {"ok": True}


def _veille() -> None:
    """Arrêt automatique après une longue inactivité (libère la VRAM)."""
    while True:
        time.sleep(30)
        occupe = any(t["status"] in ("pending", "running") for t in list(_taches.values()))
        if not occupe and time.time() - _derniere_activite > INACTIVITE_MAX:
            os._exit(0)


if __name__ == "__main__":
    import sys
    if sys.stdout is None or sys.stderr is None:   # pythonw : pas de console
        import os
        dossier = Path(os.environ.get("NINEREADER_MODULE_DIR") or Path(__file__).parent)   # version installée : LOCALAPPDATA
        dossier.mkdir(parents=True, exist_ok=True)
        journal = open(dossier / "service.log", "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = journal
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8421)
    args = p.parse_args()
    threading.Thread(target=_veille, daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
