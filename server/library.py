"""Index de la bibliothèque : lecture des CBZ (ComicInfo.xml), miniatures, pages, progression de lecture.

L'index est une base SQLite (data/comicbase.db) mise à jour de façon incrémentale :
seuls les fichiers nouveaux ou modifiés (taille / date) sont rouverts. Le disque D: est un
disque USB lent, donc on évite au maximum de relire les archives.
"""
from __future__ import annotations

import hashlib
import io
import re
import sqlite3
import threading
import time
import xml.etree.ElementTree as ET
import zipfile
from collections import OrderedDict
from pathlib import Path

from PIL import Image

from .config import BIBLIO, COVERS, DB

EXT_IMAGES = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".avif"}
MIME = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
        ".gif": "image/gif", ".bmp": "image/bmp", ".avif": "image/avif"}
COVER_LARGEUR = 600

_verrou_db = threading.Lock()
_verrou_disque = threading.Semaphore(2)   # pas plus de 2 lectures d'archives en parallèle sur le disque USB


# --------------------------------------------------------------------------- utilitaires
def _id(texte: str, n: int = 12) -> str:
    return hashlib.sha1(texte.lower().encode("utf-8")).hexdigest()[:n]


def tri_naturel(s: str):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def connexion() -> sqlite3.Connection:
    c = sqlite3.connect(DB, timeout=30)
    c.row_factory = sqlite3.Row
    return c


def initialiser() -> None:
    with connexion() as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript("""
        CREATE TABLE IF NOT EXISTS books (
            id TEXT PRIMARY KEY, path TEXT UNIQUE, series_id TEXT, series TEXT, filename TEXT,
            kind TEXT, number REAL, label TEXT, title TEXT, year INTEGER, publisher TEXT,
            writer TEXT, penciller TEXT, colorist TEXT, genre TEXT, summary TEXT, notes TEXT, web TEXT,
            pages INTEGER, manga INTEGER, lang TEXT, size INTEGER, mtime REAL, added REAL,
            color TEXT, cover_ok INTEGER DEFAULT 0, sorted_auto INTEGER DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS books_series ON books(series_id);
        CREATE TABLE IF NOT EXISTS progress (
            path TEXT PRIMARY KEY, page INTEGER, pages INTEGER, updated REAL
        );
        """)


# --------------------------------------------------------------------------- lecture d'un CBZ
def pages_archive(z: zipfile.ZipFile) -> list[str]:
    noms = [n for n in z.namelist()
            if not n.endswith("/") and "__MACOSX" not in n and not Path(n).name.startswith(".")
            and Path(n).suffix.lower() in EXT_IMAGES]
    return sorted(noms, key=tri_naturel)


def lire_comicinfo(z: zipfile.ZipFile) -> dict:
    nom = next((n for n in z.namelist() if Path(n).name.lower() == "comicinfo.xml"), None)
    if not nom:
        return {}
    try:
        racine = ET.fromstring(z.read(nom))
    except ET.ParseError:
        return {}
    return {el.tag.split("}")[-1]: (el.text or "").strip() for el in racine}


RE_INTEGRALE = re.compile(r"Intégrale(?:\s+T?(\d+(?:[.,]\d+)?))?(?:\s+à\s+T?(\d+))?", re.I)
RE_TOME = re.compile(r"\s-\sT(\d+(?:[.,]\d+)?)(?:\s-\s(.+))?$")
RE_HS = re.compile(r"\s-\sHS\s?(\d+)?(?:\s-\s(.+))?$", re.I)


