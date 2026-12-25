"""API + interface web de NineReader (FastAPI).

/api/...     interface web (réseau local)
/api/v1/...  application Android (jeton d'appareil obtenu par appairage)
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import sqlite3
import threading
import time
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import amelioration, auth, claude, db, discovery, i18n, jobs, media, queries as q, reglages, setup
from .config import BASE, BIBLIO, CFG, DATA, VERSION, WEB_BUILD
from .tri import (chevauchements, contenu_a_verifier, contenu_inbox, effacer_chevauchements, fichier_upload,
                  ingest_manuel, originaux, purger_originaux, ranger_revue, remettre_dans_inbox, retirer_de_inbox,
                  supprimer_revue, tri)

log = logging.getLogger("ninereader")
APK_DIR = DATA / "apk"             # APK publié depuis le dossier de développement (scripts/publier_apk.py)
APK_LIVRE = BASE / "apk"           # APK fourni avec l'installeur Windows


def _apk(nom: str):
    """Fichier de l'app Android à servir : le plus récent des deux emplacements."""
    candidats = [d / nom for d in (APK_DIR, APK_LIVRE) if (d / nom).exists()]
    return max(candidats, key=lambda f: f.stat().st_mtime) if candidats else None


# =========================================================================== démarrage
def _migrer_ancienne_base() -> None:
    """Reprend la progression de lecture de l'ancienne base (clé = chemin) vers les UUID."""
    ancienne = DATA / "comicbase.db"   # base de l'ancienne version (avant les UUID), déjà migrée ici
    if not ancienne.exists():
        return
    try:
        c = sqlite3.connect(ancienne)
        prog = c.execute("SELECT path, page, updated FROM progress").fetchall()
        c.close()
        lus = db.lire()
        par_chemin = {r["path"]: r["uuid"] for r in lus.execute("SELECT uuid, path FROM books")}
        lus.close()
        for chemin, page_, maj in prog:
            if chemin in par_chemin:
                with db.transaction() as c:   # table d'avant les utilisateurs : reprise par le 1er admin
                    c.execute("INSERT OR REPLACE INTO progress (book_uuid, page, pages, finished, updated, device, rev) "
                              "VALUES (?, ?, NULL, 0, ?, 'migration', 0)", (par_chemin[chemin], page_, maj))
        ancienne.rename(ancienne.with_suffix(".db.migree"))
        log.info("migration : %d progression(s) reprise(s)", len(prog))
    except Exception:
        log.exception("migration de l'ancienne base")


def _demarrage() -> None:
    media.scan.lancer()
    _migrer_ancienne_base()
    try:
        n = media.purge_automatique()
        if n:
            log.info("corbeille : %d album(s) purgé(s) après 30 jours", n)
    except Exception:
        log.exception("purge automatique")


async def _rescan_periodique():
    while True:
        await asyncio.sleep(600)
        if not tri.en_cours and not jobs.file.occupe():
            await run_in_threadpool(media.scan.lancer)


@asynccontextmanager
async def cycle(app: FastAPI):
    db.initialiser()
    threading.Thread(target=_demarrage, daemon=True, name="demarrage").start()
    threading.Thread(target=discovery.publier, daemon=True, name="mdns").start()
    tache = asyncio.create_task(_rescan_periodique())
    yield
    tache.cancel()
    discovery.retirer()


app = FastAPI(title="NineReader", version=VERSION, lifespan=cycle)


def _langue(request: Request) -> str:
    return i18n.langue_requete(request, setup.langue())


@app.exception_handler(StarletteHTTPException)
async def _erreur_http(request: Request, exc: StarletteHTTPException):
    """Comme le gestionnaire par défaut de FastAPI, avec le message traduit dans la langue du lecteur."""
    return JSONResponse({"detail": i18n.tr(exc.detail, _langue(request))}, status_code=exc.status_code,
                        headers=getattr(exc, "headers", None))


@app.exception_handler(media.ErreurMedia)
async def _erreur_media(request: Request, exc: media.ErreurMedia):
    msg = str(exc)
    if msg.startswith("CONFLIT:"):
        return JSONResponse({"error": "conflict", "target": msg.split(":", 1)[1]}, status_code=409)
    return JSONResponse({"error": i18n.tr(msg, _langue(request))}, status_code=400)


