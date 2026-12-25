"""Lancement du script de tri (tri/tri_bd.py) depuis l'interface, suivi en direct, et gestion des « À vérifier »."""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections import deque
from pathlib import Path

from . import db, media
from .config import A_VERIFIER, BIBLIO, DATA, FICHIER_CONFIG, INBOX, TRI_SCRIPT, VERROU_TRI

SANS_FENETRE = 0x08000000 if os.name == "nt" else 0
EXT_ACCEPTEES = {".cbz", ".zip", ".cbr", ".rar", ".cb7", ".7z", ".pdf"}
ORIGINAUX = BIBLIO / "_ORIGINAUX"


def _python() -> str:
    exe = Path(sys.executable)
    console = exe.with_name("python.exe")
    return str(console if console.exists() else exe)


class Tri:
    def __init__(self):
        self.lignes: deque[tuple[int, str]] = deque(maxlen=3000)
        self.compteur = 0
        self.proc: subprocess.Popen | None = None
        self.attente = False
        self.debut: float | None = None
        self.fin: float | None = None
        self.code: int | None = None
        self.mode = "inbox"
        self.resume = ""
        self._verrou = threading.Lock()
        self.apres: list = []   # rappels en fin de tri
        self.proposition: dict | None = None   # résultat du mode --proposer
        self.cible_proposition: str | None = None
        self.file_manuelle: deque[tuple[Path, dict]] = deque()   # ingests manuels en attente

    @property
    def en_cours(self) -> bool:
        return self.attente or (self.proc is not None and self.proc.poll() is None)

    def etat(self) -> dict:
        return {"queued": [p.name for p, _ in self.file_manuelle], "running": self.en_cours, "external": False, "started": self.debut, "finished": self.fin,
                "code": self.code, "mode": self.mode, "summary": self.resume, "cursor": self.compteur,
                "waiting": self.attente}

    def depuis(self, curseur: int) -> list[dict]:
        return [{"n": n, "text": t} for n, t in list(self.lignes) if n > curseur]

    def _ajouter(self, texte: str) -> None:
        self.compteur += 1
        self.lignes.append((self.compteur, texte))

    def lancer(self, simulation: bool = False, fichiers: list[Path] | None = None, meta: dict | None = None,
               indice: str = "", mode: str | None = None, proposer: bool = False) -> dict:
        with self._verrou:
            if self.en_cours:
                return {"ok": False, "error": "Un tri est déjà en cours."}
            if not fichiers and self.file_manuelle:
                return {"ok": False, "error": "Des ingests manuels sont en attente : attendre qu'ils soient terminés."}
            self.lignes.clear()
            self.debut, self.fin, self.code, self.resume = time.time(), None, None, ""
            self.mode = mode or ("simulation" if simulation else "inbox")
            args = ["--simulation"] if simulation else []
            for f in fichiers or []:
                args += ["--fichier", str(f)]
            if meta:
                fd, chemin = tempfile.mkstemp(suffix=".json", prefix="meta-")
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    json.dump(meta, fh, ensure_ascii=False)
                args += ["--meta-json", chemin]
            if indice:
                args += ["--indice", indice]
            if proposer:
                args += ["--proposer"]
            self.proposition = None
            self.attente = True
            threading.Thread(target=self._executer, args=(args,), daemon=True).start()
            return {"ok": True}

    def _executer(self, args: list[str]) -> None:
        try:
            self._executer_(args)
        except Exception as e:   # le tri ne doit jamais rester bloqué « en cours »
            self._ajouter(f"!! erreur du lanceur : {e}")
            self.code = -1
            self.resume = f"Erreur : {e}"
        finally:
            self.attente = False
            self.fin = self.fin or time.time()
            self._suivant_manuel()

    def _suivant_manuel(self) -> None:
        """Enchaîne l'ingest manuel suivant s'il y en a en attente."""
        while self.file_manuelle:
            src, meta = self.file_manuelle.popleft()
            if src.exists():
                self.lancer(fichiers=[src], meta=meta, mode="manuel")
                return

    def _executer_(self, args: list[str]) -> None:
        # jamais de tri pendant une opération de gestion (et inversement)
        if not media.DISQUE.acquire(blocking=False):
            self._ajouter("En attente de la fin des opérations en cours…")
            media.DISQUE.acquire()
        media.DISQUE.release()
        with media.DISQUE:
            env = {k: v for k, v in os.environ.items()
                   if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK",
                                "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY")}
            env.update(PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", PYTHONWARNINGS="ignore",
                       # même base et même config que le serveur (version installée : %LOCALAPPDATA%\NineReader)
                       NINEREADER_DATA=str(DATA), NINEREADER_CONFIG=str(FICHIER_CONFIG))
            self.proc = subprocess.Popen([_python(), str(TRI_SCRIPT), *args], stdout=subprocess.PIPE,
                                         stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env,
                                         cwd=str(TRI_SCRIPT.parent), creationflags=SANS_FENETRE,
                                         encoding="utf-8", errors="replace", bufsize=1)
            self.attente = False
            courant = ""
            for ligne in self.proc.stdout:
                ligne = ligne.rstrip()
                if ligne.startswith("PROPOSITION "):
                    try:
                        self.proposition = json.loads(ligne[12:])
                    except json.JSONDecodeError:
                        pass
                    continue
                if ligne:
                    self._ajouter(ligne)
                    corps = ligne.split("  ", 1)[-1]
                    if corps.startswith("• "):
                        courant = corps[2:]
                    elif "-> À VÉRIFIER : " in corps and "--simulation" not in args:
                        _journal("mis de côté (à vérifier)", f"{courant} : {corps.split('-> À VÉRIFIER : ', 1)[1]}")
                    elif "Claude indisponible" in corps:
                        _journal("tri suspendu", corps.strip())
                    if corps.startswith(("Terminé", "Rien à trier", "Tri suspendu")):
                        self.resume = corps
            self.code = self.proc.wait()
            if "--meta-json" in args:
                Path(args[args.index("--meta-json") + 1]).unlink(missing_ok=True)
            # nouveaux fichiers rangés : indexation immédiate (UUID, couverture)
            media.scan.lancer()
        self.fin = time.time()
        if not self.resume:
            self.resume = "Terminé" if self.code == 0 else f"Le tri s'est arrêté (code {self.code})"
        for cb in self.apres:
            try:
                cb()
            except Exception:
                pass

    def arreter(self) -> dict:
        if self.proc and self.proc.poll() is None:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)],
                               capture_output=True, creationflags=SANS_FENETRE)
            else:
                self.proc.terminate()
            self._ajouter("Tri interrompu depuis l'interface.")
            VERROU_TRI.unlink(missing_ok=True)
            return {"ok": True}
        return {"ok": False}


