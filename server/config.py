"""Réglages communs (config.json à la racine du projet)."""
from __future__ import annotations

import json
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
VERSION = (BASE / "VERSION").read_text(encoding="utf-8").strip() if (BASE / "VERSION").exists() else "0.0.0"

# Installé par l'installeur Windows (fichier « installed » à côté du programme) : les données vivent dans
# %LOCALAPPDATA%\NineReader, hors du dossier programme (remplacé à chaque mise à jour).
# Sinon (dossier de développement) : tout reste dans le projet, comme avant.
INSTALLE = (BASE / "installed").exists()
DONNEES_UTILISATEUR = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "NineReader"
RACINE_DONNEES = DONNEES_UTILISATEUR if INSTALLE else BASE
DATA = Path(os.environ.get("NINEREADER_DATA", RACINE_DONNEES / "data"))   # surchargeable pour les tests
LOGS = DATA / "logs"
COVERS = DATA / "covers"
WEB_BUILD = BASE / "web" / "build"
TRI_SCRIPT = BASE / "tri" / "tri_bd.py"
VERROU_TRI = DATA / "tri.lock"

# fichier où l'interface enregistre les réglages (Gestion > Réglages)
FICHIER_CONFIG = Path(os.environ.get("NINEREADER_CONFIG", RACINE_DONNEES / "config.json"))
_fichier = FICHIER_CONFIG if FICHIER_CONFIG.exists() else BASE / "config.example.json"
CFG: dict = json.loads(_fichier.read_text(encoding="utf-8"))

# Chemin de la bibliothèque : réglé depuis l'interface. Valeur par défaut seulement si rien n'est configuré.
BIBLIO_DEFAUT = Path.home() / "Comics"
BIBLIO = Path(CFG.get("bibliotheque") or BIBLIO_DEFAUT)
INBOX = BIBLIO / "_INBOX"
A_VERIFIER = BIBLIO / "_A_VERIFIER"

for d in (DATA, LOGS, COVERS):
    d.mkdir(parents=True, exist_ok=True)

# Module d'amélioration : environnement Python et modèles (plusieurs Go), à côté des données si installé
MODULE_DONNEES = Path(os.environ.get("NINEREADER_MODULE_DIR", (DONNEES_UTILISATEUR / "enhance") if INSTALLE else BASE / "enhance"))
