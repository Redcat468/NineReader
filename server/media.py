"""Gestion des fichiers de la bibliothèque. C'est le SEUL endroit qui touche à la bibliothèque (hors script de tri).

Principes de robustesse :
- chaque album a un UUID permanent, inscrit dans le commentaire de l'archive CBZ (« ninereader:uuid=… ») :
  l'identité survit aux renommages, déplacements et même à une reconstruction complète de la base ;
- toutes les écritures passent par DISQUE (un seul chantier disque à la fois, tri compris) ;
- réécriture d'un CBZ = fichier temporaire dans le même dossier + vérification + remplacement atomique ;
- rien n'est supprimé directement : corbeille (_CORBEILLE) puis purge explicite ou après 30 jours ;
- si la bibliothèque est inaccessible (disque débranché) ou si trop de fichiers « disparaissent »
  d'un coup, le scan s'arrête sans rien marquer.
"""
from __future__ import annotations

import hashlib
import io
import logging
import os
import re
import shutil
import threading
import time
import uuid as uuidlib
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image

from . import db
from .config import BIBLIO, COVERS
from .naming import nom_fichier, nom_propre

log = logging.getLogger("ninereader")

DISQUE = threading.RLock()
CORBEILLE = BIBLIO / "_CORBEILLE"
AMELIORATIONS = BIBLIO / "_AMELIORATIONS"   # originaux des albums améliorés (voir amelioration.py)
PREFIXE_UUID = b"ninereader:uuid="
EXT_IMAGES = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".avif"}
MIME = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
        ".gif": "image/gif", ".bmp": "image/bmp", ".avif": "image/avif"}
DUREE_CORBEILLE = 30 * 86400
COVER_LARGEUR = 600


class ErreurMedia(Exception):
    pass


# =========================================================================== lecture des CBZ
def tri_naturel(s: str):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def pages_archive(z: zipfile.ZipFile) -> list[str]:
    noms = [n for n in z.namelist()
            if not n.endswith("/") and "__MACOSX" not in n and not Path(n).name.startswith(".")
            and Path(n).suffix.lower() in EXT_IMAGES]
    return sorted(noms, key=tri_naturel)


def lire_uuid(chemin: Path) -> str | None:
    try:
        with zipfile.ZipFile(chemin) as z:
            c = z.comment or b""
    except (zipfile.BadZipFile, OSError):
        return None
    if c.startswith(PREFIXE_UUID):
        u = c[len(PREFIXE_UUID):].decode("ascii", "ignore").strip()
        try:
            return str(uuidlib.UUID(u))
        except ValueError:
            return None
    return None


def ecrire_uuid(chemin: Path, u: str) -> None:
    """Inscrit l'UUID dans le commentaire de l'archive : seul le répertoire central est réécrit (instantané)."""
    with zipfile.ZipFile(chemin, "a") as z:
        n = len(z.namelist())
        z.comment = PREFIXE_UUID + u.encode("ascii")
    with zipfile.ZipFile(chemin) as z:  # vérification
        if len(z.namelist()) != n or lire_uuid(chemin) != u:
            raise ErreurMedia(f"Vérification de l'UUID échouée pour {chemin.name}")


def empreinte(chemin: Path) -> str:
    """Empreinte rapide (taille + début + fin du fichier) pour reconnaître un fichier sans UUID."""
    h = hashlib.sha1()
    taille = chemin.stat().st_size
    h.update(str(taille).encode())
    with open(chemin, "rb") as f:
        h.update(f.read(65536))
        if taille > 131072:
            f.seek(-65536, os.SEEK_END)
            h.update(f.read(65536))
    return h.hexdigest()[:20]


def lire_comicinfo(z: zipfile.ZipFile) -> dict:
    nom = next((n for n in z.namelist() if Path(n).name.lower() == "comicinfo.xml"), None)
    if not nom:
        return {}
    try:
        racine = ET.fromstring(z.read(nom))
    except ET.ParseError:
        return {}
    return {el.tag.split("}")[-1]: (el.text or "").strip() for el in racine}


