"""Lectures de la base pour l'interface web et l'API de l'app (aucune écriture de fichier ici)."""
from __future__ import annotations

import json
import secrets
import time
from pathlib import PurePath

from . import db
from .naming import cle_tri

ORDRE_KIND = {"integrale": 0, "tome": 1, "oneshot": 2, "hs": 3}


def libelle(b: dict) -> str:
    k, n, n2 = b["kind"], b["number"], b["number_end"]
    g = (lambda x: f"{x:g}")
    if k == "integrale":
        if n is not None and n2 is not None and n2 != n:
            return f"Intégrale T{g(n)} à T{g(n2)}"
        return f"Intégrale {g(n)}" if n is not None else "Intégrale"
    if k == "hs":
        return f"Hors-série {g(n)}" if n is not None else "Hors-série"
    if k == "tome" and n is not None:
        return f"Tome {g(n)}"
    return ""


def _livre(r, prog: dict) -> dict:
    d = dict(r)
    d["id"] = d["uuid"]
    d["series_id"] = d["series_uuid"]
    d["filename"] = PurePath(d["path"]).name if d["path"] else ""
    d["label"] = libelle(d)
    p = prog.get(d["uuid"])
    d["progress"] = {"page": p["page"], "pages": p["pages"], "updated": p["updated"],
                     "finished": bool(p["finished"])} if p else None
    for k in ("meta_dirty", "fingerprint"):
        d.pop(k, None)
    if "enhanced" in d:
        d["enhanced"] = json.loads(d["enhanced"]) if d["enhanced"] else None
    return d


def cle_tri_livre(b: dict):
    return (ORDRE_KIND.get(b["kind"], 9), b["number"] if b["number"] is not None else 1e9, b["filename"].lower())


def _progressions(c) -> dict:
    return {r["book_uuid"]: dict(r) for r in c.execute("SELECT * FROM progress")}


def _liste(valeurs) -> list[str]:
    vus: list[str] = []
    for v in valeurs:
        for x in (v or "").split(","):
            x = x.strip()
            if x and x.lower() not in (y.lower() for y in vus):
                vus.append(x)
    return vus


def est_lu(b: dict) -> bool:
    p = b["progress"]
    return bool(p) and (p["finished"] or p["page"] >= b["pages"] - 1)


def _livres(c, where: str = "status = 'active'", params=()) -> list[dict]:
    prog = _progressions(c)
    return [_livre(r, prog) for r in c.execute(f"SELECT * FROM books WHERE {where}", params)]


def _resume_series(s, bs: list[dict]) -> dict:
    bs.sort(key=cle_tri_livre)
    vitrine = next((b for b in bs if b["kind"] == "tome" and b["number"] == 1), bs[0])
    annees = [b["year"] for b in bs if b["year"]]
    return {
        "id": s["uuid"], "uuid": s["uuid"], "name": s["name"], "count": len(bs),
        "cover": vitrine["id"], "color": vitrine["color"],
        "year_min": min(annees) if annees else None, "year_max": max(annees) if annees else None,
        "publisher": _liste(b["publisher"] for b in bs)[:2],
        "writers": _liste(b["writer"] for b in bs)[:4],
        "artists": _liste(b["penciller"] for b in bs)[:4],
        "genres": _liste(b["genre"] for b in bs)[:5],
        "summary": s["summary"] or vitrine["summary"] or next((b["summary"] for b in bs if b["summary"]), ""),
        "custom_summary": bool(s["summary"]),
        "added": max(b["added"] or 0 for b in bs),
        "read": sum(1 for b in bs if est_lu(b)),
        "pages": sum(b["pages"] or 0 for b in bs),
        "size": sum(b["size"] or 0 for b in bs),
        "rev": s["rev"],
        "stopped": s["stopped"],
        # série avec un album entamé, lu plus récemment que le dernier « arrêter de lire »
        "in_progress": any(b["progress"] and not est_lu(b) and b["progress"]["page"] > 0
                           and (b["progress"]["updated"] or 0) > (s["stopped"] or 0) for b in bs),
    }


