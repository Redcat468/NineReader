"""Pilotage du module d'amélioration (dossier enhance/, processus séparé, facultatif).

Le serveur ne dépend jamais du module : s'il est absent ou arrêté, seules les fonctions
« Améliorer » sont indisponibles. Le module est démarré à la demande et s'arrête seul.

Fichiers :
- l'original d'un album amélioré est gardé dans <bibliothèque>/_AMELIORATIONS/<uuid>.cbz
  (jamais purgé automatiquement) ; « retirer l'amélioration » le remet en place ;
- la version améliorée garde l'UUID : progression conservée, la tablette la retélécharge.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import db, jobs, media
from .config import BASE, BIBLIO, CFG, DATA, MODULE_DONNEES

log = logging.getLogger("ninereader")

MODULE = BASE / "enhance"
VENV = MODULE_DONNEES / ".venv"
PYTHONW = VENV / "Scripts" / "pythonw.exe"
MARQUEUR = MODULE_DONNEES / ".installed"
ENV_MODULE = {**os.environ, "NINEREADER_MODULE_DIR": str(MODULE_DONNEES)}
PORT = int(CFG.get("amelioration_port", 8421))
URL = f"http://127.0.0.1:{PORT}"
APERCUS = DATA / "amelioration"
ORIGINAUX = media.AMELIORATIONS
FORCE_DEFAUT = 2 / 3
NB_PLANCHES_TEST = 4
STATS = APERCUS / "stats.json"
# valeurs de départ, remplacées par les mesures réelles (RTX 4060 : ~1,2 s par mégapixel)
STATS_DEFAUT = {"demarrage": 25.0, "modeles": 4.0, "s_par_mp": 1.3, "s_par_mp_apercu": 1.8, "s_page_hd": 0.3}

# une file à part : un album de 1 500 pages ne doit pas bloquer les renommages et le tri
file = jobs.File()
_demarrage = threading.Lock()


class ModuleIndisponible(Exception):
    pass


# =========================================================================== état / installation
class _Installation:
    def __init__(self):
        self.en_cours = False
        self.progres = 0.0
        self.message = ""
        self.erreur = ""
        self.journal: list[str] = []
        self.estim = jobs.Estimateur(prior=600)

    def dict(self) -> dict:
        eta = self.estim.restant(self.progres) if self.en_cours else None
        return {"running": self.en_cours, "progress": self.progres, "message": self.message, "error": self.erreur,
                "eta": None if eta is None else round(eta)}


installation = _Installation()


def installe() -> bool:
    return MARQUEUR.exists() and PYTHONW.exists()


def _http(methode: str, chemin: str, corps: dict | None = None, timeout: float = 5) -> dict:
    data = json.dumps(corps).encode() if corps is not None else None
    req = urllib.request.Request(URL + chemin, data=data, method=methode,
                                 headers={"Content-Type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read()).get("detail", "")
        except Exception:
            detail = ""
        raise ModuleIndisponible(detail or f"Erreur {e.code} du module")
    except (urllib.error.URLError, OSError, TimeoutError) as e:
        raise ModuleIndisponible(f"Module injoignable : {e}")


def sante() -> dict | None:
    try:
        return _http("GET", "/health", timeout=2.5)
    except ModuleIndisponible:
        return None


_port_cache = [0.0, False]


def _port_ouvert() -> bool:
    """Le module écoute-t-il ? (mis en cache 2 s : chaque connexion laisse un port en TIME_WAIT)"""
    if time.time() - _port_cache[0] < 2:
        return _port_cache[1]
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=0.1):   # local : < 1 ms s'il écoute
            ouvert = True
    except OSError:
        ouvert = False
    _port_cache[:] = [time.time(), ouvert]
    return ouvert


def etat() -> dict:
    info = {}
    if MARQUEUR.exists():
        try:
            info = json.loads(MARQUEUR.read_text(encoding="utf-8"))
        except ValueError:
            pass
    # aucune requête au module ici : cet état est interrogé souvent, il doit répondre tout de suite
    return {"available": sys.platform == "win32", "installed": installe(), "running": installe() and _port_ouvert(),
            "device": info.get("device"), "install": installation.dict(),
            "busy": file.occupe(), "jobs": [j for j in file.liste() if j["status"] in ("pending", "running")],
            "size": _taille_module() if installe() else 0}


_taille_cache: dict[str, int] = {}


def _taille_module() -> int:
    """Taille du module (3 Go, des dizaines de milliers de fichiers) : calculée une fois, en tâche de fond."""
    if "v" not in _taille_cache and "calcul" not in _taille_cache:
        _taille_cache["calcul"] = 1

        def calcul():
            _taille_cache["v"] = _taille_dossier(VENV) + _taille_dossier(MODULE_DONNEES / "models")
            _taille_cache.pop("calcul", None)
        threading.Thread(target=calcul, daemon=True, name="taille-module").start()
    return _taille_cache.get("v", 0)


def _taille_dossier(d: Path) -> int:
    try:
        return sum(f.stat().st_size for f in d.rglob("*") if f.is_file())
    except OSError:
        return 0


def _python_de_base() -> str:
    """Interpréteur « système » (pas celui du .venv du serveur) pour créer le venv du module."""
    base = getattr(sys, "_base_executable", None) or sys.executable
    p = Path(base)
    if p.name.lower() == "pythonw.exe" and p.with_name("python.exe").exists():
        p = p.with_name("python.exe")
    return str(p)


def installer() -> None:
    if installation.en_cours:
        raise ModuleIndisponible("Installation déjà en cours")
    if sys.platform != "win32":
        raise ModuleIndisponible("Le module CUDA n'existe pour l'instant que sous Windows")
    installation.__init__()
    installation.en_cours = True
    installation.message = "Démarrage de l'installation"
    installation.estim.noter(0.0)

    def travail():
        try:
            p = subprocess.Popen([_python_de_base(), str(MODULE / "install.py")], cwd=MODULE, env=ENV_MODULE,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            for ligne in p.stdout:
                ligne = ligne.strip()
                installation.journal.append(ligne)
                try:
                    m = json.loads(ligne)
                except ValueError:
                    continue
                if m.get("step") == "erreur":
                    installation.erreur = m.get("message", "Erreur")
                else:
                    installation.progres = m.get("progress", installation.progres)
                    installation.message = m.get("message", "")
                    installation.estim.noter(installation.progres)
            p.wait()
            if p.returncode and not installation.erreur:
                installation.erreur = "L'installation a échoué :\n" + "\n".join(installation.journal[-10:])
            _taille_cache.clear()
            with db.transaction() as c:
                db.historique(c, "module d'amélioration", "installé" if not installation.erreur else "échec de l'installation")
        except Exception as e:
            installation.erreur = str(e)
        finally:
            installation.en_cours = False
    threading.Thread(target=travail, daemon=True, name="install-amelioration").start()


def desinstaller() -> None:
    if file.occupe() or installation.en_cours:
        raise ModuleIndisponible("Le module est occupé")
    arreter()
    MARQUEUR.unlink(missing_ok=True)
    for d in (VENV, MODULE_DONNEES / "models"):
        shutil.rmtree(d, ignore_errors=True)
    _taille_cache.clear()
    with db.transaction() as c:
        db.historique(c, "module d'amélioration", "désinstallé")


def arreter() -> None:
    """Arrête le module s'il tourne (par son port : c'est nous qui l'avons lancé)."""
    if not sante():
        return
    try:
        r = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        for l in r.stdout.splitlines():
            parties = l.split()
            if len(parties) >= 5 and parties[1].endswith(f"127.0.0.1:{PORT}") and parties[3] == "LISTENING":
                subprocess.run(["taskkill", "/PID", parties[4], "/F"], capture_output=True,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        pass


def demarrer() -> dict:
    """Garantit que le module tourne (le lance si besoin) ; renvoie son état de santé."""
    if not installe():
        raise ModuleIndisponible("Le module d'amélioration n'est pas installé")
    with _demarrage:
        s = sante()
        if s:
            return s
        if _port_ouvert():      # il tourne mais répond lentement (GPU très occupé) : on patiente
            limite = time.time() + 30
            while time.time() < limite:
                s = sante()
                if s:
                    return s
                time.sleep(1)
            raise ModuleIndisponible("Le module ne répond pas (voir service.log du module)")
        log.info("démarrage du module d'amélioration")
        t0 = time.time()
        subprocess.Popen([str(PYTHONW), str(MODULE / "service.py"), "--port", str(PORT)], cwd=MODULE, env=ENV_MODULE,
                         creationflags=getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0),
                         close_fds=True)
        limite = time.time() + 90
        while time.time() < limite:
            time.sleep(0.5)
            s = sante()
            if s:
                _apprendre("demarrage", time.time() - t0)
                return s
        raise ModuleIndisponible("Le module n'a pas démarré (voir service.log du module)")