RE_INTEGRALE = re.compile(r"Intégrale(?:\s+T?(\d+(?:[.,]\d+)?))?(?:\s+à\s+T?(\d+(?:[.,]\d+)?))?", re.I)
RE_TOME = re.compile(r"\s-\sT(\d+(?:[.,]\d+)?)(?:\s-\s(.+))?$")
RE_HS = re.compile(r"\s-\sHS\s?(\d+)?(?:\s-\s(.+))?$", re.I)


def _f(s):
    try:
        return float(str(s).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _annee(s):
    try:
        return int(s)
    except (TypeError, ValueError):
        return None


def analyser(stem: str, serie: str, info: dict) -> dict:
    """Type / numéro / titre depuis le ComicInfo et, à défaut, le nom du fichier."""
    fmt = (info.get("Format") or "").lower()
    numero = _f(info.get("Number"))
    titre = info.get("Title") or ""
    kind, n, n2 = "tome", None, None
    m_int = RE_INTEGRALE.search(stem)
    if "intégrale" in fmt or "integrale" in fmt or (m_int and " - Intégrale" in stem):
        kind = "integrale"
        if m_int and m_int.group(1):
            n = _f(m_int.group(1))
            n2 = _f(m_int.group(2)) if m_int.group(2) else None
        else:
            n = numero
    elif "hors" in fmt or RE_HS.search(stem):
        kind = "hs"
        m = RE_HS.search(stem)
        n = numero if numero is not None else (_f(m.group(1)) if m and m.group(1) else None)
        if not titre and m and m.group(2):
            titre = m.group(2)
    elif "one-shot" in fmt:
        kind = "oneshot"
    else:
        m = RE_TOME.search(stem)
        n = numero if numero is not None else (_f(m.group(1)) if m else None)
        if not titre and m and m.group(2):
            titre = m.group(2)
        if n is None:
            kind = "oneshot"
    if not titre:
        morceaux = stem.split(" - ")
        if len(morceaux) > 1 and not RE_INTEGRALE.fullmatch(morceaux[-1]):
            titre = morceaux[-1]
        elif kind == "oneshot":
            titre = stem
    if titre.strip().lower() == serie.strip().lower():
        titre = ""
    return {"kind": kind, "number": n, "number_end": n2, "title": titre}


def lire_infos(chemin: Path, serie: str) -> dict:
    with zipfile.ZipFile(chemin) as z:
        info = lire_comicinfo(z)
        pages = pages_archive(z)
    return {
        **analyser(chemin.stem, serie, info),
        "year": _annee(info.get("Year")), "publisher": info.get("Publisher", ""),
        "writer": info.get("Writer", ""), "penciller": info.get("Penciller", ""),
        "colorist": info.get("Colorist", ""), "genre": info.get("Genre", ""),
        "summary": info.get("Summary", ""), "notes": info.get("Notes", ""), "web": info.get("Web", ""),
        "lang": info.get("LanguageISO", ""),
        "manga": 1 if info.get("Manga", "").startswith("YesAndRightToLeft") else 0,
        "pages": len(pages),
    }


# =========================================================================== écriture des CBZ
def comicinfo_xml(b: dict, serie: str) -> str:
    def nombre(x):
        return "" if x is None else (str(int(x)) if float(x).is_integer() else str(x))
    champs = {
        "Title": b.get("title") or "",
        "Series": serie,
        "Number": nombre(b.get("number")),
        "Summary": b.get("summary") or "",
        "Notes": b.get("notes") or "",
        "Year": str(b["year"]) if b.get("year") else "",
        "Writer": b.get("writer") or "", "Penciller": b.get("penciller") or "",
        "Colorist": b.get("colorist") or "", "Publisher": b.get("publisher") or "",
        "Genre": b.get("genre") or "", "Web": b.get("web") or "",
        "PageCount": str(b.get("pages") or ""), "LanguageISO": b.get("lang") or "",
        "Format": {"integrale": "Intégrale", "oneshot": "One-Shot", "hs": "Hors-série"}.get(b.get("kind"), ""),
        "Manga": "YesAndRightToLeft" if b.get("manga") else "No",
    }
    lignes = ['<?xml version="1.0" encoding="utf-8"?>',
              '<ComicInfo xmlns:xsd="http://www.w3.org/2001/XMLSchema" '
              'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">']
    lignes += [f"  <{k}>{escape(v)}</{k}>" for k, v in champs.items() if v]
    lignes.append("</ComicInfo>")
    return "\n".join(lignes)


def reecrire_cbz(src: Path, dest_tmp: Path, xml: str, u: str) -> None:
    """Copie les pages telles quelles + nouveau ComicInfo.xml + UUID, puis vérifie le résultat."""
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dest_tmp, "w", allowZip64=True) as zout:
        n = 0
        for info in zin.infolist():
            if Path(info.filename).name.lower() == "comicinfo.xml" or info.is_dir():
                continue
            zout.writestr(info, zin.read(info.filename))
            n += 1
        zout.writestr("ComicInfo.xml", xml, compress_type=zipfile.ZIP_DEFLATED)
        zout.comment = PREFIXE_UUID + u.encode("ascii")
    with zipfile.ZipFile(dest_tmp) as z:
        if len(z.namelist()) != n + 1 or z.testzip() is not None:
            raise ErreurMedia("Le CBZ réécrit est invalide")


