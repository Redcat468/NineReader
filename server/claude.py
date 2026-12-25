"""Module complémentaire « identification par Claude Code ».

NineReader utilise le programme `claude` officiel, installé et connecté par l'utilisateur lui-même
(abonnement claude.ai). Il ne collecte, ne stocke et ne relaie AUCUN identifiant ni jeton :
- installation : lance l'installeur officiel (https://claude.ai/install.ps1), sans droits admin ;
- connexion : ouvre sur le PC serveur une fenêtre `claude auth login` où l'utilisateur se connecte ;
- état : `claude auth status` (JSON) ; test : une petite requête réelle.
Les appels se font toujours sans clé API (variables ANTHROPIC_* et fournisseurs cloud retirés), jamais en --bare.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import threading
import time
from collections import deque
from pathlib import Path

log = logging.getLogger("ninereader")

SANS_FENETRE = 0x08000000 if os.name == "nt" else 0
NOUVELLE_CONSOLE = 0x00000010 if os.name == "nt" else 0
VARIABLES_API = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX",
                 "CLAUDE_CODE_USE_FOUNDRY")
INSTALLEUR = "irm https://claude.ai/install.ps1 | iex"


def executable() -> str | None:
    trouve = shutil.which("claude")
    if trouve:
        return trouve
    for p in (Path.home() / ".local" / "bin" / "claude.exe", Path.home() / ".local" / "bin" / "claude"):
        if p.exists():
            return str(p)
    return None


def env_abonnement() -> dict:
    """Environnement des appels à Claude Code : abonnement uniquement, jamais une clé API payante."""
    return {k: v for k, v in os.environ.items() if k not in VARIABLES_API}


class _Installation:
    def __init__(self):
        self.en_cours = False
        self.erreur = ""
        self.journal: deque[str] = deque(maxlen=40)
        self.fini = 0.0


installation = _Installation()
_cache: dict = {}


def _executer(args: list[str], timeout: float = 20) -> subprocess.CompletedProcess | None:
    exe = executable()
    if not exe:
        return None
    try:
        return subprocess.run([exe, *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                              env=env_abonnement(), timeout=timeout, creationflags=SANS_FENETRE)
    except (OSError, subprocess.TimeoutExpired) as e:
        log.warning("claude %s : %s", " ".join(args), e)
        return None


def _statut_connexion() -> dict:
    r = _executer(["auth", "status"])
    if r is None:
        return {"logged_in": False, "method": None}
    try:
        d = json.loads(r.stdout or "{}")
    except ValueError:
        d = {}
    methode = d.get("authMethod")
    return {"logged_in": r.returncode == 0 and methode not in (None, "none"), "method": methode,
            "account": d.get("email") or d.get("account") or None, "expires": d.get("loginExpiresAt")}


def _version() -> str | None:
    r = _executer(["--version"], timeout=10)
    return (r.stdout or "").strip().split(" ")[0] if r and r.returncode == 0 else None


def tester() -> dict:
    """Petite requête réelle (consomme un peu de quota de l'abonnement)."""
    exe = executable()
    if not exe:
        return {"ok": False, "message": "Claude Code n'est pas installé"}
    t0 = time.time()
    try:
        r = subprocess.run([exe, "-p", "--model", "haiku", "--output-format", "json", "--no-session-persistence",
                            "--setting-sources", "", "--strict-mcp-config"], input="Réponds uniquement : OK",
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=env_abonnement(),
                           timeout=120, creationflags=SANS_FENETRE)
        sortie = json.loads(r.stdout or "{}")
    except subprocess.TimeoutExpired:
        return {"ok": False, "message": "Pas de réponse en 2 minutes"}
    except (OSError, ValueError):
        return {"ok": False, "message": "Réponse illisible de Claude Code"}
    if r.returncode != 0 or sortie.get("is_error"):
        return {"ok": False, "message": str(sortie.get("result") or r.stderr or "Échec")[:300]}
    return {"ok": True, "message": f"Claude Code répond ({time.time() - t0:.1f} s)"}


def etat(tester_: bool = False) -> dict:
    exe = executable()
    d = {"installed": bool(exe), "path": exe, "version": _version() if exe else None,
         "installing": installation.en_cours, "install_error": installation.erreur,
         "install_log": list(installation.journal)[-8:],
         "api_key_in_env": any(os.environ.get(k) for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")),
         "logged_in": False, "method": None}
    if exe:
        d |= _statut_connexion()
    if tester_ and exe:
        d["test"] = tester()
    _cache.update(t=time.time(), installed=d["installed"], logged_in=d["logged_in"])
    return d


def etat_rapide() -> dict:
    """État mis en cache 60 s (affiché dans l'Inbox sans ralentir la page)."""
    if time.time() - _cache.get("t", 0) > 60:
        try:
            etat()
        except Exception:
            log.exception("état de Claude Code")
            return {"installed": bool(executable()), "logged_in": False}
    return {"installed": _cache.get("installed", False), "logged_in": _cache.get("logged_in", False)}


def installer() -> None:
    if installation.en_cours:
        return
    if os.name != "nt":
        raise RuntimeError("Installation automatique disponible sous Windows uniquement")
    installation.__init__()
    installation.en_cours = True

    def travail():
        try:
            p = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", INSTALLEUR],
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                 errors="replace", creationflags=SANS_FENETRE)
            for ligne in p.stdout:
                if ligne.strip():
                    installation.journal.append(ligne.strip())
            p.wait()
            if p.returncode or not executable():
                installation.erreur = "L'installation de Claude Code a échoué :\n" + "\n".join(list(installation.journal)[-6:])
            log.info("installation de Claude Code : %s", "échec" if installation.erreur else "réussie")
        except Exception as e:
            installation.erreur = str(e)
        finally:
            installation.en_cours = False
            installation.fini = time.time()
            _cache.clear()
    threading.Thread(target=travail, daemon=True, name="install-claude").start()


def ouvrir_connexion() -> None:
    """Ouvre, sur le PC serveur, une fenêtre où l'utilisateur se connecte lui-même à son compte Claude."""
    exe = executable()
    if not exe:
        raise RuntimeError("Claude Code n'est pas installé")
    titre = "Connexion a Claude Code (NineReader)"
    commande = f'title {titre} && echo Connecte-toi a ton compte Claude dans le navigateur qui s\'ouvre. && "{exe}" auth login && echo. && echo Connexion terminee : tu peux fermer cette fenetre. && pause'
    subprocess.Popen(["cmd", "/c", commande], env=env_abonnement(), creationflags=NOUVELLE_CONSOLE)
    _cache.clear()


def deconnecter() -> None:
    _executer(["auth", "logout"])
    _cache.clear()