def toutes_les_series() -> list[dict]:
    c = db.lire()
    try:
        livres = _livres(c)
        series = {r["uuid"]: r for r in c.execute("SELECT * FROM series")}
    finally:
        c.close()
    groupes: dict[str, list[dict]] = {}
    for b in livres:
        groupes.setdefault(b["series_uuid"], []).append(b)
    out = [_resume_series(series[su], bs) for su, bs in groupes.items() if su in series]
    out.sort(key=lambda s: cle_tri(s["name"]))
    return out


def serie(su: str) -> dict | None:
    c = db.lire()
    try:
        s = c.execute("SELECT * FROM series WHERE uuid = ?", (su,)).fetchone()
        livres = _livres(c, "status = 'active' AND series_uuid = ?", (su,))
    finally:
        c.close()
    if not s or not livres:
        return None
    r = _resume_series(s, livres)
    r["books"] = sorted(livres, key=cle_tri_livre)
    return r


def ajouts_recents(jours: int = 14, n: int = 60) -> list[dict]:
    """Albums entrés dans la bibliothèque ces derniers jours (liste « ingérés » de l'inbox)."""
    c = db.lire()
    try:
        livres = _livres(c, "status = 'active' AND added > ?", (time.time() - jours * 86400,))
        livres = _avec_series(c, livres)
    finally:
        c.close()
    livres.sort(key=lambda b: b["added"] or 0, reverse=True)
    return livres[:n]


def livre(u: str) -> dict | None:
    c = db.lire()
    try:
        prog = _progressions(c)
        r = c.execute("SELECT * FROM books WHERE uuid = ?", (u,)).fetchone()
        if not r:
            return None
        b = _livre(r, prog)
        s = c.execute("SELECT name FROM series WHERE uuid = ?", (b["series_uuid"],)).fetchone()
        voisins = _livres(c, "status = 'active' AND series_uuid = ?", (b["series_uuid"],))
    finally:
        c.close()
    b["series"] = s["name"] if s else ""
    voisins.sort(key=cle_tri_livre)
    i = next((i for i, x in enumerate(voisins) if x["id"] == u), None)
    b["prev"] = voisins[i - 1]["id"] if i else None
    b["next"] = voisins[i + 1]["id"] if i is not None and i + 1 < len(voisins) else None
    b["siblings"] = [{"id": x["id"], "label": x["label"], "title": x["title"]} for x in voisins]
    return b


def _avec_series(c, livres: list[dict]) -> list[dict]:
    noms = {r["uuid"]: r["name"] for r in c.execute("SELECT uuid, name FROM series")}
    for b in livres:
        b["series"] = noms.get(b["series_uuid"], "")
    return livres


def accueil() -> dict:
    c = db.lire()
    try:
        prog = _progressions(c)
        recents = [_livre(r, prog) for r in c.execute(
            "SELECT * FROM books WHERE status = 'active' ORDER BY added DESC LIMIT 24")]
        en_cours = []
        arretees = {r["uuid"]: r["stopped"] for r in c.execute("SELECT uuid, stopped FROM series WHERE stopped IS NOT NULL")}
        for p in sorted(prog.values(), key=lambda p: -p["updated"]):
            if p["finished"] or p["page"] >= (p["pages"] or 1) - 1:
                continue
            r = c.execute("SELECT * FROM books WHERE uuid = ? AND status = 'active'", (p["book_uuid"],)).fetchone()
            if r and p["updated"] <= arretees.get(r["series_uuid"], 0):
                continue                      # série arrêtée, pas relue depuis
            if r:
                en_cours.append(_livre(r, prog))
            if len(en_cours) >= 12:
                break
        _avec_series(c, recents)
        _avec_series(c, en_cours)
        st = c.execute("SELECT COUNT(*) n, COUNT(DISTINCT series_uuid) s, COALESCE(SUM(pages),0) p, "
                       "COALESCE(SUM(size),0) o FROM books WHERE status = 'active'").fetchone()
    finally:
        c.close()
    return {"recent": recents, "continue": en_cours,
            "stats": {"books": st["n"], "series": st["s"], "pages": st["p"], "bytes": st["o"]}}