def _meme_fichier(a: Path, b: Path) -> bool:
    return str(a).lower() == str(b).lower()


def _cible_libre(dest: Path, src: Path | None) -> Path:
    if not dest.exists() or (src and _meme_fichier(dest, src)):
        return dest
    i = 2
    while True:
        c = dest.with_name(f"{dest.stem} ({i}){dest.suffix}")
        if not c.exists() or (src and _meme_fichier(c, src)):
            return c
        i += 1


def _nettoyer_dossier(d: Path) -> None:
    """Supprime un dossier de série devenu vide (jamais la racine ni un dossier système)."""
    try:
        if d != BIBLIO and d.parent == BIBLIO and not d.name.startswith("_") and not any(d.iterdir()):
            d.rmdir()
    except OSError:
        pass


# =========================================================================== séries
def serie_par_nom(c, nom: str, creer: bool = True) -> str | None:
    nom = nom_propre(nom)
    r = c.execute("SELECT uuid FROM series WHERE name = ? COLLATE NOCASE", (nom,)).fetchone()
    if r:
        return r["uuid"]
    if not creer:
        return None
    u = str(uuidlib.uuid4())
    c.execute("INSERT INTO series (uuid, name, rev, created, updated) VALUES (?, ?, ?, ?, ?)",
              (u, nom, db.nouvelle_rev(c), time.time(), time.time()))
    return u


def _nom_serie(c, su: str) -> str:
    return c.execute("SELECT name FROM series WHERE uuid = ?", (su,)).fetchone()["name"]


def chemin_canonique(c, b) -> str:
    serie = _nom_serie(c, b["series_uuid"])
    return str(Path(nom_propre(serie)) / nom_fichier(dict(b), serie))


# =========================================================================== application DB -> fichier
def appliquer(u: str) -> str | None:
    """Met le fichier en conformité avec la base : ComicInfo (si modifié) + emplacement canonique."""
    with DISQUE:
        c = db.lire()
        b = c.execute("SELECT * FROM books WHERE uuid = ?", (u,)).fetchone()
        if not b or b["status"] != "active":
            c.close()
            return None
        serie = _nom_serie(c, b["series_uuid"])
        voulu = BIBLIO / chemin_canonique(c, b)
        c.close()
        src = BIBLIO / b["path"]
        if not src.exists():
            raise ErreurMedia(f"Fichier introuvable : {b['path']}")
        dest = _cible_libre(voulu, src)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if b["meta_dirty"]:
            tmp = dest.parent / f".tmp-{u}.cbz"
            try:
                reecrire_cbz(src, tmp, comicinfo_xml(dict(b), serie), u)
                os.replace(tmp, dest)
            finally:
                tmp.unlink(missing_ok=True)
            if not _meme_fichier(src, dest):
                src.unlink(missing_ok=True)
        elif str(src) != str(dest):
            os.replace(src, dest)
        else:
            return b["path"]
        _nettoyer_dossier(src.parent)
        st = dest.stat()
        rel = str(dest.relative_to(BIBLIO))
        with db.transaction() as c:
            c.execute("UPDATE books SET path = ?, size = ?, mtime = ?, fingerprint = ?, meta_dirty = 0, rev = ? "
                      "WHERE uuid = ?", (rel, st.st_size, st.st_mtime, empreinte(dest), db.nouvelle_rev(c), u))
            if _meme_fichier(src, dest):
                db.historique(c, "métadonnées écrites", rel)
            elif src.parent == dest.parent:
                db.historique(c, "renommage", f"{b['path']} → {dest.name}")
            else:
                db.historique(c, "déplacement", f"{b['path']} → {rel}")
        return rel