tri = Tri()


def _journal(action: str, detail: str) -> None:
    try:
        with db.transaction() as c:
            db.historique(c, action, detail)
    except Exception:
        pass


def ingest_manuel(nom: str, meta: dict) -> dict:
    """Range un élément de l'inbox avec des métadonnées saisies à la main (aucun appel à Claude)."""
    src = INBOX / Path(nom).name
    if not src.exists():
        raise media.ErreurMedia("Ce fichier n'est plus dans l'inbox")
    if not (meta.get("serie") or "").strip():
        raise media.ErreurMedia("La série est obligatoire")
    with tri._verrou:
        occupe = tri.en_cours or bool(tri.file_manuelle)
        if occupe:
            tri.file_manuelle.append((src, meta_tri(meta)))
            return {"ok": True, "queued": len(tri.file_manuelle)}
    return tri.lancer(fichiers=[src], meta=meta_tri(meta), mode="manuel")


# =========================================================================== inbox
def _taille(d: Path) -> int:
    return sum(f.stat().st_size for f in d.rglob("*") if f.is_file()) if d.is_dir() else d.stat().st_size


def contenu_inbox() -> list[dict]:
    if not INBOX.exists():
        return []
    return [{"name": f.name, "dir": f.is_dir(), "size": _taille(f), "mtime": f.stat().st_mtime}
            for f in sorted(INBOX.iterdir(), key=lambda p: p.name.lower())
            if not f.name.startswith(".") and not f.name.endswith(".part")]


