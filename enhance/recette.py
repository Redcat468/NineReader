"""Recette d'amélioration des planches (« variante 4 » validée sur Transmetropolitan et Fables).

Deux modèles tournent sur chaque planche :
- IllustrationJaNai V3 detail (×2) : fidèle au dessin, garde le grain d'impression ;
- Real-ESRGAN animevideov3 (×4, réduit ensuite) : trait plus franc.

Le curseur « force » (0 → 1) parcourt quatre points d'ancrage :
    0      original (simplement agrandi)
    1/3    JaNai seul (fidèle)
    2/3    moitié JaNai, moitié ESRGAN  ← recette recommandée
    1      ESRGAN seul (le plus net)
Entre deux ancrages, on mélange linéairement les deux images voisines : jamais d'image floue
mélangée à une image nette, donc pas de halo autour des traits.
"""
from __future__ import annotations

import io
import threading
import os
from pathlib import Path

import numpy as np
import torch
from PIL import Image

DOSSIER_MODELES = Path(os.environ.get("NINEREADER_MODULE_DIR") or Path(__file__).resolve().parent) / "models"
MODELES = {
    "janai": "2x_IllustrationJaNai_V3detail_FDAT_M_unshuffle_40k_fp16.safetensors",
    "esrgan": "realesr-animevideov3.pth",
}
HAUTEUR_MAX = 3200          # au-delà, la tablette n'affiche rien de plus
HAUTEUR_DEJA_BONNE = 2600   # planche déjà en haute définition : laissée telle quelle
FORCE_DEFAUT = 2 / 3
QUALITE_JPEG = 90
TUILE, MARGE = 512, 32

_modeles: dict = {}
_verrou = threading.Lock()


def appareil() -> str:
    return torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU"


def charger() -> dict:
    """Charge les deux modèles une seule fois (≈ 2 s), sur le GPU si possible."""
    with _verrou:
        if _modeles:
            return _modeles
        from spandrel import ModelLoader
        dev = "cuda" if torch.cuda.is_available() else "cpu"
        for nom, fichier in MODELES.items():
            m = ModelLoader().load_from_file(DOSSIER_MODELES / fichier)
            m = m.to(dev).eval()
            demi = dev == "cuda" and m.supports_half
            if demi:
                m = m.half()
            _modeles[nom] = (m, demi)
        return _modeles


def _passer(modele, demi: bool, x: np.ndarray) -> np.ndarray:
    """Applique un modèle par tuiles (VRAM bornée) ; x : (h, w, 3) float32 → (h·s, w·s, 3) uint8."""
    h, w, _ = x.shape
    dev = next(modele.model.parameters()).device
    xp = np.pad(x, ((MARGE, MARGE + TUILE), (MARGE, MARGE + TUILE), (0, 0)), mode="reflect")
    s = modele.scale
    out = np.zeros((h * s, w * s, 3), np.uint8)
    pas = TUILE - 2 * MARGE
    with torch.inference_mode():
        for y in range(0, h, pas):
            for x0 in range(0, w, pas):
                t = torch.from_numpy(np.ascontiguousarray(xp[y:y + TUILE, x0:x0 + TUILE].transpose(2, 0, 1)))[None]
                t = t.to(dev, dtype=torch.float16 if demi else torch.float32)
                r = modele(t)[0].float().clamp_(0, 1).mul_(255).round_().byte().permute(1, 2, 0).cpu().numpy()
                coeur = r[MARGE * s:(TUILE - MARGE) * s, MARGE * s:(TUILE - MARGE) * s]
                hh, ww = min(pas, h - y) * s, min(pas, w - x0) * s
                out[y * s:y * s + hh, x0 * s:x0 * s + ww] = coeur[:hh, :ww]
    return out


def taille_cible(w: int, h: int) -> tuple[int, int] | None:
    """Taille de sortie, ou None si la planche est déjà assez définie."""
    if h >= HAUTEUR_DEJA_BONNE:
        return None
    H = min(2 * h, HAUTEUR_MAX)
    return round(w * H / h), H


def variantes(img: Image.Image) -> dict[str, Image.Image] | None:
    """Les trois images de base (original agrandi, JaNai, ESRGAN), toutes à la taille cible."""
    img = img.convert("RGB")
    cible = taille_cible(*img.size)
    if not cible:
        return None
    m = charger()
    x = np.asarray(img, dtype=np.float32) / 255
    j = Image.fromarray(_passer(*m["janai"], x))
    e = Image.fromarray(_passer(*m["esrgan"], x))
    L = Image.Resampling.LANCZOS
    return {"original": img.resize(cible, L), "janai": j.resize(cible, L), "esrgan": e.resize(cible, L)}


def melanger(v: dict[str, Image.Image], force: float) -> Image.Image:
    f = min(1.0, max(0.0, force)) * 3
    o, j, e = v["original"], v["janai"], v["esrgan"]
    if f <= 1:
        return Image.blend(o, j, f)
    if f <= 2:
        return Image.blend(j, Image.blend(j, e, 0.5), f - 1)
    return Image.blend(Image.blend(j, e, 0.5), e, f - 2)


def ameliorer_image(donnees: bytes, force: float) -> bytes | None:
    """Renvoie la planche améliorée en JPEG, ou None si elle doit rester telle quelle."""
    img = Image.open(io.BytesIO(donnees))
    if getattr(img, "is_animated", False):
        return None
    v = variantes(img)
    if v is None:
        return None
    buf = io.BytesIO()
    melanger(v, force).save(buf, "JPEG", quality=QUALITE_JPEG)
    return buf.getvalue()


def jpeg(img: Image.Image, chemin: Path, qualite: int = 92) -> None:
    img.save(chemin, "JPEG", quality=qualite)