# =========================================================================== scan / indexation
class Scan:
    def __init__(self):
        self.en_cours = False
        self.dernier: float | None = None
        self.erreurs: list[str] = []
        self.alerte = ""
        self._verrou = threading.Lock()

    def fichiers(self) -> list[Path]:
        out = []
        for d in BIBLIO.iterdir():
            if d.is_dir() and not d.name.startswith(("_", ".")):
                out += [f for f in d.rglob("*.cbz") if f.is_file() and not f.name.startswith(".")]
        return out

    def lancer(self) -> dict:
        if not self._verrou.acquire(blocking=False):
            return {"deja": True}
        self.en_cours = True
        try:
            with DISQUE:
                return self._scanner()
        finally:
            self.en_cours = False
            self._verrou.release()
            threading.Thread(target=generer_couvertures_manquantes, daemon=True).start()

    def _scanner(self) -> dict:
        if not BIBLIO.exists():
            self.alerte = f"Bibliothèque inaccessible ({BIBLIO}) : disque débranché ? Rien n'a été modifié."
            return {"erreur": self.alerte}
        stats = {"ajoutes": 0, "deplaces": 0, "disparus": 0, "retrouves": 0}
        erreurs: list[str] = []
        fichiers = self.fichiers()
        c = db.lire()
        par_chemin = {r["path"]: dict(r) for r in c.execute("SELECT * FROM books WHERE status != 'trash'")}
        par_uuid = {r["uuid"]: dict(r) for r in c.execute("SELECT * FROM books")}
        c.close()
        vus: set[str] = set()
        for f in fichiers:
            rel = str(f.relative_to(BIBLIO))
            try:
                st = f.stat()
                connu = par_chemin.get(rel)
                if connu and connu["size"] == st.st_size and abs((connu["mtime"] or 0) - st.st_mtime) < 1 \
                        and connu["uuid"] not in vus:
                    vus.add(connu["uuid"])
                    if connu["status"] == "missing":
                        self._reactiver(connu["uuid"], rel, st)
                        stats["retrouves"] += 1
                    continue
                u = lire_uuid(f)
                if u and u in vus:          # copie d'un fichier déjà vu : nouvelle identité
                    u = None
                serie_dossier = f.relative_to(BIBLIO).parts[0]
                if u and u in par_uuid:     # fichier connu, déplacé ou modifié
                    self._reactiver(u, rel, st, ancien=par_uuid[u]["path"])
                    stats["deplaces" if par_uuid[u]["path"] != rel else "retrouves"] += 1
                    vus.add(u)
                    continue
                fp = empreinte(f)
                if not u:
                    # fichier sans UUID : retrouver un album disparu avec la même empreinte
                    cand = next((b for b in par_uuid.values() if b["fingerprint"] == fp and b["uuid"] not in vus
                                 and b["status"] == "missing"), None)
                    if cand:
                        u = cand["uuid"]
                        ecrire_uuid(f, u)
                        self._reactiver(u, rel, f.stat())
                        vus.add(u)
                        stats["retrouves"] += 1
                        continue
                    u = str(uuidlib.uuid4())
                    ecrire_uuid(f, u)
                    st = f.stat()
                    fp = empreinte(f)
                infos = lire_infos(f, serie_dossier)
                with db.transaction() as c:
                    su = serie_par_nom(c, serie_dossier)
                    rev = db.nouvelle_rev(c)
                    cols = {**infos, "uuid": u, "series_uuid": su, "path": rel, "status": "active",
                            "size": st.st_size, "mtime": st.st_mtime, "fingerprint": fp,
                            "added": st.st_ctime, "updated": time.time(), "rev": rev}
                    c.execute(f"INSERT OR REPLACE INTO books ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                              list(cols.values()))
                    c.execute("DELETE FROM tombstones WHERE uuid = ?", (u,))
                    db.historique(c, "ajout", rel)
                vus.add(u)
                stats["ajoutes"] += 1
            except Exception as e:  # un fichier illisible ne bloque pas le scan
                erreurs.append(f"{rel} : {e}")
                log.exception("scan %s", rel)

        # albums actifs dont le fichier n'a pas été vu
        absents = [b for b in par_uuid.values() if b["status"] == "active" and b["uuid"] not in vus]
        actifs = sum(1 for b in par_uuid.values() if b["status"] == "active")
        if absents and len(absents) > 5 and len(absents) > 0.3 * actifs:
            self.alerte = (f"{len(absents)} albums introuvables d'un coup sur {actifs} : par sécurité, "
                           "rien n'a été marqué comme disparu. Vérifier le disque.")
        else:
            self.alerte = ""
            if absents:
                with db.transaction() as c:
                    rev = db.nouvelle_rev(c)
                    for b in absents:
                        c.execute("UPDATE books SET status = 'missing', rev = ? WHERE uuid = ?", (rev, b["uuid"]))
                        db.pierre_tombale(c, b["uuid"], "book", rev)
                        db.historique(c, "disparu", b["path"])
                stats["disparus"] = len(absents)
        self._nettoyer_series()
        self.erreurs = erreurs
        self.dernier = time.time()
        return stats

    def _reactiver(self, u: str, rel: str, st, ancien: str | None = None) -> None:
        with db.transaction() as c:
            avant = c.execute("SELECT status, path FROM books WHERE uuid = ?", (u,)).fetchone()
            c.execute("UPDATE books SET path = ?, status = 'active', size = ?, mtime = ?, rev = ? WHERE uuid = ?",
                      (rel, st.st_size, st.st_mtime, db.nouvelle_rev(c), u))
            c.execute("DELETE FROM tombstones WHERE uuid = ?", (u,))
            if avant and avant["status"] == "missing":
                db.historique(c, "retrouvé", rel)
            elif ancien and ancien != rel:
                db.historique(c, "déplacement détecté", f"{ancien} → {rel}")

    @staticmethod
    def _nettoyer_series() -> None:
        """Séries sans aucun album (même en corbeille) : supprimées."""
        with db.transaction() as c:
            vides = [r["uuid"] for r in c.execute(
                "SELECT uuid FROM series WHERE uuid NOT IN (SELECT DISTINCT series_uuid FROM books)")]
            if vides:
                rev = db.nouvelle_rev(c)
                for su in vides:
                    c.execute("DELETE FROM series WHERE uuid = ?", (su,))
                    db.pierre_tombale(c, su, "series", rev)


scan = Scan()


# =========================================================================== opérations de gestion
CHAMPS_EDITABLES = {"kind", "number", "number_end", "title", "year", "publisher", "writer", "penciller",
                    "colorist", "genre", "summary", "notes", "web", "lang", "manga"}


CHAMPS_LIBELLES = {"series": "série", "kind": "type", "number": "numéro", "number_end": "numéro de fin",
                   "title": "titre", "year": "année", "publisher": "éditeur", "writer": "scénario",
                   "penciller": "dessin", "colorist": "couleurs", "genre": "genres", "summary": "résumé",
                   "notes": "notes", "web": "lien", "lang": "langue", "manga": "sens de lecture"}


def modifier_livre(u: str, champs: dict) -> None:
    """Met à jour les métadonnées d'un album (et sa série si « series » est fourni)."""
    with db.transaction() as c:
        b = c.execute("SELECT * FROM books WHERE uuid = ?", (u,)).fetchone()
        if not b:
            raise ErreurMedia("Album introuvable")
        maj = {k: v for k, v in champs.items() if k in CHAMPS_EDITABLES}
        if maj.get("kind") not in (None, "tome", "integrale", "hs", "oneshot"):
            raise ErreurMedia("Type invalide")
        for k in ("number", "number_end"):
            if k in maj:
                maj[k] = _f(maj[k]) if maj[k] not in ("", None) else None
        if "year" in maj:
            maj["year"] = _annee(maj["year"])
        if "manga" in maj:
            maj["manga"] = 1 if maj["manga"] else 0
        if champs.get("series"):
            maj["series_uuid"] = serie_par_nom(c, champs["series"])
        # ne garde que ce qui change vraiment ("" et NULL sont équivalents)
        maj = {k: v for k, v in maj.items() if (v if v != "" else None) != (b[k] if b[k] != "" else None)}
        if not maj:
            return
        changes = ["series" if k == "series_uuid" else k for k in maj]
        maj.update(meta_dirty=1, updated=time.time(), rev=db.nouvelle_rev(c))
        c.execute(f"UPDATE books SET {', '.join(f'{k} = ?' for k in maj)} WHERE uuid = ?", [*maj.values(), u])
        db.historique(c, "modification", f"{b['path']} : {', '.join(CHAMPS_LIBELLES.get(k, k) for k in changes)}")
    Scan._nettoyer_series()


def renommer_serie(su: str, nom: str, fusion: bool = False) -> str:
    nom = nom_propre(nom)
    with db.transaction() as c:
        s = c.execute("SELECT * FROM series WHERE uuid = ?", (su,)).fetchone()
        if not s:
            raise ErreurMedia("Série introuvable")
        autre = c.execute("SELECT uuid FROM series WHERE name = ? COLLATE NOCASE AND uuid != ?", (nom, su)).fetchone()
        rev = db.nouvelle_rev(c)
        if autre:
            if not fusion:
                raise ErreurMedia(f"CONFLIT:{autre['uuid']}")
            cible = autre["uuid"]
            c.execute("UPDATE books SET series_uuid = ?, meta_dirty = 1, rev = ? WHERE series_uuid = ?", (cible, rev, su))
            c.execute("DELETE FROM series WHERE uuid = ?", (su,))
            db.pierre_tombale(c, su, "series", rev)
            db.historique(c, "fusion de séries", f"{s['name']} → {nom}")
        else:
            cible = su
            c.execute("UPDATE series SET name = ?, rev = ?, updated = ? WHERE uuid = ?", (nom, rev, time.time(), su))
            c.execute("UPDATE books SET meta_dirty = 1, rev = ? WHERE series_uuid = ?", (rev, su))
            db.historique(c, "renommage de série", f"{s['name']} → {nom}")
    return cible


def modifier_resume_serie(su: str, resume: str | None) -> None:
    with db.transaction() as c:
        c.execute("UPDATE series SET summary = ?, rev = ? WHERE uuid = ?", (resume or None, db.nouvelle_rev(c), su))
        db.historique(c, "résumé de série", _nom_serie(c, su))


def livres_a_appliquer(su: str | None = None) -> list[str]:
    c = db.lire()
    try:
        q = "SELECT uuid FROM books WHERE status = 'active' AND meta_dirty = 1"
        return [r["uuid"] for r in (c.execute(q + " AND series_uuid = ?", (su,)) if su else c.execute(q))]
    finally:
        c.close()


def mettre_a_la_corbeille(u: str) -> None:
    with DISQUE:
        c = db.lire()
        b = c.execute("SELECT * FROM books WHERE uuid = ?", (u,)).fetchone()
        c.close()
        if not b or b["status"] == "trash":
            return
        CORBEILLE.mkdir(exist_ok=True)
        src = BIBLIO / b["path"] if b["path"] else None
        dest = CORBEILLE / f"{u}.cbz"
        if src and src.exists():
            shutil.move(str(src), str(dest))
            _nettoyer_dossier(src.parent)
        with db.transaction() as c:
            rev = db.nouvelle_rev(c)
            c.execute("UPDATE books SET status = 'trash', path = ?, trashed_at = ?, rev = ? WHERE uuid = ?",
                      (str(dest.relative_to(BIBLIO)) if dest.exists() else None, time.time(), rev, u))
            db.pierre_tombale(c, u, "book", rev)
            db.historique(c, "corbeille", b["path"] or u)


def restaurer(u: str) -> None:
    with DISQUE:
        c = db.lire()
        b = c.execute("SELECT * FROM books WHERE uuid = ?", (u,)).fetchone()
        if not b or b["status"] != "trash" or not b["path"]:
            c.close()
            raise ErreurMedia("Rien à restaurer")
        src = BIBLIO / b["path"]
        dest = _cible_libre(BIBLIO / chemin_canonique(c, b), None)
        c.close()
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dest))
        with db.transaction() as c:
            rev = db.nouvelle_rev(c)
            c.execute("UPDATE books SET status = 'active', path = ?, trashed_at = NULL, rev = ? WHERE uuid = ?",
                      (str(dest.relative_to(BIBLIO)), rev, u))
            c.execute("DELETE FROM tombstones WHERE uuid = ?", (u,))
            db.historique(c, "restauration", str(dest.relative_to(BIBLIO)))