def cible_sure(dossier: Path, nom: str) -> Path:
    nom = Path(nom).name
    cible = dossier / nom
    i = 2
    while cible.exists():
        cible = dossier / f"{Path(nom).stem} ({i}){Path(nom).suffix}"
        i += 1
    return cible


def fichier_upload(nom: str) -> Path | None:
    if Path(nom).suffix.lower() not in EXT_ACCEPTEES:
        return None
    INBOX.mkdir(parents=True, exist_ok=True)
    return cible_sure(INBOX, nom)


def retirer_de_inbox(nom: str) -> bool:
    """Retire un fichier de l'inbox (il part dans les originaux, rien n'est détruit)."""
    src = (INBOX / Path(nom).name)
    if not src.exists():
        return False
    with media.DISQUE:
        dest = ORIGINAUX / f"{dt.date.today():%Y-%m-%d}-retirés"
        dest.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(cible_sure(dest, src.name)))
    _journal("retiré de l'inbox", src.name)
    return True


# =========================================================================== à vérifier
RE_RAISON = re.compile(r"^Raison : (.+)$", re.M)
RAPPORTS = (".A_LIRE.txt", ".A_LIRE.json")


def _id_revue(f: Path) -> str:
    return str(f.relative_to(A_VERIFIER)).replace("\\", "/")


def _fichier_revue(rid: str) -> Path:
    f = (A_VERIFIER / rid).resolve()
    if A_VERIFIER.resolve() not in f.parents or not f.exists():
        raise media.ErreurMedia("Élément introuvable")
    return f


def contenu_a_verifier() -> list[dict]:
    if not A_VERIFIER.exists():
        return []
    items = []
    for f in sorted(A_VERIFIER.rglob("*"), key=lambda p: -p.stat().st_mtime):
        if not f.is_file() or f.name.endswith(RAPPORTS) or f.name == "CHEVAUCHEMENTS.A_LIRE.txt":
            continue
        txt = f.with_name(f.name + ".A_LIRE.txt")
        js = f.with_name(f.name + ".A_LIRE.json")
        texte = txt.read_text(encoding="utf-8", errors="ignore") if txt.exists() else ""
        prop, raison = None, ""
        if js.exists():
            try:
                d = json.loads(js.read_text(encoding="utf-8"))
                prop, raison = d.get("proposition"), d.get("raison", "")
            except json.JSONDecodeError:
                pass
        if not prop and "{" in texte:   # anciens rapports : JSON inclus dans le texte
            try:
                prop = json.loads(texte[texte.index("{"):texte.rindex("}") + 1])
            except (ValueError, json.JSONDecodeError):
                prop = None
        if not raison:
            m = RE_RAISON.search(texte)
            raison = m.group(1) if m else ""
        existant = None
        m_dbl = re.search(r"« (.+?) » existe déjà", raison)
        if m_dbl:
            c = db.lire()
            r = c.execute("SELECT uuid FROM books WHERE status = 'active' AND lower(path) = lower(?)",
                          (m_dbl.group(1).replace("/", "\\"),)).fetchone()
            c.close()
            existant = r["uuid"] if r else None
        items.append({"existing": existant, "id": _id_revue(f), "name": f.name, "folder": str(f.parent.relative_to(A_VERIFIER)).strip("."),
                      "size": _taille(f), "mtime": f.stat().st_mtime, "reason": raison,
                      "duplicate": "doublon" in raison.lower(), "proposal": prop, "report": texte})
    return items


def _supprimer_rapports(f: Path) -> None:
    for suffixe in RAPPORTS:
        f.with_name(f.name + suffixe).unlink(missing_ok=True)