def analyser(chemin: Path, info: dict) -> dict:
    """Déduit type / numéro / libellé / titre à partir du ComicInfo et, à défaut, du nom de fichier."""
    stem = chemin.stem
    serie = info.get("Series") or chemin.parent.name
    fmt = (info.get("Format") or "").lower()
    numero = info.get("Number") or ""
    titre = info.get("Title") or ""
    kind, label, number = "tome", "", None

    m_int = RE_INTEGRALE.search(stem)
    if "intégrale" in fmt or "integrale" in fmt or (m_int and " - Intégrale" in stem):
        kind = "integrale"
        a, b = (m_int.group(1), m_int.group(2)) if m_int else (None, None)
        number = float(a.replace(",", ".")) if a else (float(numero) if _est_nombre(numero) else None)
        if a and b:
            label = f"Intégrale T{int(float(a))} à T{int(b)}"
        elif number is not None:
            label = f"Intégrale {int(number)}"
        else:
            label = "Intégrale"
    elif "hors" in fmt or RE_HS.search(stem):
        kind = "hs"
        number = float(numero) if _est_nombre(numero) else None
        m = RE_HS.search(stem)
        if number is None and m and m.group(1):
            number = float(m.group(1))
        label = f"Hors-série {int(number)}" if number is not None else "Hors-série"
        if not titre and m and m.group(2):
            titre = m.group(2)
    elif "one-shot" in fmt:
        kind, label = "oneshot", "One-shot"
    else:
        number = float(numero) if _est_nombre(numero) else None
        m = RE_TOME.search(stem)
        if number is None and m:
            number = float(m.group(1).replace(",", "."))
        if not titre and m and m.group(2):
            titre = m.group(2)
        if number is not None:
            label = f"Tome {number:g}"
        else:
            kind, label = "oneshot", ""

    if not titre:
        # « Série - Intégrale T01 à T07 - Titre » → « Titre »
        morceaux = stem.split(" - ")
        titre = morceaux[-1] if len(morceaux) > 1 and not RE_INTEGRALE.fullmatch(morceaux[-1]) else ""
    if titre.strip().lower() == serie.strip().lower():
        titre = ""
    return {"series": serie, "kind": kind, "number": number, "label": label, "title": titre}


def _est_nombre(s: str) -> bool:
    try:
        float(s)
        return True
    except (TypeError, ValueError):
        return False


def _annee(s: str):
    try:
        return int(s)
    except (TypeError, ValueError):
        return None


def lire_livre(chemin: Path) -> dict:
    with _verrou_disque, zipfile.ZipFile(chemin) as z:
        info = lire_comicinfo(z)
        pages = pages_archive(z)
    a = analyser(chemin, info)
    return {
        **a,
        "year": _annee(info.get("Year")),
        "publisher": info.get("Publisher", ""),
        "writer": info.get("Writer", ""),
        "penciller": info.get("Penciller", ""),
        "colorist": info.get("Colorist", ""),
        "genre": info.get("Genre", ""),
        "summary": info.get("Summary", ""),
        "notes": info.get("Notes", ""),
        "web": info.get("Web", ""),
        "pages": len(pages),
        "manga": 1 if info.get("Manga", "").startswith("YesAndRightToLeft") else 0,
        "lang": info.get("LanguageISO", ""),
        "sorted_auto": 1 if "Trié automatiquement" in info.get("Notes", "") else 0,
    }