def purger(u: str) -> None:
    """Suppression définitive (uniquement depuis la corbeille)."""
    with DISQUE:
        c = db.lire()
        b = c.execute("SELECT * FROM books WHERE uuid = ?", (u,)).fetchone()
        c.close()
        if not b or b["status"] not in ("trash", "missing"):
            raise ErreurMedia("Seuls les albums en corbeille ou disparus peuvent être supprimés définitivement")
        if b["path"] and b["status"] == "trash":
            (BIBLIO / b["path"]).unlink(missing_ok=True)
        (AMELIORATIONS / f"{u}.cbz").unlink(missing_ok=True)   # original d'un album amélioré
        with db.transaction() as c:
            rev = db.nouvelle_rev(c)
            c.execute("DELETE FROM books WHERE uuid = ?", (u,))
            c.execute("DELETE FROM progress WHERE book_uuid = ?", (u,))
            c.execute("DELETE FROM user_progress WHERE book_uuid = ?", (u,))
            db.pierre_tombale(c, u, "book", rev)
            db.historique(c, "suppression définitive", b["path"] or u)
        chemin_couverture(u).unlink(missing_ok=True)
    Scan._nettoyer_series()


def purge_automatique() -> int:
    c = db.lire()
    vieux = [r["uuid"] for r in c.execute("SELECT uuid FROM books WHERE status = 'trash' AND trashed_at < ?",
                                          (time.time() - DUREE_CORBEILLE,))]
    c.close()
    for u in vieux:
        purger(u)
    return len(vieux)


