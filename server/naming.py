"""Règles de nommage canoniques : c'est le serveur qui décide où vit chaque fichier.

  <Série>/<Série> - T01 - Titre.cbz
  <Série>/<Série> - Intégrale T01 à T07 - Titre.cbz
  <Série>/<Série> - HS01 - Titre.cbz
  <Série>/<Titre>.cbz                (one-shot)
"""
from __future__ import annotations

import re
import unicodedata

INTERDITS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def nom_propre(texte: str) -> str:
    texte = unicodedata.normalize("NFC", texte or "")
    texte = INTERDITS.sub(" ", texte).replace("’", "'")
    texte = re.sub(r"\s+", " ", texte).strip(" .")
    return texte[:150] or "Sans titre"


def num(n) -> str:
    if n is None:
        return ""
    f = float(n)
    return f"{int(f):02d}" if f.is_integer() else f"{f:04.1f}".replace(".", ",")


def nom_fichier(b: dict, serie: str) -> str:
    """b : kind, number, number_end, title."""
    titre = (b.get("title") or "").strip()
    titre_utile = titre and titre.lower() != serie.lower()
    k, n, n2 = b.get("kind"), b.get("number"), b.get("number_end")
    if k == "oneshot":
        base = titre or serie
    elif k == "integrale":
        base = f"{serie} - Intégrale"
        if n is not None and n2 is not None and n2 != n:
            base += f" T{num(n)} à T{num(n2)}"
        elif n is not None:
            base += f" T{num(n)}"
        if titre_utile:
            base += f" - {titre}"
    elif k == "hs":
        base = f"{serie} - HS{num(n)}" if n is not None else f"{serie} - Hors-série"
        if titre_utile:
            base += f" - {titre}"
    else:  # tome
        base = f"{serie} - T{num(n)}" if n is not None else serie
        if titre_utile:
            base += f" - {titre}"
    return nom_propre(base) + ".cbz"


def cle_tri(nom: str) -> str:
    """Nom sans article, pour le tri alphabétique."""
    return re.sub(r"^(le |la |les |l'|the |un |une |des )", "", (nom or "").lower())
