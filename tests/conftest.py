"""Garde-fou : les tests modifient, renomment et SUPPRIMENT des albums. Ils ne doivent JAMAIS tourner sur la
vraie bibliothèque. On impose la bibliothèque de test (C:\\Temp\\nrtest, recréée par reset_test_lib.sh) avant
tout import du serveur, et on refuse de démarrer si la configuration désigne autre chose.
"""
import json
import os
from pathlib import Path

TEST = Path(os.environ.get("NINEREADER_TEST_DIR", r"C:\Temp\nrtest"))
CONFIG = TEST / "config.json"

# bibliothèque synthétique recréée à neuf à chaque session (aucun accès à la vraie bibliothèque)
import sys  # noqa: E402
sys.path.insert(0, str(Path(__file__).parent))
import make_test_lib  # noqa: E402
make_test_lib.T = TEST
make_test_lib.main()

# imposé, même si l'environnement dit autre chose
os.environ["NINEREADER_CONFIG"] = str(CONFIG)
os.environ["NINEREADER_DATA"] = str(TEST / "data")

_biblio = Path(json.loads(CONFIG.read_text(encoding="utf-8"))["bibliotheque"]).resolve()
_reelle = Path(__file__).resolve().parents[1] / "config.json"
_interdite = Path(json.loads(_reelle.read_text(encoding="utf-8")).get("bibliotheque", r"D:\COMICS")).resolve() \
    if _reelle.exists() else Path(r"D:\COMICS").resolve()
if _biblio == _interdite or TEST.resolve() not in _biblio.parents:
    raise SystemExit(f"REFUS : la bibliothèque de test ({_biblio}) n'est pas dans {TEST} ou est la vraie bibliothèque.")


def pytest_sessionstart(session):
    from server.config import BIBLIO, DATA
    assert Path(BIBLIO).resolve() == _biblio, f"Le serveur pointe sur {BIBLIO} au lieu de {_biblio}"
    assert TEST.resolve() in Path(DATA).resolve().parents or Path(DATA).resolve() == (TEST / "data").resolve()
