"""API + interface web de ComicBase (FastAPI)."""
from __future__ import annotations

import asyncio
import json
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import library as lib
from .config import BIBLIO, WEB_BUILD
from .tri import (chevauchements, contenu_a_verifier, contenu_inbox, fichier_upload, remettre_dans_inbox,
                  tri)


async def _rescan_periodique():
    while True:
        await asyncio.sleep(600)
        if not tri.en_cours:
            await run_in_threadpool(lib.scanner.scanner)


@asynccontextmanager
async def cycle(app: FastAPI):
    lib.initialiser()
    threading.Thread(target=lib.scanner.scanner, daemon=True, name="scan").start()
    tache = asyncio.create_task(_rescan_periodique())
    yield
    tache.cancel()


app = FastAPI(title="ComicBase", lifespan=cycle)


# --------------------------------------------------------------------------- bibliothèque
@app.get("/api/home")
def api_accueil():
    return lib.accueil()


@app.get("/api/series")
def api_series():
    return lib.toutes_les_series()


@app.get("/api/series/{sid}")
def api_serie(sid: str):
    s = lib.serie(sid)
    if not s:
        raise HTTPException(404, "Série introuvable")
    return s


@app.get("/api/books/{bid}")
def api_livre(bid: str):
    b = lib.livre(bid)
    if not b:
        raise HTTPException(404, "Album introuvable")
    return b


@app.get("/api/search")
def api_recherche(q: str = ""):
    return lib.recherche(q)


@app.get("/api/covers/{bid}.webp")
def api_couverture(bid: str):
    f = lib.generer_couverture(bid)
    if not f:
        raise HTTPException(404)
    return FileResponse(f, media_type="image/webp", headers={"Cache-Control": "public, max-age=604800"})


@app.get("/api/books/{bid}/pages/{n}")
def api_page(bid: str, n: int):
    r = lib.page(bid, n)
    if not r:
        raise HTTPException(404)
    donnees, mime = r
    return Response(donnees, media_type=mime, headers={"Cache-Control": "public, max-age=86400"})


@app.get("/api/books/{bid}/download")
def api_telecharger(bid: str):
    with lib.connexion() as c:
        r = c.execute("SELECT path, filename FROM books WHERE id = ?", (bid,)).fetchone()
    if not r:
        raise HTTPException(404)
    return FileResponse(BIBLIO / r["path"], filename=r["filename"], media_type="application/vnd.comicbook+zip")


@app.put("/api/books/{bid}/progress")
async def api_progression(bid: str, request: Request):
    corps = await request.json()
    await run_in_threadpool(lib.enregistrer_progression, bid, int(corps.get("page", 0)))
    return {"ok": True}


@app.delete("/api/books/{bid}/progress")
def api_effacer_progression(bid: str):
    lib.effacer_progression(bid)
    return {"ok": True}


@app.get("/api/library/status")
def api_etat_biblio():
    return {"scanning": lib.scanner.en_cours, "last": lib.scanner.dernier, "version": lib.scanner.version,
            "errors": lib.scanner.erreurs}


@app.post("/api/library/scan")
async def api_scan():
    return await run_in_threadpool(lib.scanner.scanner)


# --------------------------------------------------------------------------- inbox & tri
@app.get("/api/inbox")
def api_inbox():
    return {"inbox": contenu_inbox(), "review": contenu_a_verifier(), "overlaps": chevauchements(),
            "tri": tri.etat()}


@app.post("/api/inbox/upload")
async def api_upload(fichiers: list[UploadFile]):
    recus, refuses = [], []
    for f in fichiers:
        cible = fichier_upload(f.filename or "")
        if not cible:
            refuses.append(f.filename)
            continue
        partiel = cible.with_name(cible.name + ".part")   # ignoré par le tri tant que la copie n'est pas finie
        with open(partiel, "wb") as out:
            while morceau := await f.read(4 * 1024 * 1024):
                await run_in_threadpool(out.write, morceau)
        partiel.replace(cible)
        recus.append(cible.name)
    return {"received": recus, "rejected": refuses}


@app.post("/api/inbox/review/requeue")
async def api_remettre(request: Request):
    corps = await request.json()
    ok = await run_in_threadpool(remettre_dans_inbox, corps.get("folder", ""), corps.get("name", ""))
    return {"ok": ok}


@app.post("/api/tri/start")
async def api_lancer_tri(request: Request):
    corps = await request.json() if (await request.body()) else {}
    r = tri.lancer(simulation=bool(corps.get("simulation")))
    return JSONResponse(r, status_code=200 if r["ok"] else 409)


@app.post("/api/tri/stop")
def api_arreter_tri():
    return tri.arreter()


@app.get("/api/tri/stream")
async def api_flux_tri(request: Request, cursor: int = 0):
    """Server-Sent Events : lignes du journal de tri en direct + état."""
    async def flux():
        curseur = cursor
        dernier_etat = None
        while True:
            if await request.is_disconnected():
                break
            for l in tri.depuis(curseur):
                curseur = l["n"]
                yield f"event: line\ndata: {json.dumps(l, ensure_ascii=False)}\n\n"
            etat = tri.etat()
            cle = (etat["running"], etat["external"], etat["finished"])
            if cle != dernier_etat:
                dernier_etat = cle
                yield f"event: state\ndata: {json.dumps(etat, ensure_ascii=False)}\n\n"
            await asyncio.sleep(0.4)

    return StreamingResponse(flux(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# --------------------------------------------------------------------------- interface (SPA)
if (WEB_BUILD / "_app").exists():
    app.mount("/_app", StaticFiles(directory=WEB_BUILD / "_app"), name="app")


@app.get("/{chemin:path}", include_in_schema=False)
def spa(chemin: str):
    if chemin.startswith("api/"):
        raise HTTPException(404)
    f = (WEB_BUILD / chemin).resolve()
    if chemin and f.is_file() and WEB_BUILD.resolve() in f.parents:
        return FileResponse(f)
    index = WEB_BUILD / "index.html"
    if not index.exists():
        return Response("Interface non compilée : lance « npm run build » dans le dossier web.", 503)
    return FileResponse(index, headers={"Cache-Control": "no-cache"})
