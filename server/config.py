"""Réglages communs (config.json à la racine du projet)."""
from __future__ import annotations

import json
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("NINEREADER_DATA", BASE / "data"))   # surchargeable pour les tests
LOGS = DATA / "logs"
COVERS = DATA / "covers"
DB = DATA / "comicbase.db"
WEB_BUILD = BASE / "web" / "build"
TRI_SCRIPT = BASE / "tri" / "tri_bd.py"
VERROU_TRI = DATA / "tri.lock"

# fichier où l'interface enregistre les réglages (Gestion > Réglages)
FICHIER_CONFIG = Path(os.environ.get("NINEREADER_CONFIG", BASE / "config.json"))
_fichier = FICHIER_CONFIG if FICHIER_CONFIG.exists() else BASE / "config.example.json"
CFG: dict = json.loads(_fichier.read_text(encoding="utf-8"))

# Chemin de la bibliothèque : réglé depuis l'interface. Valeur par défaut seulement si rien n'est configuré.
BIBLIO_DEFAUT = Path.home() / "Comics"
BIBLIO = Path(CFG.get("bibliotheque") or BIBLIO_DEFAUT)
INBOX = BIBLIO / "_INBOX"
A_VERIFIER = BIBLIO / "_A_VERIFIER"

for d in (DATA, LOGS, COVERS):
    d.mkdir(parents=True, exist_ok=True)
