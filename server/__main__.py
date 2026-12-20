"""Démarrage : python -m server   (ou pythonw -m server, sans fenêtre)."""
import logging
import sys

from .config import CFG, LOGS

# Sous pythonw, il n'y a pas de console : on redirige la sortie vers un fichier.
if sys.stdout is None or sys.stderr is None:
    journal = open(LOGS / "serveur.log", "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or journal
    sys.stderr = sys.stderr or journal

logging.basicConfig(filename=LOGS / "serveur.log", level=logging.INFO, encoding="utf-8",
                    format="%(asctime)s %(levelname)s %(name)s : %(message)s")

import uvicorn  # noqa: E402

from . import ftp  # noqa: E402
from .app import app  # noqa: E402

if __name__ == "__main__":
    from .reglages import attendre_ancien_processus
    attendre_ancien_processus()      # après un changement de bibliothèque : l'ancien serveur libère les ports
    ftp.demarrer()
    web = CFG.get("web", {})
    uvicorn.run(app, host=web.get("hote", "0.0.0.0"), port=web.get("port", 8420),
                log_level="warning", access_log=False)