# =========================================================================== utilisateurs et droits
COOKIE = "nr_session"
LOCAL = {"127.0.0.1", "::1", "testclient"}   # « testclient » : client de test FastAPI (jamais une vraie IP)

# Routes ouvertes sans connexion (hors /api/v1, qui a ses propres contrôles)
PUBLIQUES = [re.compile(p) for p in (r"^/api/auth/(users|login|logout|me)$", r"^/api/setup(/.*)?$")]
# Routes accessibles à un lecteur ; tout le reste de /api est réservé aux admins (refus par défaut)
LECTEUR = [(m, re.compile(p)) for m, p in (
    ("GET", r"^/api/(home|series|search|library/status|jobs|enhance/status)$"),
    ("GET", r"^/api/series/[^/]+$"),
    ("GET", r"^/api/books/[^/]+$"),
    ("GET", r"^/api/covers/[^/]+$"),
    ("GET", r"^/api/books/[^/]+/(pages/\d+|download)$"),
    ("PUT", r"^/api/books/[^/]+/progress$"),
    ("DELETE", r"^/api/books/[^/]+/progress$"),
    ("POST", r"^/api/series/[^/]+/stop$"),
    ("POST", r"^/api/auth/pin$"),
    ("PATCH", r"^/api/auth/me$"),
)]
# pendant l'installation (aucun admin), ces routes servent l'assistant, depuis le PC serveur uniquement
INSTALLATION = [re.compile(p) for p in (r"^/api/settings(/dirs)?$", r"^/api/settings/library(/check)?$",
                                         r"^/api/enhance/(status|install)$", r"^/api/devices/pairing$")]


def _jeton_bearer(request: Request) -> str:
    return request.headers.get("authorization", "").removeprefix("Bearer ").strip()


@app.middleware("http")
async def _controle_acces(request: Request, call_next):
    chemin = request.url.path
    if not chemin.startswith("/api/") or chemin.startswith("/api/v1/"):
        return await call_next(request)
    if any(p.match(chemin) for p in PUBLIQUES):
        return await call_next(request)
    local = request.client is not None and request.client.host in LOCAL
    if local and request.method == "GET" and chemin == "/api/jobs":
        return await call_next(request)   # l'icône de la barre des tâches (même PC) suit l'état et les tâches
    if not await run_in_threadpool(auth.admin_existe):
        if local and any(p.match(chemin) for p in INSTALLATION):
            return await call_next(request)
        return JSONResponse({"error": "setup", "setup": True}, status_code=503)
    u = await run_in_threadpool(auth.session, request.cookies.get(COOKIE))
    if not u:
        return JSONResponse({"error": "auth"}, status_code=401)
    request.state.user = u
    if u["role"] != "admin" and not any(m == request.method and p.match(chemin) for m, p in LECTEUR):
        return JSONResponse({"error": "admin", "message": i18n.tr("Réservé aux administrateurs", _langue(request))},
                            status_code=403)
    return await call_next(request)


def uid(request: Request) -> int:
    return request.state.user["id"]


@app.exception_handler(auth.ErreurAuth)
async def _erreur_auth(request: Request, exc: auth.ErreurAuth):
    return JSONResponse({"error": i18n.tr(str(exc), _langue(request)), **exc.extra}, status_code=exc.code)


def _poser_cookie(rep_: Response, token: str) -> Response:
    rep_.set_cookie(COOKIE, token, max_age=auth.DUREE_SESSION, httponly=True, samesite="lax", path="/")
    return rep_


@app.get("/api/auth/users")
def api_profils():
    """Profils proposés à la connexion (réseau local)."""
    return [{k: u[k] for k in ("id", "name", "color", "role")} for u in auth.liste()]


@app.get("/api/auth/me")
def api_moi(request: Request):
    u = auth.session(request.cookies.get(COOKIE))
    return {"user": u and {k: u[k] for k in ("id", "name", "color", "role", "lang")},
            "setup": not auth.admin_existe(), "lang": setup.langue(), "version": VERSION,
            "local": request.client is not None and request.client.host in LOCAL}