def definir_couverture(u: str, page: int) -> None:
    with db.transaction() as c:
        c.execute("UPDATE books SET cover_page = ?, cover_rev = cover_rev + 1, rev = ? WHERE uuid = ?",
                  (max(0, page), db.nouvelle_rev(c), u))
    chemin_couverture(u).unlink(missing_ok=True)
    generer_couverture(u)


# =========================================================================== couvertures & pages
def chemin_couverture(u: str) -> Path:
    return COVERS / f"{u}.webp"


def couleur_dominante(img: Image.Image) -> str:
    petit = img.convert("RGB").resize((48, 48))
    pal = petit.quantize(colors=6, method=Image.Quantize.MEDIANCUT)
    couleurs = sorted(pal.convert("RGB").getcolors(48 * 48) or [], reverse=True)

    def score(cl):
        n, (r, g, b) = cl
        mx, mn = max(r, g, b), min(r, g, b)
        sat = (mx - mn) / mx if mx else 0
        lum = mx / 255
        return n * (0.35 + sat) * (0.4 if lum < 0.12 or lum > 0.95 else 1)

    _, (r, g, b) = max(couleurs, key=score) if couleurs else (0, (60, 60, 70))
    return f"#{r:02x}{g:02x}{b:02x}"


_verrou_lecture = threading.Semaphore(2)


