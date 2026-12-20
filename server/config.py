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

_fichier = Path(os.environ.get("NINEREADER_CONFIG", BASE / "config.json"))
if not _fichier.exists():
    _fichier = BASE / "config.example.json"
CFG: dict = json.loads(_fichier.read_text(encoding="utf-8"))

BIBLIO = Path(CFG.get("bibliotheque", r"D:\COMICS"))
INBOX = BIBLIO / "_INBOX"
A_VERIFIER = BIBLIO / "_A_VERIFIER"

for d in (DATA, LOGS, COVERS):
    d.mkdir(parents=True, exist_ok=True)