@app.patch("/api/auth/me")
async def api_modifier_moi(request: Request):
    corps = await request.json()
    u = await run_in_threadpool(auth.session, request.cookies.get(COOKIE))   # route publique : session lue ici
    if not u:
        raise HTTPException(401)
    return await run_in_threadpool(auth.modifier, u["id"], {k: corps[k] for k in ("lang", "color") if k in corps})


@app.post("/api/auth/login")
async def api_connexion(request: Request):
    corps = await request.json()
    token, u = await run_in_threadpool(auth.connecter, corps.get("user"), corps.get("pin"), "web")
    return _poser_cookie(JSONResponse({"user": u}), token)


@app.post("/api/auth/logout")
def api_deconnexion(request: Request):
    auth.deconnecter(request.cookies.get(COOKIE))
    r = JSONResponse({"ok": True})
    r.delete_cookie(COOKIE, path="/")
    return r


@app.post("/api/auth/pin")
async def api_changer_pin(request: Request):
    corps = await request.json()
    await run_in_threadpool(auth.changer_pin, uid(request), corps.get("current"), corps.get("new"))
    return {"ok": True}


@app.get("/api/users")
def api_utilisateurs():
    return auth.liste()


@app.post("/api/users")
async def api_creer_utilisateur(request: Request):
    c = await request.json()
    return await run_in_threadpool(auth.creer, c.get("name"), c.get("pin"), c.get("role", "reader"), c.get("color"))


@app.patch("/api/users/{u}")
async def api_modifier_utilisateur(u: int, request: Request):
    return await run_in_threadpool(auth.modifier, u, await request.json())


@app.delete("/api/users/{u}")
def api_supprimer_utilisateur(u: int, request: Request):
    if u == uid(request):
        raise HTTPException(409, "Le profil connecté ne peut pas être supprimé")
    auth.supprimer(u)
    return {"ok": True}


# =========================================================================== premier lancement
def _local_et_installation(request: Request) -> None:
    if request.client is None or request.client.host not in LOCAL:
        raise HTTPException(403, "L'installation se fait depuis le PC serveur (http://localhost)")
    if auth.admin_existe():
        raise HTTPException(409, "NineReader est déjà installé")


@app.get("/api/setup")
def api_setup_etat(request: Request):
    return setup.etat() | {"needed": not auth.admin_existe(),
                           "local": request.client is not None and request.client.host in LOCAL}


@app.post("/api/setup/language")
async def api_setup_langue(request: Request):
    _local_et_installation(request)
    setup.definir_langue((await request.json()).get("lang", "fr"))
    return setup.etat()


@app.post("/api/setup/admin")
async def api_setup_admin(request: Request):
    _local_et_installation(request)
    c = await request.json()
    u = await run_in_threadpool(auth.creer, c.get("name"), c.get("pin"), "admin", c.get("color"))
    token, _ = await run_in_threadpool(auth.connecter, u["id"], c.get("pin"), "web")
    return _poser_cookie(JSONResponse({"user": u}), token)


def _local_ou_admin(request: Request) -> None:
    if request.client is not None and request.client.host in LOCAL:
        return
    u = auth.session(request.cookies.get(COOKIE))
    if not u or u["role"] != "admin":
        raise HTTPException(403, "Réservé aux administrateurs")


@app.get("/api/setup/hardware")
def api_setup_materiel(request: Request):
    _local_ou_admin(request)
    return setup.materiel()


@app.get("/api/setup/network")
def api_setup_reseau(request: Request):
    _local_ou_admin(request)
    return setup.reseau() | {"apk": _apk("ninereader.apk") is not None}


# =========================================================================== module Claude Code
@app.get("/api/claude/status")
def api_claude_etat(test: bool = False):
    return claude.etat(tester_=test)


@app.post("/api/claude/install")
def api_claude_installer():
    claude.installer()
    return claude.etat()


@app.post("/api/claude/login")
def api_claude_connexion(request: Request):
    if request.client is None or request.client.host not in LOCAL:
        raise HTTPException(409, "La connexion à Claude Code se fait sur le PC serveur")
    claude.ouvrir_connexion()
    return {"ok": True}


@app.post("/api/claude/logout")
def api_claude_deconnexion():
    claude.deconnecter()
    return claude.etat()