# =========================================================================== mesures (pour les ETA)
_stats_verrou = threading.Lock()


def stats() -> dict:
    try:
        return STATS_DEFAUT | json.loads(STATS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return dict(STATS_DEFAUT)


def _apprendre(cle: str, valeur: float, poids: float = 0.5) -> None:
    """Moyenne glissante des mesures, gardée d'un redémarrage à l'autre."""
    if valeur <= 0:
        return
    with _stats_verrou:
        st = stats()
        st[cle] = round(st[cle] * (1 - poids) + valeur * poids, 3)
        try:
            APERCUS.mkdir(parents=True, exist_ok=True)
            STATS.write_text(json.dumps(st), encoding="utf-8")
        except OSError:
            pass


def _lisser(etat: dict, brut: float) -> float:
    """Décompte entre deux mesures et rapprochement progressif : l'ETA ne saute pas."""
    t = time.time()
    if etat.get("_eta") is not None:
        attendu = max(0.0, etat["_eta"] - (t - etat["_t_eta"]))
        brut = attendu + (brut - attendu) * min(1.0, 0.3 + (t - etat["_t_eta"]) / 10)
    etat["_eta"], etat["_t_eta"] = brut, t
    return brut


# =========================================================================== aperçu
def _livre(u: str):
    c = db.lire()
    try:
        b = c.execute("SELECT * FROM books WHERE uuid = ?", (u,)).fetchone()
    finally:
        c.close()
    if not b or b["status"] != "active" or not b["path"]:
        raise media.ErreurMedia("Album introuvable")
    return b


def source(u: str, b=None) -> Path:
    """Fichier à traiter : toujours l'original (jamais une version déjà améliorée)."""
    b = b or _livre(u)
    orig = ORIGINAUX / f"{u}.cbz"
    return orig if b["enhanced"] and orig.exists() else BIBLIO / b["path"]


def planches_test(nb_pages: int) -> list[int]:
    if nb_pages <= 1:
        return [0]
    choix = []
    for f in (0.12, 0.38, 0.62, 0.86):   # évite la couverture, répartit dans l'album
        n = min(nb_pages - 1, max(1, round(f * (nb_pages - 1))))
        if n not in choix:
            choix.append(n)
    return choix[:NB_PLANCHES_TEST]


_apercus: dict[str, dict] = {}


def lancer_apercu(u: str, pages: list[int] | None = None) -> dict:
    """Démarre le calcul des planches de test (une seule fois par album à la fois)."""
    b = _livre(u)
    if not installe():
        raise ModuleIndisponible("Le module d'amélioration n'est pas installé")
    e = _apercus.get(u)
    if e and e["status"] == "running":
        return etat_apercu(u)
    pages = pages or planches_test(b["pages"] or 1)
    e = {"status": "running", "phase": "envoi" if _port_ouvert() else "demarrage", "started": time.time(),
         "pages": pages, "done": 0, "total": len(pages), "error": "", "result": None, "module": None,
         "modeles_charges": True}
    _apercus[u] = e
    threading.Thread(target=_calculer_apercu, args=(u, b, e), daemon=True, name=f"apercu-{u[:8]}").start()
    return etat_apercu(u)


def _calculer_apercu(u: str, b, e: dict) -> None:
    dossier = APERCUS / u
    try:
        e["t_phase"] = time.time()
        demarrer()
        e["phase"] = "envoi"
        shutil.rmtree(dossier, ignore_errors=True)
        tid = _http("POST", "/preview", {"src": str(source(u, b)), "pages": e["pages"], "out_dir": str(dossier)})["id"]
        while True:
            t = _http("GET", f"/jobs/{tid}")
            e["module"] = t
            e["done"] = t["done"]
            e["total"] = t["total"] or e["total"]
            e["modeles_charges"] = t.get("models_loaded", True)
            if t["phase"] == "modeles" and e["phase"] != "modeles":
                e["phase"], e["t_phase"] = "modeles", time.time()
            elif t["phase"] == "planche":
                if e["phase"] == "modeles":
                    _apprendre("modeles", time.time() - e["t_phase"])
                e["phase"] = "planche"
            if t["status"] in ("done", "error", "cancelled"):
                break
            time.sleep(0.4)
        if t["status"] != "done":
            raise ModuleIndisponible(t["error"] or "Calcul interrompu")
        res = t["results"]
        jeton = int(time.time() * 1000)
        for p in res:
            p["images"] = {k: f"/api/enhance/preview/{u}/{p['n']}_{k}.jpg?t={jeton}" for k in ("original", "janai", "esrgan", "thumb")}
        normales = [p for p in res if not p["skipped"]]
        if normales:
            mp = sum(p["mp"] for p in normales)
            _apprendre("s_par_mp", sum(p["seconds"] for p in normales) / mp)
            _apprendre("s_par_mp_apercu", sum(p.get("wall", p["seconds"]) for p in normales) / mp)
        e["result"] = _resultat_apercu(u, b, res, t.get("pages_album") or b["pages"] or 0, time.time() - e["started"])
        e["status"] = "done"
    except Exception as ex:   # noqa: BLE001 — remonté tel quel à l'interface
        log.warning("aperçu %s : %s", u, ex)
        e["status"], e["error"] = "error", str(ex) or ex.__class__.__name__


def _resultat_apercu(u: str, b, res: list[dict], total: int, ecoule: float) -> dict:
    st = stats()
    normales = [p for p in res if not p["skipped"]]
    part_normale = len(normales) / len(res) if res else 1
    mp_moyen = (sum(p["mp"] for p in normales) / len(normales)) if normales else 0
    s_page = (sum(p["seconds"] for p in normales) / len(normales)) if normales else 0
    # estimation album : planches à traiter × durée mesurée + planches déjà en HD (simple copie)
    estimation = total * (part_normale * (s_page + 0.15) + (1 - part_normale) * st["s_page_hd"])
    _estimations[u] = estimation
    return {"pages": res, "total": total, "seconds_per_page": round(s_page, 2), "megapixels": round(mp_moyen, 2),
            "estimate": round(estimation), "elapsed": round(ecoule, 1), "size": b["size"],
            "all_hd": not normales, "hd_share": round(1 - part_normale, 2),
            "enhanced": json.loads(b["enhanced"]) if b["enhanced"] else None, "default_force": FORCE_DEFAUT,
            "bytes": sum(p.get("bytes", 0) for p in res)}


def etat_apercu(u: str) -> dict:
    e = _apercus.get(u)
    if not e:
        return {"status": "idle"}
    sortie = {k: e[k] for k in ("status", "phase", "done", "total", "error", "result")}
    sortie["elapsed"] = round(time.time() - e["started"], 1)
    if e["status"] == "running":
        reste = _reste_apercu(e)
        reste = _lisser(e, reste)
        sortie["eta"] = round(reste)
        sortie["progress"] = round(min(0.99, sortie["elapsed"] / max(0.1, sortie["elapsed"] + reste)), 3)
    else:
        sortie["progress"], sortie["eta"] = (1.0 if e["status"] == "done" else 0.0), 0
    return sortie


def _reste_apercu(e: dict) -> float:
    """Temps restant estimé à partir des mesures (démarrage du module, s/mégapixel des planches)."""
    st = stats()
    maintenant = time.time()
    t = e.get("module") or {}
    faites = t.get("results") or []
    # vitesse : celle des planches déjà calculées dans cet aperçu, sinon celle apprise
    normales = [p for p in faites if not p["skipped"]]
    # temps réel par planche (calcul + écriture des trois grandes images JPEG)
    s_mp = (sum(p.get("wall", p["seconds"]) for p in normales) / sum(p["mp"] for p in normales)) if normales \
        else st["s_par_mp_apercu"]
    mp = t.get("current_mp") or (faites[-1]["mp"] if faites else 2.5)
    hd = [p for p in faites if p["skipped"]]
    s_hd = (sum(p.get("wall", 1.5) for p in hd) / len(hd)) if hd else 1.5   # planche HD : simple recopie
    part_hd = len(hd) / len(faites) if faites else 0.0     # les planches restantes ressemblent aux premières
    par_planche = part_hd * s_hd + (1 - part_hd) * s_mp * mp
    courante = s_hd if t.get("current_skip") else s_mp * mp
    reste_planches = max(0, (e["total"] or len(e["pages"])) - e["done"])
    reste = 0.0
    if e["phase"] == "demarrage":
        reste += max(2.0, st["demarrage"] - (maintenant - e.get("t_phase", e["started"]))) + st["modeles"]
    elif e["phase"] == "envoi":
        reste += 0 if e.get("modeles_charges") else st["modeles"]
    elif e["phase"] == "modeles":
        reste += max(0.5, st["modeles"] - (maintenant - e.get("t_phase", maintenant)))
    if e["phase"] == "planche" and t.get("current_started") and reste_planches:
        en_cours = maintenant - t["current_started"]
        reste += max(0.3, courante - en_cours) + (reste_planches - 1) * par_planche
    else:
        reste += reste_planches * par_planche
    return reste


def fichier_apercu(u: str, nom: str) -> Path | None:
    f = (APERCUS / u / Path(nom).name)
    return f if f.is_file() else None


# =========================================================================== amélioration / retrait
_annulations: set[str] = set()
_estimations: dict[str, float] = {}   # durée estimée lors de l'essai (a priori de l'ETA)


def lancer(u: str, force: float) -> dict:
    b = _livre(u)
    if not installe():
        raise ModuleIndisponible("Le module d'amélioration n'est pas installé")
    force = min(1.0, max(0.0, float(force)))
    libelle = f"Amélioration : {Path(b['path']).stem}"
    _annulations.discard(u)
    job = file.soumettre("amelioration", libelle, lambda job: _ameliorer(job, u, force), cle=f"amelioration:{u}")
    st = stats()
    job.prevoir(_estimations.get(u) or (b["pages"] or 0) * (st["s_par_mp"] * 2.5 + 0.15))
    return job.dict() | {"book": u}


def annuler(u: str) -> None:
    _annulations.add(u)


def _ameliorer(job: jobs.Job, u: str, force: float) -> dict:
    job.detail = "démarrage du module"
    demarrer()
    b = _livre(u)
    src = source(u, b)
    ORIGINAUX.mkdir(exist_ok=True)
    tmp = ORIGINAUX / f".tmp-{u}.cbz"
    tmp.unlink(missing_ok=True)
    tid = _http("POST", "/enhance", {"src": str(src), "dest": str(tmp), "force": force})["id"]
    job.detail = "ouverture de l'album"
    try:
        while True:
            time.sleep(1)
            if u in _annulations:
                _http("POST", f"/jobs/{tid}/cancel")
            t = _http("GET", f"/jobs/{tid}")
            if t["total"]:
                job.avancer(t["done"] / t["total"] * 0.97, f"planche {t['done']} / {t['total']}")
            elif t.get("phase") == "planche" or t["status"] == "running":
                job.detail = "chargement des modèles"
            if t["status"] in ("done", "error", "cancelled"):
                break
        if t["status"] == "cancelled":
            raise media.ErreurMedia("Amélioration annulée")
        if t["status"] == "error":
            raise media.ErreurMedia(f"Le module a échoué : {t['error']}")
        job.avancer(0.98, "remplacement du fichier")
        _remplacer(u, tmp, {"at": time.time(), "force": round(force, 3), "improved": t["improved"], "pages": t["total"]})
        return {"book": u, "improved": t["improved"]}
    finally:
        _annulations.discard(u)
        tmp.unlink(missing_ok=True)


def _remplacer(u: str, nouveau: Path, info: dict) -> None:
    """Met la version améliorée à la place de l'album ; l'original part dans _AMELIORATIONS."""
    if media.lire_uuid(nouveau) != u:
        raise media.ErreurMedia("La version améliorée n'a pas le bon identifiant")
    with media.DISQUE:
        b = _livre(u)
        actuel = BIBLIO / b["path"]
        orig = ORIGINAUX / f"{u}.cbz"
        if orig.exists():
            actuel.unlink(missing_ok=True)          # ancienne version améliorée
        else:
            shutil.move(str(actuel), str(orig))      # même disque : simple renommage
        os.replace(nouveau, actuel)
        st = actuel.stat()
        with db.transaction() as c:
            # meta_dirty : réécrit le ComicInfo à jour (l'original peut dater d'avant des modifications)
            c.execute("UPDATE books SET enhanced = ?, size = ?, mtime = ?, fingerprint = ?, meta_dirty = 1, rev = ? "
                      "WHERE uuid = ?", (json.dumps(info), st.st_size, st.st_mtime, media.empreinte(actuel),
                                         db.nouvelle_rev(c), u))
            db.historique(c, "amélioration", f"{b['path']} ({info['improved']} planche(s), force {round(info['force'] * 100)} %)")
        media.appliquer(u)
    _rafraichir(u)


def retirer(u: str) -> dict:
    return jobs.file.soumettre("amelioration", "Retrait d'une amélioration", lambda job: _retirer(u),
                               cle=f"retrait:{u}").dict()


def _retirer(u: str) -> None:
    with media.DISQUE:
        b = _livre(u)
        orig = ORIGINAUX / f"{u}.cbz"
        if not orig.exists():
            raise media.ErreurMedia("L'original n'est plus disponible")
        actuel = BIBLIO / b["path"]
        os.replace(orig, actuel)
        st = actuel.stat()
        with db.transaction() as c:
            c.execute("UPDATE books SET enhanced = NULL, size = ?, mtime = ?, fingerprint = ?, meta_dirty = 1, rev = ? "
                      "WHERE uuid = ?", (st.st_size, st.st_mtime, media.empreinte(actuel), db.nouvelle_rev(c), u))
            db.historique(c, "amélioration retirée", b["path"])
        media.appliquer(u)
    _rafraichir(u)


def _rafraichir(u: str) -> None:
    media.chemin_couverture(u).unlink(missing_ok=True)
    with db.transaction() as c:
        c.execute("UPDATE books SET cover_rev = cover_rev + 1, rev = ? WHERE uuid = ?", (db.nouvelle_rev(c), u))
    media.generer_couverture(u)
    shutil.rmtree(APERCUS / u, ignore_errors=True)
    _apercus.pop(u, None)
