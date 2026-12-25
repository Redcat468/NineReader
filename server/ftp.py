"""Serveur FTP en lecture seule (pour Comic Drive sur la tablette), lancé dans un thread du serveur web.
Les dossiers techniques (_INBOX, _ORIGINAUX, _A_VERIFIER, __SCRIPT…) sont masqués."""
from __future__ import annotations

import logging
import threading
from pathlib import Path

from pyftpdlib.authorizers import DummyAuthorizer
from pyftpdlib.filesystems import AbstractedFS
from pyftpdlib.handlers import FTPHandler
from pyftpdlib.servers import FTPServer

from .config import BIBLIO, CFG, LOGS


class FSMasque(AbstractedFS):
    """Cache les dossiers/fichiers dont le nom commence par « _ » ou « . »."""

    def listdir(self, path):
        return [n for n in super().listdir(path) if not n.startswith(("_", "."))]

    def validpath(self, path):
        if not super().validpath(path):
            return False
        rel = Path(path).resolve().relative_to(Path(self.root).resolve())
        return not any(part.startswith(("_", ".")) for part in rel.parts)


def demarrer() -> FTPServer | None:
    c = CFG.get("ftp", {})
    if not c.get("actif", False):   # désactivé par défaut (lecture FTP héritée, pour Comic Drive)
        return None
    journal = logging.getLogger("pyftpdlib")
    journal.setLevel(logging.INFO)
    journal.propagate = False
    h = logging.FileHandler(LOGS / "ftp.log", encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    journal.addHandler(h)

    auth = DummyAuthorizer()
    auth.add_user(c["utilisateur"], c["mot_de_passe"], str(BIBLIO), perm="elr")  # lecture seule

    class Handler(FTPHandler):
        pass

    Handler.authorizer = auth
    Handler.abstracted_fs = FSMasque
    Handler.encoding = "utf-8"
    Handler.passive_ports = range(c["ports_passifs"][0], c["ports_passifs"][1] + 1)
    Handler.banner = "NineReader"
    serveur = FTPServer(("0.0.0.0", c["port"]), Handler)
    serveur.max_cons = 20
    threading.Thread(target=serveur.serve_forever, kwargs={"handle_exit": False}, daemon=True,
                     name="ftp").start()
    return serveur