def _appliquer_en_fond(uuids: list[str], label: str) -> dict | None:
    """Planifie la mise en conformité des fichiers (ComicInfo + emplacement)."""
    if not uuids:
        return None

    def travail(job: jobs.Job):
        for i, u in enumerate(uuids):
            job.avancer(i / len(uuids), u)
            media.appliquer(u)
        media.scan._nettoyer_series()
    cle = "appliquer:" + ",".join(sorted(uuids)) if len(uuids) < 20 else None
    return jobs.file.soumettre("appliquer", label, travail, cle=cle).dict()


# =========================================================================== lecture (web)
@app.get("/api/home")
def api_accueil(request: Request):
    return q.accueil(uid(request))


@app.get("/api/series")
def api_series(request: Request):
    return q.toutes_les_series(uid(request))


@app.get("/api/series-names")
def api_noms_series():
    return q.noms_series()


@app.get("/api/series/{sid}")
def api_serie(sid: str, request: Request):
    s = q.serie(sid, uid(request))
    if not s:
        raise HTTPException(404, "Série introuvable")
    return s


@app.get("/api/books/{bid}")
def api_livre(bid: str, request: Request):
    b = q.livre(bid, uid(request))
    if not b:
        raise HTTPException(404, "Album introuvable")
    return b


@app.get("/api/search")
def api_recherche(request: Request, texte: str = Query("", alias="q")):
    return q.recherche(texte, uid(request))


def _couverture(bid: str):
    f = media.generer_couverture(bid)
    if not f:
        raise HTTPException(404)
    return FileResponse(f, media_type="image/webp", headers={"Cache-Control": "no-cache"})  # revalidé (ETag) : la couverture peut changer


def _page(bid: str, n: int, original: bool = False):
    r = media.page(bid, n, original)
    if not r:
        raise HTTPException(404)
    return Response(r[0], media_type=r[1], headers={"Cache-Control": "public, max-age=86400"})


def _fichier(bid: str):
    c = db.lire()
    r = c.execute("SELECT path FROM books WHERE uuid = ? AND status = 'active'", (bid,)).fetchone()
    c.close()
    if not r:
        raise HTTPException(404)
    f = BIBLIO / r["path"]
    return FileResponse(f, filename=f.name, media_type="application/vnd.comicbook+zip")


@app.get("/api/covers/{bid}.webp")
def api_couverture(bid: str):
    return _couverture(bid)


@app.get("/api/books/{bid}/pages/{n}")
def api_page(bid: str, n: int, original: bool = False):
    return _page(bid, n, original)


@app.get("/api/books/{bid}/download")
def api_telecharger(bid: str):
    return _fichier(bid)


@app.put("/api/books/{bid}/progress")
async def api_progression(bid: str, request: Request):
    corps = await request.json()
    await run_in_threadpool(q.enregistrer_progression, uid(request), bid, int(corps.get("page", 0)), corps.get("finished"))
    return {"ok": True}


@app.delete("/api/books/{bid}/progress")
def api_effacer_progression(bid: str, request: Request):
    q.effacer_progression(uid(request), bid)
    return {"ok": True}


# =========================================================================== gestion des albums et séries
@app.patch("/api/books/{bid}")
async def api_modifier_livre(bid: str, request: Request):
    champs = await request.json()
    await run_in_threadpool(media.modifier_livre, bid, champs)
    return {"ok": True, "job": _appliquer_en_fond([bid], "Mise à jour d'un album")}


@app.post("/api/books/{bid}/trash")
def api_corbeille_livre(bid: str):
    j = jobs.file.soumettre("corbeille", "Mise à la corbeille", lambda job: media.mettre_a_la_corbeille(bid))
    return {"ok": True, "job": j.dict()}


@app.post("/api/books/{bid}/restore")
def api_restaurer(bid: str):
    j = jobs.file.soumettre("restauration", "Restauration d'un album", lambda job: media.restaurer(bid))
    return {"ok": True, "job": j.dict()}


@app.delete("/api/books/{bid}")
def api_purger(bid: str):
    j = jobs.file.soumettre("purge", "Suppression définitive", lambda job: media.purger(bid))
    return {"ok": True, "job": j.dict()}


