"""Crée une petite bibliothèque de test SYNTHÉTIQUE (aucun accès à la vraie bibliothèque).

    python tests/make_test_lib.py            -> C:\\Temp\\nrtest (COMICS + data + config.json)
"""
import io
import json
import shutil
import sys
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

T = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"C:\Temp\nrtest")


def cbz(dest: Path, serie: str, numero: int, titre: str, pages: int = 6) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w") as z:
        for i in range(pages):
            im = Image.new("RGB", (800, 1130), (30 + 20 * i, 60, 90))
            ImageDraw.Draw(im).text((40, 40), f"{serie} T{numero} p{i + 1}", fill="white")
            b = io.BytesIO()
            im.save(b, "JPEG", quality=70)
            z.writestr(f"{i + 1:03d}.jpg", b.getvalue())
        z.writestr("ComicInfo.xml", f'<?xml version="1.0"?><ComicInfo><Series>{serie}</Series><Number>{numero}</Number>'
                                    f"<Title>{titre}</Title><Writer>Auteur Test</Writer></ComicInfo>")


def main():
    for d in ("COMICS", "data"):
        shutil.rmtree(T / d, ignore_errors=True)
    lib = T / "COMICS"
    (lib / "_INBOX").mkdir(parents=True)
    (T / "data").mkdir(parents=True)
    cbz(lib / "Juan Solo" / "Juan Solo - T01 - Fils de flingue.cbz", "Juan Solo", 1, "Fils de flingue")
    for n, t in ((1, "Mange"), (2, "L'Apocalypse selon saint Jacky"), (3, "Pourvu que les bouddhistes se trompent")):
        cbz(lib / "Blast" / f"Blast - T{n:02d} - {t}.cbz", "Blast", n, t)
    (T / "config.json").write_text(json.dumps({"bibliotheque": str(lib), "web": {"hote": "127.0.0.1", "port": 8431},
                                               "ftp": {"actif": False}}), encoding="utf-8")
    print(f"Bibliothèque de test prête : {lib}")


if __name__ == "__main__":
    main()