def recherche(q: str) -> dict:
    q = q.strip().lower()
    if not q:
        return {"series": [], "books": []}
    series = [s for s in toutes_les_series()
              if q in s["name"].lower() or any(q in a.lower() for a in s["writers"] + s["artists"])][:8]
    m = f"%{q}%"
    c = db.lire()
    try:
        livres = _avec_series(c, _livres(c, "status = 'active' AND (lower(title) LIKE ? OR lower(writer) LIKE ? "
                                            "OR lower(penciller) LIKE ? OR lower(path) LIKE ?) LIMIT 12", (m,) * 4))
    finally:
        c.close()
    return {"series": series, "books": livres}


def noms_series() -> list[str]:
    c = db.lire()
    try:
        return [r["name"] for r in c.execute(
            "SELECT name FROM series WHERE uuid IN (SELECT series_uuid FROM books WHERE status = 'active') "
            "ORDER BY name COLLATE NOCASE")]
    finally:
        c.close()


def corbeille() -> list[dict]:
    c = db.lire()
    try:
        return _avec_series(c, _livres(c, "status IN ('trash', 'missing') ORDER BY trashed_at DESC"))
    finally:
        c.close()


def historique(n: int = 200) -> list[dict]:
    c = db.lire()
    try:
        return [dict(r) for r in c.execute("SELECT * FROM history ORDER BY id DESC LIMIT ?", (n,))]
    finally:
        c.close()


# --------------------------------------------------------------------------- progression
def enregistrer_progression(u: str, page: int, finished: bool | None = None, updated: float | None = None,
                            device: str = "web") -> dict | None:
    """Fusion « la lecture la plus récente gagne ». Retourne l'état retenu."""
    with db.transaction() as c:
        b = c.execute("SELECT pages FROM books WHERE uuid = ?", (u,)).fetchone()
        if not b:
            return None
        updated = updated or time.time()
        actuel = c.execute("SELECT * FROM progress WHERE book_uuid = ?", (u,)).fetchone()
        if actuel and actuel["updated"] >= updated:
            return dict(actuel)
        fini = bool(finished) if finished is not None else page >= (b["pages"] or 1) - 1
        rev = db.nouvelle_rev(c)
        c.execute("INSERT OR REPLACE INTO progress (book_uuid, page, pages, finished, updated, device, rev) "
                  "VALUES (?, ?, ?, ?, ?, ?, ?)", (u, max(0, page), b["pages"], int(fini), updated, device, rev))
        return dict(c.execute("SELECT * FROM progress WHERE book_uuid = ?", (u,)).fetchone())


def effacer_progression(u: str, device: str = "web") -> None:
    # on garde une ligne « page 0, non lu » datée : la remise à zéro se propage aussi aux appareils
    with db.transaction() as c:
        b = c.execute("SELECT pages FROM books WHERE uuid = ?", (u,)).fetchone()
        if b:
            c.execute("INSERT OR REPLACE INTO progress (book_uuid, page, pages, finished, updated, device, rev) "
                      "VALUES (?, 0, ?, 0, ?, ?, ?)", (u, b["pages"], time.time(), device, db.nouvelle_rev(c)))