@app.post("/api/books/{bid}/cover")
async def api_couverture_page(bid: str, request: Request):
    page_ = int((await request.json()).get("page", 0))
    await run_in_threadpool(media.definir_couverture, bid, page_)
    return {"ok": True}


@app.post("/api/books/{bid}/identify")
async def api_reidentifier(bid: str, request: Request):
    """Demande une proposition de métadonnées à Claude (rien n'est modifié tant qu'on n'accepte pas)."""
    corps = await request.json() if await request.body() else {}
    c = db.lire()
    r = c.execute("SELECT path FROM books WHERE uuid = ? AND status = 'active'", (bid,)).fetchone()
    c.close()
    if not r:
        raise HTTPException(404)
    res = tri.lancer(fichiers=[BIBLIO / r["path"]], indice=corps.get("hint", ""), mode="proposition",
                     proposer=True)
    if not res["ok"]:
        return JSONResponse(res, status_code=409)
    tri.cible_proposition = bid
    return res


@app.get("/api/proposal")
def api_proposition():
    return {"book": getattr(tri, "cible_proposition", None), "proposal": tri.proposition,
            "running": tri.en_cours}


@app.post("/api/series/{sid}/stop")
def api_arreter_lecture(sid: str, request: Request):
    r = q.arreter_lecture(uid(request), sid)
    if r is None:
        raise HTTPException(404, "Série introuvable")
    return r


@app.patch("/api/series/{sid}")
async def api_modifier_serie(sid: str, request: Request):
    corps = await request.json()
    cible = sid
    if "summary" in corps:
        await run_in_threadpool(media.modifier_resume_serie, sid, corps["summary"])
    job = None
    if corps.get("name"):
        cible = await run_in_threadpool(media.renommer_serie, sid, corps["name"], bool(corps.get("merge")))
    # édition en lot : champs communs à tous les albums, puis modifications album par album
    commun = {k: v for k, v in (corps.get("common") or {}).items() if k in media.CHAMPS_EDITABLES}
    albums = corps.get("books") or {}
    if commun or albums:
        c = db.lire()
        ids = [r["uuid"] for r in c.execute("SELECT uuid FROM books WHERE series_uuid = ? AND status = 'active'", (cible,))]
        c.close()
        for u in ids:
            champs = {**commun, **{k: v for k, v in (albums.get(u) or {}).items() if k in media.CHAMPS_EDITABLES}}
            if champs:
                await run_in_threadpool(media.modifier_livre, u, champs)
    if corps.get("name") or commun or albums:
        c = db.lire()
        nom = (c.execute("SELECT name FROM series WHERE uuid = ?", (cible,)).fetchone() or {"name": "?"})["name"]
        c.close()
        job = _appliquer_en_fond(media.livres_a_appliquer(cible), f"Mise à jour de la série « {nom} »")
    return {"ok": True, "id": cible, "job": job}


@app.post("/api/series/{sid}/trash")
def api_corbeille_serie(sid: str):
    c = db.lire()
    ids = [r["uuid"] for r in c.execute("SELECT uuid FROM books WHERE series_uuid = ? AND status = 'active'", (sid,))]
    c.close()

    def travail(job):
        for i, u in enumerate(ids):
            job.avancer(i / max(1, len(ids)))
            media.mettre_a_la_corbeille(u)
    return {"ok": True, "job": jobs.file.soumettre("corbeille", "Série à la corbeille", travail).dict()}


# =========================================================================== corbeille, tâches, maintenance
@app.get("/api/trash")
def api_corbeille():
    return q.corbeille()


@app.post("/api/trash/empty")
def api_vider_corbeille():
    ids = [b["uuid"] for b in q.corbeille() if b["status"] == "trash"]

    def travail(job):
        for i, u in enumerate(ids):
            job.avancer(i / max(1, len(ids)))
            media.purger(u)
        return len(ids)
    return {"ok": True, "job": jobs.file.soumettre("purge", "Vidage de la corbeille", travail).dict()}


@app.get("/api/jobs")
def api_taches():
    liste = sorted(jobs.file.liste() + amelioration.file.liste(), key=lambda j: j["created"], reverse=True)
    return {"jobs": liste, "busy": jobs.file.occupe()}