def generer_couverture(u: str) -> Path | None:
    dest = chemin_couverture(u)
    if dest.exists():
        return dest
    c = db.lire()
    b = c.execute("SELECT path, cover_page, status FROM books WHERE uuid = ?", (u,)).fetchone()
    c.close()
    if not b or not b["path"]:
        return None
    try:
        with _verrou_lecture, zipfile.ZipFile(BIBLIO / b["path"]) as z:
            pages = pages_archive(z)
            if not pages:
                return None
            donnees = z.read(pages[min(b["cover_page"] or 0, len(pages) - 1)])
        img = Image.open(io.BytesIO(donnees))
        img.draft("RGB", (COVER_LARGEUR * 2, COVER_LARGEUR * 3))
        img = img.convert("RGB")
        if img.width > img.height * 1.15:  # double page : la première de couverture est à droite
            img = img.crop((img.width // 2, 0, img.width, img.height))
        couleur = couleur_dominante(img)
        img.thumbnail((COVER_LARGEUR, COVER_LARGEUR * 2), Image.Resampling.LANCZOS)
        tmp = dest.with_suffix(".tmp")
        img.save(tmp, "WEBP", quality=82, method=5)
        tmp.replace(dest)
        with db.transaction() as c:
            ancienne = c.execute("SELECT color FROM books WHERE uuid = ?", (u,)).fetchone()
            if ancienne and ancienne["color"] != couleur:
                c.execute("UPDATE books SET color = ?, rev = ? WHERE uuid = ?", (couleur, db.nouvelle_rev(c), u))
        return dest
    except Exception:
        log.exception("couverture %s", u)
        return None


_verrou_couv = threading.Lock()


def generer_couvertures_manquantes() -> None:
    if not _verrou_couv.acquire(blocking=False):
        return
    try:
        c = db.lire()
        ids = [r["uuid"] for r in c.execute("SELECT uuid FROM books WHERE status = 'active' ORDER BY added DESC")]
        valides = {r["uuid"] for r in c.execute("SELECT uuid FROM books")}
        c.close()
        for u in ids:
            if not chemin_couverture(u).exists():
                generer_couverture(u)
        for f in COVERS.glob("*.webp"):
            if f.stem not in valides:
                f.unlink(missing_ok=True)
    finally:
        _verrou_couv.release()


_cache_pages: dict[str, list[str]] = {}


def page(u: str, n: int, original: bool = False) -> tuple[bytes, str] | None:
    """Page n de l'album ; original=True lit la version d'avant amélioration si elle existe."""
    c = db.lire()
    b = c.execute("SELECT path, mtime, enhanced FROM books WHERE uuid = ? AND status != 'missing'", (u,)).fetchone()
    c.close()
    if not b or not b["path"]:
        return None
    fichier, cle = BIBLIO / b["path"], f"{u}:{b['mtime']}"
    orig = AMELIORATIONS / f"{u}.cbz"
    if original and b["enhanced"] and orig.exists():
        fichier, cle = orig, f"{u}:original:{orig.stat().st_mtime}"
    with _verrou_lecture, zipfile.ZipFile(fichier) as z:
        if cle not in _cache_pages:
            if len(_cache_pages) > 64:
                _cache_pages.clear()
            _cache_pages[cle] = pages_archive(z)
        pages = _cache_pages[cle]
        if not 0 <= n < len(pages):
            return None
        return z.read(pages[n]), MIME.get(Path(pages[n]).suffix.lower(), "application/octet-stream")


# =========================================================================== intégrité
def verifier_integrite(job=None) -> dict:
    """Ouvre et teste chaque archive (CRC), vérifie UUID et emplacement canonique."""
    c = db.lire()
    livres = [dict(r) for r in c.execute("SELECT * FROM books WHERE status = 'active'")]
    canon = {b["uuid"]: chemin_canonique(c, b) for b in livres}
    c.close()
    rapport = {"verifies": 0, "corrompus": [], "sans_uuid": [], "mal_ranges": [], "introuvables": []}
    for i, b in enumerate(livres):
        if job:
            job.avancer(i / max(1, len(livres)), b["path"])
        f = BIBLIO / b["path"]
        if not f.exists():
            rapport["introuvables"].append(b["path"])
            continue
        try:
            with _verrou_lecture, zipfile.ZipFile(f) as z:
                if z.testzip() is not None:
                    rapport["corrompus"].append(b["path"])
            if lire_uuid(f) != b["uuid"]:
                rapport["sans_uuid"].append(b["path"])
            if str(Path(canon[b["uuid"]])).lower() != b["path"].lower() and \
                    not re.search(r" \(\d+\)\.cbz$", b["path"]):
                rapport["mal_ranges"].append(b["path"])
        except Exception as e:
            rapport["corrompus"].append(f"{b['path']} ({e})")
        rapport["verifies"] += 1
    return rapport