def arreter_lecture(su: str, quand: float | None = None, nom_appareil: str = "") -> dict | None:
    """« Arrêter de lire » : la série quitte les en-cours (la progression est conservée).
    Elle y revient d'elle-même dès qu'un de ses albums est relu après cette date."""
    with db.transaction() as c:
        s = c.execute("SELECT name, stopped FROM series WHERE uuid = ?", (su,)).fetchone()
        if not s:
            return None
        quand = quand or time.time()
        if (s["stopped"] or 0) >= quand:      # synchro hors ligne : la date la plus récente gagne
            return {"stopped": s["stopped"]}
        c.execute("UPDATE series SET stopped = ?, rev = ? WHERE uuid = ?", (quand, db.nouvelle_rev(c), su))
        db.historique(c, "lecture arrêtée", s["name"] + (f" (depuis {nom_appareil})" if nom_appareil else ""))
    return {"stopped": quand}


# --------------------------------------------------------------------------- synchro (app)
def synchro(depuis: int) -> dict:
    c = db.lire()
    try:
        rev = int(c.execute("SELECT value FROM meta WHERE key = 'rev'").fetchone()[0])
        series = [{"uuid": r["uuid"], "name": r["name"], "summary": r["summary"], "stopped": r["stopped"], "rev": r["rev"]}
                  for r in c.execute("SELECT * FROM series WHERE rev > ?", (depuis,))]
        prog = _progressions(c)
        livres = []
        for r in c.execute("SELECT * FROM books WHERE status = 'active' AND rev > ?", (depuis,)):
            b = _livre(r, prog)
            livres.append({k: b[k] for k in (
                "uuid", "series_uuid", "kind", "number", "number_end", "title", "label", "year", "publisher",
                "writer", "penciller", "colorist", "genre", "summary", "web", "lang", "manga", "pages", "size",
                "added", "color", "cover_rev", "rev", "filename")})
        supprimes = [dict(r) for r in c.execute("SELECT uuid, kind FROM tombstones WHERE rev > ?", (depuis,))]
        progression = [{"uuid": r["book_uuid"], "page": r["page"], "pages": r["pages"],
                        "finished": bool(r["finished"]), "updated": r["updated"]}
                       for r in c.execute("SELECT * FROM progress WHERE rev > ?", (depuis,))]
    finally:
        c.close()
    return {"rev": rev, "since": depuis, "series": series, "books": livres, "deleted": supprimes,
            "progress": progression}


# --------------------------------------------------------------------------- appareils
_codes: dict[str, float] = {}


def nouveau_code() -> dict:
    for k in [k for k, t in _codes.items() if t < time.time()]:
        _codes.pop(k)
    code = f"{secrets.randbelow(1_000_000):06d}"
    _codes[code] = time.time() + 600
    return {"code": code, "expires": _codes[code]}


def appairer(code: str, nom: str) -> str | None:
    t = _codes.pop((code or "").strip(), None)
    if not t or t < time.time():
        return None
    token = secrets.token_urlsafe(32)
    with db.transaction() as c:
        c.execute("INSERT INTO devices VALUES (?, ?, ?, ?)", (token, nom[:60] or "Appareil", time.time(), time.time()))
        db.historique(c, "appareil appairé", nom)
    return token


def appareil(token: str) -> dict | None:
    c = db.lire()
    try:
        r = c.execute("SELECT * FROM devices WHERE token = ?", (token,)).fetchone()
        if r and time.time() - (r["last_seen"] or 0) > 60:
            c.execute("UPDATE devices SET last_seen = ? WHERE token = ?", (time.time(), token))
        return dict(r) if r else None
    finally:
        c.close()


def appareils() -> list[dict]:
    c = db.lire()
    try:
        return [{"id": r["token"][:8], "name": r["name"], "created": r["created"], "last_seen": r["last_seen"]}
                for r in c.execute("SELECT * FROM devices ORDER BY last_seen DESC")]
    finally:
        c.close()


def revoquer(prefixe: str) -> None:
    with db.transaction() as c:
        for r in c.execute("SELECT name FROM devices WHERE substr(token, 1, 8) = ?", (prefixe,)).fetchall():
            db.historique(c, "appareil révoqué", r["name"] or prefixe)
        c.execute("DELETE FROM devices WHERE substr(token, 1, 8) = ?", (prefixe,))