@app.get("/api/library/status")
def api_etat_biblio():
    return {"scanning": media.scan.en_cours, "last": media.scan.dernier, "errors": media.scan.erreurs,
            "alert": media.scan.alerte, "rev": db.rev_actuelle(), "busy": jobs.file.occupe()}


@app.get("/api/settings")
def api_reglages():
    return reglages.etat()


@app.get("/api/settings/dirs")
def api_dossiers(path: str = ""):
    return reglages.dossiers(path)


@app.post("/api/settings/library/check")
def api_verifier_biblio(corps: dict):
    return reglages.verifier(str(corps.get("path", "")))


@app.post("/api/settings/library")
def api_changer_biblio(corps: dict):
    if tri.en_cours or jobs.file.occupe() or media.scan.en_cours or amelioration.file.occupe():
        raise HTTPException(409, "Un tri, un scan ou une tâche est en cours : réessayer une fois ceux-ci terminés.")
    res = reglages.enregistrer(str(corps.get("path", "")))
    if not res["ok"]:
        raise HTTPException(409, res["message"])
    reglages.redemarrer()
    return res


@app.post("/api/library/scan")
def api_scan():
    return {"job": jobs.file.soumettre("scan", "Analyse de la bibliothèque", lambda j: media.scan.lancer(),
                                       cle="scan").dict()}


@app.post("/api/maintenance/check")
def api_verifier():
    return {"job": jobs.file.soumettre("verification", "Vérification de l'intégrité", media.verifier_integrite,
                                       cle="verif").dict()}


@app.post("/api/maintenance/fix")
def api_reparer():
    """Remet chaque fichier à son emplacement canonique et réinscrit les UUID manquants."""
    def travail(job):
        c = db.lire()
        livres = [dict(r) for r in c.execute("SELECT * FROM books WHERE status = 'active'")]
        c.close()
        corriges = 0
        for i, b in enumerate(livres):
            job.avancer(i / max(1, len(livres)), b["path"])
            f = BIBLIO / b["path"]
            if f.exists() and media.lire_uuid(f) != b["uuid"]:
                with media.DISQUE:
                    media.ecrire_uuid(f, b["uuid"])
                with db.transaction() as c:
                    db.historique(c, "identifiant réécrit", b["path"])
                corriges += 1
            if media.appliquer(b["uuid"]) != b["path"]:
                corriges += 1
        media.scan.lancer()
        return {"corriges": corriges}
    return {"job": jobs.file.soumettre("reparation", "Rangement de la bibliothèque", travail, cle="fix").dict()}


@app.get("/api/history")
def api_historique():
    return q.historique()


@app.get("/api/originals")
def api_originaux():
    return originaux()


@app.delete("/api/originals")
def api_purger_originaux(name: str | None = None):
    j = jobs.file.soumettre("originaux", "Suppression des originaux", lambda job: purger_originaux(name))
    return {"job": j.dict()}


# =========================================================================== module d'amélioration
def _module(fn, *a):
    try:
        return fn(*a)
    except amelioration.ModuleIndisponible as e:
        raise HTTPException(503, str(e))


@app.get("/api/enhance/status")
def api_amelioration_etat():
    return amelioration.etat()


@app.post("/api/enhance/install")
def api_amelioration_installer():
    _module(amelioration.installer)
    return amelioration.etat()


@app.post("/api/enhance/uninstall")
def api_amelioration_desinstaller():
    _module(amelioration.desinstaller)
    return amelioration.etat()


@app.post("/api/books/{bid}/enhance/preview")
async def api_amelioration_apercu(bid: str, request: Request):
    """Lance le calcul des planches de test ; l'avancement se suit en GET."""
    corps = await request.json() if int(request.headers.get("content-length") or 0) else {}
    return await run_in_threadpool(_module, amelioration.lancer_apercu, bid, corps.get("pages"))


@app.get("/api/books/{bid}/enhance/preview")
def api_amelioration_apercu_etat(bid: str):
    return amelioration.etat_apercu(bid)