def meta_tri(m: dict) -> dict:
    """Complète une proposition / un formulaire pour le format attendu par tri_bd.py (--meta-json)."""
    def liste(v):
        return [x.strip() for x in v.split(",") if x.strip()] if isinstance(v, str) else list(v or [])
    type_ = m.get("type") or "album"
    if type_ == "tome":
        type_ = "album"
    return {
        "serie": m.get("serie") or "Sans série", "type": type_,
        "tome": media._f(m.get("tome")), "tome_fin": media._f(m.get("tome_fin")),
        "titre": m.get("titre") or "", "annee": media._annee(m.get("annee")),
        "editeur": m.get("editeur") or "", "scenaristes": liste(m.get("scenaristes")),
        "dessinateurs": liste(m.get("dessinateurs")), "coloristes": liste(m.get("coloristes")),
        "genres": liste(m.get("genres")), "resume": m.get("resume") or "", "langue": m.get("langue") or "fr",
        "sens_lecture": m.get("sens_lecture") or "gauche_droite", "source_url": m.get("source_url") or "",
        "remarque": m.get("remarque") or "", "confiance": 1.0,
    }


def ranger_revue(rid: str, meta: dict | None, indice: str = "", remplacer: str | None = None) -> dict:
    """Range un élément « à vérifier » : avec des métadonnées imposées, ou en relançant Claude avec un indice."""
    f = _fichier_revue(rid)
    if remplacer:   # doublon : l'album existant part à la corbeille d'abord
        media.mettre_a_la_corbeille(remplacer)
    # le fichier repasse par l'inbox (le script de tri n'agit que là)
    INBOX.mkdir(parents=True, exist_ok=True)
    with media.DISQUE:
        cible = cible_sure(INBOX, f.name)
        shutil.move(str(f), str(cible))
        _supprimer_rapports(f)
    return tri.lancer(fichiers=[cible], meta=meta_tri(meta) if meta else None, indice=indice,
                      mode="revue")


def remettre_dans_inbox(rid: str) -> None:
    f = _fichier_revue(rid)
    with media.DISQUE:
        shutil.move(str(f), str(cible_sure(INBOX, f.name)))
        _supprimer_rapports(f)


def supprimer_revue(rid: str) -> None:
    """Écarte un élément : il rejoint les originaux (purgeables), rien n'est détruit immédiatement."""
    f = _fichier_revue(rid)
    with media.DISQUE:
        dest = ORIGINAUX / f"{dt.date.today():%Y-%m-%d}-écartés"
        dest.mkdir(parents=True, exist_ok=True)
        shutil.move(str(f), str(cible_sure(dest, f.name)))
        _supprimer_rapports(f)
    _journal("écarté", f.name)


def chevauchements() -> str:
    f = A_VERIFIER / "CHEVAUCHEMENTS.A_LIRE.txt"
    return f.read_text(encoding="utf-8", errors="ignore") if f.exists() else ""


def effacer_chevauchements() -> None:
    (A_VERIFIER / "CHEVAUCHEMENTS.A_LIRE.txt").unlink(missing_ok=True)


# =========================================================================== originaux
def originaux() -> list[dict]:
    if not ORIGINAUX.exists():
        return []
    out = []
    for d in sorted((p for p in ORIGINAUX.iterdir() if p.is_dir()), key=lambda p: p.name, reverse=True):
        fichiers = [f for f in d.rglob("*") if f.is_file()]
        out.append({"name": d.name, "count": len(fichiers), "size": sum(f.stat().st_size for f in fichiers),
                    "files": [f.name for f in fichiers][:50]})
    return out


def purger_originaux(nom: str | None) -> int:
    with media.DISQUE:
        cibles = [ORIGINAUX / Path(nom).name] if nom else [p for p in ORIGINAUX.iterdir() if p.is_dir()]
        n = 0
        for d in cibles:
            if d.exists() and d.parent == ORIGINAUX:
                k = sum(1 for f in d.rglob("*") if f.is_file())
                shutil.rmtree(d)
                n += k
                _journal("originaux supprimés", f"{d.name} ({k} fichier{'s' if k > 1 else ''})")
        return n