# --------------------------------------------------------------------------- scan incrémental
class Scanner:
    def __init__(self):
        self.en_cours = False
        self.dernier: float | None = None
        self.erreurs: list[str] = []
        self._verrou = threading.Lock()
        self.version = 0  # incrémentée à chaque changement de l'index (pour le cache côté front)

    def fichiers(self) -> list[Path]:
        trouves = []
        if not BIBLIO.exists():
            return trouves
        for d in BIBLIO.iterdir():
            if d.is_dir() and not d.name.startswith(("_", ".")):
                trouves += [f for f in d.rglob("*") if f.suffix.lower() == ".cbz" and f.is_file()]
        return trouves

    def scanner(self) -> dict:
        if not self._verrou.acquire(blocking=False):
            return {"deja": True}
        self.en_cours = True
        ajoutes = modifies = supprimes = 0
        erreurs = []
        try:
            fichiers = self.fichiers()
            with connexion() as c:
                connus = {r["path"]: (r["size"], r["mtime"], r["added"])
                          for r in c.execute("SELECT path, size, mtime, added FROM books")}
            vus = set()
            for f in fichiers:
                rel = str(f.relative_to(BIBLIO))
                vus.add(rel)
                st = f.stat()
                ancien = connus.get(rel)
                if ancien and ancien[0] == st.st_size and abs(ancien[1] - st.st_mtime) < 1:
                    continue
                try:
                    d = lire_livre(f)
                except Exception as e:  # archive illisible : on la signale mais on continue
                    erreurs.append(f"{rel} : {e}")
                    continue
                d.update(id=_id(rel), path=rel, series_id=_id(f.parent.relative_to(BIBLIO).parts[0], 10),
                         filename=f.name, size=st.st_size, mtime=st.st_mtime,
                         added=ancien[2] if ancien else st.st_ctime)
                # la série affichée est le dossier (le ComicInfo peut différer légèrement)
                d["series"] = f.relative_to(BIBLIO).parts[0]
                cols = list(d)
                with _verrou_db, connexion() as c:
                    c.execute(f"INSERT OR REPLACE INTO books ({','.join(cols)}, cover_ok) "
                              f"VALUES ({','.join('?' * len(cols))}, 0)", [d[k] for k in cols])
                if ancien:
                    modifies += 1
                else:
                    ajoutes += 1
            disparus = set(connus) - vus
            if disparus:
                with _verrou_db, connexion() as c:
                    c.executemany("DELETE FROM books WHERE path = ?", [(p,) for p in disparus])
                supprimes = len(disparus)
            if ajoutes or modifies or supprimes:
                self.version += 1
            self.erreurs = erreurs
            self.dernier = time.time()
        finally:
            self.en_cours = False
            self._verrou.release()
        generer_couvertures_manquantes()
        return {"ajoutes": ajoutes, "modifies": modifies, "supprimes": supprimes, "erreurs": erreurs}


scanner = Scanner()


# --------------------------------------------------------------------------- couvertures
def chemin_couverture(book_id: str) -> Path:
    return COVERS / f"{book_id}.webp"


def couleur_dominante(img: Image.Image) -> str:
    """Couleur d'ambiance : teinte dominante un peu saturée, utilisée pour les fonds."""
    petit = img.convert("RGB").resize((48, 48))
    pal = petit.quantize(colors=6, method=Image.Quantize.MEDIANCUT)
    couleurs = sorted(pal.convert("RGB").getcolors(48 * 48) or [], reverse=True)

    def score(c):
        n, (r, g, b) = c
        mx, mn = max(r, g, b), min(r, g, b)
        sat = (mx - mn) / mx if mx else 0
        lum = mx / 255
        return n * (0.35 + sat) * (0.4 if lum < 0.12 or lum > 0.95 else 1)

    _, (r, g, b) = max(couleurs, key=score) if couleurs else (0, (60, 60, 70))
    return f"#{r:02x}{g:02x}{b:02x}"