@app.get("/api/enhance/preview/{bid}/{nom}")
def api_amelioration_image(bid: str, nom: str):
    f = amelioration.fichier_apercu(bid, nom)
    if not f:
        raise HTTPException(404)
    # l'URL change à chaque aperçu (?t=) : le navigateur peut garder l'image en cache
    return FileResponse(f, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


@app.post("/api/books/{bid}/enhance")
def api_ameliorer(bid: str, corps: dict):
    return {"job": _module(amelioration.lancer, bid, corps.get("force", amelioration.FORCE_DEFAUT))}


@app.post("/api/books/{bid}/enhance/cancel")
def api_amelioration_annuler(bid: str):
    amelioration.annuler(bid)
    return {"ok": True}


@app.post("/api/books/{bid}/enhance/remove")
def api_amelioration_retirer(bid: str):
    return {"job": amelioration.retirer(bid)}


# =========================================================================== inbox, revue & tri
@app.get("/api/inbox")
def api_inbox(request: Request):
    return {"inbox": contenu_inbox(), "review": contenu_a_verifier(), "overlaps": chevauchements(),
            "tri": tri.etat(), "recent": q.ajouts_recents(uid=uid(request)), "claude": claude.etat_rapide()}


@app.delete("/api/inbox/{nom}")
def api_retirer_inbox(nom: str):
    return {"ok": retirer_de_inbox(nom)}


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


@app.post("/api/inbox/manual")
async def api_ingest_manuel(request: Request):
    """Ingest manuel : range un fichier de l'inbox avec les champs saisis (sans IA)."""
    c = await request.json()
    r = await run_in_threadpool(ingest_manuel, c["name"], c.get("meta") or {})
    return JSONResponse(r, status_code=200 if r["ok"] else 409)


@app.post("/api/review/file")
async def api_ranger_revue(request: Request):
    c = await request.json()
    r = await run_in_threadpool(ranger_revue, c["id"], c.get("meta"), c.get("hint", ""), c.get("replace"))
    return JSONResponse(r, status_code=200 if r["ok"] else 409)


@app.post("/api/review/requeue")
async def api_remettre(request: Request):
    await run_in_threadpool(remettre_dans_inbox, (await request.json())["id"])
    return {"ok": True}


@app.post("/api/review/discard")
async def api_ecarter(request: Request):
    await run_in_threadpool(supprimer_revue, (await request.json())["id"])
    return {"ok": True}


@app.delete("/api/overlaps")
def api_effacer_chevauchements():
    effacer_chevauchements()
    return {"ok": True}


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
    """Server-Sent Events : journal du tri, état du tri et des tâches, en direct."""
    async def flux():
        curseur = cursor
        dernier = None
        while not await request.is_disconnected():
            for ligne in tri.depuis(curseur):
                curseur = ligne["n"]
                yield f"event: line\ndata: {json.dumps(ligne, ensure_ascii=False)}\n\n"
            etat = tri.etat() | {"jobs_busy": jobs.file.occupe(),
                                 "job": jobs.file.courant.dict() if jobs.file.courant else None}
            cle = json.dumps([etat["running"], etat["finished"], etat["jobs_busy"],
                              etat["job"] and (etat["job"]["id"], round(etat["job"]["progress"], 2))])
            if cle != dernier:
                dernier = cle
                yield f"event: state\ndata: {json.dumps(etat, ensure_ascii=False)}\n\n"
            await asyncio.sleep(0.4)

    return StreamingResponse(flux(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# =========================================================================== appareils (web)
@app.get("/api/devices")
def api_appareils():
    return q.appareils()


@app.post("/api/devices/pairing")
def api_code_appairage():
    return q.nouveau_code()


@app.delete("/api/devices/{did}")
def api_revoquer(did: str):
    q.revoquer(did)
    return {"ok": True}


# =========================================================================== API v1 (application Android)
# 1. appairage (code donné par un admin) -> jeton d'appareil ;
# 2. choix du profil + PIN avec ce jeton -> jeton de session (appareil + utilisateur), utilisé partout ensuite.
def appareil(authorization: str = Header(default="")) -> dict:
    token = authorization.removeprefix("Bearer ").strip()
    d = q.appareil(token) if token else None
    if not d:
        raise HTTPException(401, "Appareil non appairé")
    return d


def lecteur_app(request: Request) -> dict:
    token = _jeton_bearer(request)
    u = auth.session(token) if token else None
    if u:
        return u
    if token and q.appareil(token):   # app d'avant les profils : jeton d'appareil seul
        raise HTTPException(426, "Mise à jour de l'application NineReader requise (profils et PIN)")
    raise HTTPException(401, "Session expirée : choisir un profil")


def nom_serveur() -> str:
    return CFG.get("nom") or discovery.nom_machine()


@app.get("/api/v1/info")
def v1_info():
    return {"name": nom_serveur(), "app": "NineReader", "version": VERSION, "api": 2,
            "setup": not auth.admin_existe()}


@app.post("/api/v1/pair")
async def v1_appairer(request: Request):
    c = await request.json()
    token = await run_in_threadpool(q.appairer, str(c.get("code", "")), str(c.get("device", "Android")))
    if not token:
        raise HTTPException(403, "Code invalide ou expiré")
    return {"token": token, "name": nom_serveur()}


@app.get("/api/v1/users")
def v1_profils(d: dict = Depends(appareil)):
    return [{k: u[k] for k in ("id", "name", "color", "role")} for u in auth.liste()]


@app.post("/api/v1/login")
async def v1_connexion(request: Request, d: dict = Depends(appareil)):
    c = await request.json()
    token, u = await run_in_threadpool(auth.connecter, c.get("user"), c.get("pin"), "app", d["token"])
    return {"session": token, "user": {k: u[k] for k in ("id", "name", "color", "role")}}


@app.post("/api/v1/logout")
def v1_deconnexion(request: Request):
    auth.deconnecter(_jeton_bearer(request))
    return {"ok": True}


@app.get("/api/v1/me")
def v1_moi(u: dict = Depends(lecteur_app)):
    return {k: u[k] for k in ("id", "name", "color", "role", "lang")}


@app.get("/api/v1/sync")
def v1_synchro(since: int = 0, u: dict = Depends(lecteur_app)):
    return q.synchro(since, u["id"])


@app.post("/api/v1/series/{sid}/stop")
async def v1_arreter_lecture(sid: str, request: Request, u: dict = Depends(lecteur_app)):
    corps = await request.json() if await request.body() else {}
    r = await run_in_threadpool(q.arreter_lecture, u["id"], sid, float(corps.get("at") or time.time()), u["device"])
    if r is None:
        raise HTTPException(404, "Série introuvable")
    return {**r, "rev": db.rev_actuelle()}


@app.post("/api/v1/progress")
async def v1_progression(request: Request, u: dict = Depends(lecteur_app)):
    """Lot de progressions hors ligne : la lecture la plus récente gagne."""
    lot = await request.json()
    retenus = []
    for p in lot:
        r = await run_in_threadpool(q.enregistrer_progression, u["id"], p["uuid"], int(p.get("page", 0)),
                                    p.get("finished"), float(p.get("updated") or time.time()), u["device"])
        if r:
            retenus.append({"uuid": r["book_uuid"], "page": r["page"], "pages": r["pages"],
                            "finished": bool(r["finished"]), "updated": r["updated"]})
    return {"progress": retenus, "rev": db.rev_actuelle()}


@app.get("/api/v1/books/{bid}/file")
def v1_fichier(bid: str, u: dict = Depends(lecteur_app)):
    return _fichier(bid)   # Range pris en charge : reprise des téléchargements interrompus


@app.get("/api/v1/books/{bid}/pages/{n}")
def v1_page(bid: str, n: int, u: dict = Depends(lecteur_app)):
    return _page(bid, n)


@app.get("/api/v1/covers/{bid}")
def v1_couverture(bid: str, u: dict = Depends(lecteur_app)):
    return _couverture(bid)


@app.get("/api/v1/app/latest")
def v1_app():
    f = _apk("version.json")
    return json.loads(f.read_text(encoding="utf-8")) if f else {"versionCode": 0}


@app.get("/api/v1/app/apk")
def v1_apk():
    f = _apk("ninereader.apk")
    if not f:
        raise HTTPException(404)
    return FileResponse(f, filename="NineReader.apk", media_type="application/vnd.android.package-archive")


# =========================================================================== interface (SPA)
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
        return Response("Interface non compilée : lancer « npm run build » dans le dossier web.", 503)
    return FileResponse(index, headers={"Cache-Control": "no-cache"})
