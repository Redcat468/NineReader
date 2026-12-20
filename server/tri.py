"""Lancement du script de tri (tri/tri_bd.py) depuis l'interface, avec suivi en direct."""
from __future__ import annotations

import ctypes
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

from .config import A_VERIFIER, BIBLIO, INBOX, TRI_SCRIPT, VERROU_TRI
from .library import scanner

SANS_FENETRE = 0x08000000 if os.name == "nt" else 0
EXT_ACCEPTEES = {".cbz", ".zip", ".cbr", ".rar", ".cb7", ".7z", ".pdf"}


def _python() -> str:
    """python.exe (et pas pythonw.exe) pour récupérer la sortie du script."""
    exe = Path(sys.executable)
    console = exe.with_name("python.exe")
    return str(console if console.exists() else exe)


def _processus_actif(pid: str) -> bool:
    if os.name != "nt":
        return False
    try:
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
    except ValueError:
        return False
    if not h:
        return False
    code = ctypes.c_ulong()
    ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(h)
    return code.value == 259


class Tri:
    def __init__(self):
        self.lignes: deque[tuple[int, str]] = deque(maxlen=3000)
        self.compteur = 0
        self.proc: subprocess.Popen | None = None
        self.debut: float | None = None
        self.fin: float | None = None
        self.code: int | None = None
        self.mode = "inbox"
        self.resume = ""
        self._verrou = threading.Lock()

    # état ----------------------------------------------------------------
    @property
    def en_cours(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def externe(self) -> bool:
        """Un tri lancé hors de l'interface (raccourci bureau) est-il en cours ?"""
        return (not self.en_cours and VERROU_TRI.exists()
                and _processus_actif(VERROU_TRI.read_text(errors="ignore").strip() or "0"))

    def etat(self) -> dict:
        return {"running": self.en_cours, "external": self.externe(), "started": self.debut,
                "finished": self.fin, "code": self.code, "mode": self.mode, "summary": self.resume,
                "cursor": self.compteur}

    def depuis(self, curseur: int) -> list[dict]:
        return [{"n": n, "text": t} for n, t in list(self.lignes) if n > curseur]

    def _ajouter(self, texte: str) -> None:
        self.compteur += 1
        self.lignes.append((self.compteur, texte))

    # lancement -----------------------------------------------------------
    def lancer(self, simulation: bool = False) -> dict:
        with self._verrou:
            if self.en_cours or self.externe():
                return {"ok": False, "error": "Un tri est déjà en cours."}
            self.lignes.clear()
            self.debut, self.fin, self.code, self.resume = time.time(), None, None, ""
            self.mode = "simulation" if simulation else "inbox"
            env = {k: v for k, v in os.environ.items()
                   if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN",
                                "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX")}
            env.update(PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", PYTHONWARNINGS="ignore")
            cmd = [_python(), str(TRI_SCRIPT)] + (["--simulation"] if simulation else [])
            self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                         stdin=subprocess.DEVNULL, env=env, cwd=str(TRI_SCRIPT.parent),
                                         creationflags=SANS_FENETRE, encoding="utf-8", errors="replace",
                                         bufsize=1)
            threading.Thread(target=self._suivre, daemon=True).start()
            return {"ok": True}

    def _suivre(self) -> None:
        assert self.proc and self.proc.stdout
        for ligne in self.proc.stdout:
            ligne = ligne.rstrip()
            if ligne:
                self._ajouter(ligne)
                if ligne.split("  ", 1)[-1].startswith(("Terminé", "Rien à trier")):
                    self.resume = ligne.split("  ", 1)[-1]
        self.code = self.proc.wait()
        self.fin = time.time()
        if not self.resume:
            self.resume = "Terminé" if self.code == 0 else f"Le tri s'est arrêté (code {self.code})"
        scanner.scanner()   # la bibliothèque a changé : on met l'index à jour

    def arreter(self) -> dict:
        if self.en_cours and self.proc:
            if os.name == "nt":
                # arrête aussi les processus enfants (claude, 7z)
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)],
                               capture_output=True, creationflags=SANS_FENETRE)
            else:
                self.proc.terminate()
            self._ajouter("Tri interrompu depuis l'interface.")
            VERROU_TRI.unlink(missing_ok=True)
            return {"ok": True}
        return {"ok": False}


tri = Tri()


# --------------------------------------------------------------------------- inbox / à vérifier
def _taille_dossier(d: Path) -> int:
    return sum(f.stat().st_size for f in d.rglob("*") if f.is_file())


def contenu_inbox() -> list[dict]:
    if not INBOX.exists():
        return []
    items = []
    for f in sorted(INBOX.iterdir(), key=lambda p: p.name.lower()):
        if f.name.startswith("."):
            continue
        st = f.stat()
        items.append({"name": f.name, "dir": f.is_dir(),
                      "size": _taille_dossier(f) if f.is_dir() else st.st_size, "mtime": st.st_mtime})
    return items


RE_RAISON = re.compile(r"^Raison : (.+)$", re.M)


def contenu_a_verifier() -> list[dict]:
    if not A_VERIFIER.exists():
        return []
    items = []
    for f in sorted(A_VERIFIER.rglob("*"), key=lambda p: -p.stat().st_mtime):
        if not f.is_file() or f.name.endswith(".A_LIRE.txt") or f.name == "CHEVAUCHEMENTS.A_LIRE.txt":
            continue
        rapport = f.with_name(f.name + ".A_LIRE.txt")
        texte = rapport.read_text(encoding="utf-8", errors="ignore") if rapport.exists() else ""
        m = RE_RAISON.search(texte)
        items.append({"name": f.name, "folder": str(f.parent.relative_to(A_VERIFIER)).replace(".", "") or "",
                      "size": f.stat().st_size, "mtime": f.stat().st_mtime,
                      "reason": m.group(1) if m else "", "report": texte})
    return items


def chevauchements() -> str:
    f = A_VERIFIER / "CHEVAUCHEMENTS.A_LIRE.txt"
    return f.read_text(encoding="utf-8", errors="ignore") if f.exists() else ""


def _cible_sure(dossier: Path, nom: str) -> Path:
    nom = Path(nom).name  # pas de chemin relatif malveillant
    cible = dossier / nom
    i = 2
    while cible.exists():
        cible = dossier / f"{Path(nom).stem} ({i}){Path(nom).suffix}"
        i += 1
    return cible


def remettre_dans_inbox(folder: str, nom: str) -> bool:
    src = (A_VERIFIER / folder / Path(nom).name).resolve()
    if A_VERIFIER.resolve() not in src.parents or not src.exists():
        return False
    INBOX.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(_cible_sure(INBOX, src.name)))
    rapport = src.with_name(src.name + ".A_LIRE.txt")
    rapport.unlink(missing_ok=True)
    return True


def fichier_upload(nom: str) -> Path | None:
    if Path(nom).suffix.lower() not in EXT_ACCEPTEES:
        return None
    INBOX.mkdir(parents=True, exist_ok=True)
    return _cible_sure(INBOX, nom)


__all__ = ["tri", "contenu_inbox", "contenu_a_verifier", "chevauchements", "remettre_dans_inbox",
           "fichier_upload", "BIBLIO"]