def generer_couverture(book_id: str) -> Path | None:
    dest = chemin_couverture(book_id)
    if dest.exists():
        return dest
    with connexion() as c:
        r = c.execute("SELECT path FROM books WHERE id = ?", (book_id,)).fetchone()
    if not r:
        return None
    src = BIBLIO / r["path"]
    try:
        with _verrou_disque, zipfile.ZipFile(src) as z:
            pages = pages_archive(z)
            if not pages:
                return None
            donnees = z.read(pages[0])
        img = Image.open(io.BytesIO(donnees))
        img.draft("RGB", (COVER_LARGEUR * 2, COVER_LARGEUR * 3))  # décodage JPEG réduit = rapide
        img = img.convert("RGB")
        # double page en couverture : on garde la moitié droite (la première de couverture)
        if img.width > img.height * 1.15:
            img = img.crop((img.width // 2, 0, img.width, img.height))
        couleur = couleur_dominante(img)
        img.thumbnail((COVER_LARGEUR, COVER_LARGEUR * 2), Image.Resampling.LANCZOS)
        tmp = dest.with_suffix(".tmp")
        img.save(tmp, "WEBP", quality=82, method=5)
        tmp.replace(dest)
        with _verrou_db, connexion() as c:
            c.execute("UPDATE books SET cover_ok = 1, color = ? WHERE id = ?", (couleur, book_id))
        return dest
    except Exception:
        return None


_verrou_couv = threading.Lock()


def generer_couvertures_manquantes() -> None:
    if not _verrou_couv.acquire(blocking=False):
        return
    try:
        with connexion() as c:
            ids = [r["id"] for r in c.execute("SELECT id FROM books WHERE cover_ok = 0 ORDER BY added DESC")]
        for i in ids:
            if chemin_couverture(i).exists():
                chemin_couverture(i).unlink()   # le fichier a changé : on régénère
            generer_couverture(i)
        if ids:
            scanner.version += 1
        # ménage : miniatures orphelines
        with connexion() as c:
            valides = {r["id"] for r in c.execute("SELECT id FROM books")}
        for f in COVERS.glob("*.webp"):
            if f.stem not in valides:
                f.unlink(missing_ok=True)
    finally:
        _verrou_couv.release()


# --------------------------------------------------------------------------- pages (lecteur)
_cache_pages: OrderedDict[str, list[str]] = OrderedDict()


def page(book_id: str, n: int) -> tuple[bytes, str] | None:
    with connexion() as c:
        r = c.execute("SELECT path, mtime FROM books WHERE id = ?", (book_id,)).fetchone()
    if not r:
        return None
    src = BIBLIO / r["path"]
    cle = f"{book_id}:{r['mtime']}"
    with _verrou_disque, zipfile.ZipFile(src) as z:
        if cle not in _cache_pages:
            _cache_pages[cle] = pages_archive(z)
            while len(_cache_pages) > 64:
                _cache_pages.popitem(last=False)
        pages = _cache_pages[cle]
        if not 0 <= n < len(pages):
            return None
        nom = pages[n]
        return z.read(nom), MIME.get(Path(nom).suffix.lower(), "application/octet-stream")


# --------------------------------------------------------------------------- requêtes pour l'API
def _livre(r: sqlite3.Row, prog: dict) -> dict:
    d = dict(r)
    p = prog.get(d["path"])
    d["progress"] = {"page": p["page"], "pages": p["pages"], "updated": p["updated"]} if p else None
    d.pop("cover_ok", None)
    return d


def _progressions(c) -> dict:
    return {r["path"]: dict(r) for r in c.execute("SELECT * FROM progress")}


ORDRE_KIND = {"integrale": 0, "tome": 1, "oneshot": 2, "hs": 3}


def cle_tri_livre(b: dict):
    return (ORDRE_KIND.get(b["kind"], 9), b["number"] if b["number"] is not None else 1e9, tri_naturel(b["filename"]))


def _liste(valeurs) -> list[str]:
    vus = []
    for v in valeurs:
        for x in (v or "").split(","):
            x = x.strip()
            if x and x not in vus:
                vus.append(x)
    return vus


def toutes_les_series() -> list[dict]:
    with connexion() as c:
        prog = _progressions(c)
        livres = [_livre(r, prog) for r in c.execute("SELECT * FROM books")]
    groupes: dict[str, list[dict]] = {}
    for b in livres:
        groupes.setdefault(b["series_id"], []).append(b)
    series = []
    for sid, bs in groupes.items():
        bs.sort(key=cle_tri_livre)
        # couverture de série : le tome 1 s'il existe, sinon le premier
        vitrine = next((b for b in bs if b["kind"] == "tome" and b["number"] == 1), bs[0])
        annees = [b["year"] for b in bs if b["year"]]
        lus = sum(1 for b in bs if b["progress"] and b["progress"]["page"] >= b["pages"] - 1)
        series.append({
            "id": sid,
            "name": bs[0]["series"],
            "count": len(bs),
            "cover": vitrine["id"],
            "color": vitrine["color"],
            "year_min": min(annees) if annees else None,
            "year_max": max(annees) if annees else None,
            "publisher": _liste(b["publisher"] for b in bs)[:2],
            "writers": _liste(b["writer"] for b in bs)[:4],
            "artists": _liste(b["penciller"] for b in bs)[:4],
            "genres": _liste(b["genre"] for b in bs)[:5],
            "summary": vitrine["summary"] or next((b["summary"] for b in bs if b["summary"]), ""),
            "added": max(b["added"] for b in bs),
            "read": lus,
            "pages": sum(b["pages"] for b in bs),
        })
    series.sort(key=lambda s: tri_naturel(_sans_article(s["name"])))
    return series


def _sans_article(nom: str) -> str:
    return re.sub(r"^(le |la |les |l'|the |un |une )", "", nom.lower())


def serie(series_id: str) -> dict | None:
    s = next((s for s in toutes_les_series() if s["id"] == series_id), None)
    if not s:
        return None
    with connexion() as c:
        prog = _progressions(c)
        livres = [_livre(r, prog) for r in c.execute("SELECT * FROM books WHERE series_id = ?", (series_id,))]
    livres.sort(key=cle_tri_livre)
    s["books"] = livres
    return s


def livre(book_id: str) -> dict | None:
    with connexion() as c:
        prog = _progressions(c)
        r = c.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
        if not r:
            return None
        b = _livre(r, prog)
        voisins = [_livre(x, prog) for x in c.execute("SELECT * FROM books WHERE series_id = ?", (b["series_id"],))]
    voisins.sort(key=cle_tri_livre)
    i = next(i for i, x in enumerate(voisins) if x["id"] == book_id)
    b["prev"] = voisins[i - 1]["id"] if i > 0 else None
    b["next"] = voisins[i + 1]["id"] if i + 1 < len(voisins) else None
    b["siblings"] = [{"id": x["id"], "label": x["label"], "title": x["title"]} for x in voisins]
    return b


def accueil() -> dict:
    with connexion() as c:
        prog = _progressions(c)
        recents = [_livre(r, prog) for r in c.execute("SELECT * FROM books ORDER BY added DESC LIMIT 24")]
        en_cours = []
        for p in sorted(prog.values(), key=lambda p: -p["updated"]):
            if p["page"] >= (p["pages"] or 1) - 1:
                continue
            r = c.execute("SELECT * FROM books WHERE path = ?", (p["path"],)).fetchone()
            if r:
                en_cours.append(_livre(r, prog))
            if len(en_cours) >= 12:
                break
        stats = c.execute("SELECT COUNT(*) n, COUNT(DISTINCT series_id) s, COALESCE(SUM(pages),0) p, "
                          "COALESCE(SUM(size),0) o FROM books").fetchone()
    return {"recent": recents, "continue": en_cours,
            "stats": {"books": stats["n"], "series": stats["s"], "pages": stats["p"], "bytes": stats["o"]}}


def recherche(q: str) -> dict:
    q = q.strip().lower()
    if not q:
        return {"series": [], "books": []}
    series = [s for s in toutes_les_series()
              if q in s["name"].lower() or any(q in a.lower() for a in s["writers"] + s["artists"])][:8]
    motif = f"%{q}%"
    with connexion() as c:
        prog = _progressions(c)
        livres = [_livre(r, prog) for r in c.execute(
            "SELECT * FROM books WHERE lower(title) LIKE ? OR lower(series) LIKE ? OR lower(writer) LIKE ? "
            "OR lower(penciller) LIKE ? OR lower(filename) LIKE ? LIMIT 12", (motif,) * 5)]
    return {"series": series, "books": livres}


def enregistrer_progression(book_id: str, page_: int) -> None:
    with connexion() as c:
        r = c.execute("SELECT path, pages FROM books WHERE id = ?", (book_id,)).fetchone()
    if not r:
        return
    with _verrou_db, connexion() as c:
        c.execute("INSERT OR REPLACE INTO progress (path, page, pages, updated) VALUES (?, ?, ?, ?)",
                  (r["path"], max(0, page_), r["pages"], time.time()))


def effacer_progression(book_id: str) -> None:
    with connexion() as c:
        r = c.execute("SELECT path FROM books WHERE id = ?", (book_id,)).fetchone()
    if r:
        with _verrou_db, connexion() as c:
            c.execute("DELETE FROM progress WHERE path = ?", (r["path"],))
