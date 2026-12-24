"""Génère toutes les déclinaisons du logo NineReader à partir de assets/logo/ninereader-source.png.

Relancer après tout changement du logo source :  .venv\\Scripts\\python scripts\\logo_assets.py

La source est une icône d'app (tuile noire arrondie : prisme doré + rayon arc-en-ciel) posée sur un
fond de présentation. On en tire :
- la tuile détourée (coins transparents) : logo web, logo dans l'app, écran de démarrage, README ;
- le motif seul sur fond transparent (halos compris) : premier plan de l'icône adaptative Android ;
- une silhouette blanche : icône à thème (monochrome) et notification.
"""
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "assets" / "logo" / "ninereader-source.png"
OUT = ROOT / "assets" / "logo"
WEB = ROOT / "web" / "static"
RES = ROOT / "android" / "app" / "src" / "main" / "res"

FOND = (18, 18, 21)          # fond de la tuile (aussi fond de l'icône adaptative)


def bords_tuile(im: Image.Image):
    """Boîte de la tuile sombre (bords mesurés sur les axes médians) et rayon des coins (diagonale)."""
    px = im.convert("L").load()
    n = im.width
    sombre = lambda v: v < 75
    g = next(x for x in range(n) if sombre(px[x, n // 2]))
    d = next(x for x in reversed(range(n)) if sombre(px[x, n // 2]))
    h = next(y for y in range(n) if sombre(px[n // 2, y]))
    b = next(y for y in reversed(range(n)) if sombre(px[n // 2, y]))
    diag = next(i for i in range(n) if sombre(px[i, i]))
    rayon = (diag - g) / (1 - 2 ** -0.5)
    return (g, h, d + 1, b + 1), rayon


def rectangle_arrondi(taille, boite, rayon, retrait=0.0, flou=0.0):
    """Masque anti-crénelé (dessiné ×4 puis réduit)."""
    k = 4
    m = Image.new("L", (taille[0] * k, taille[1] * k), 0)
    l, t, r, b = (v * k for v in boite)
    e = retrait * k
    ImageDraw.Draw(m).rounded_rectangle([l + e, t + e, r - e, b - e], radius=max(1, (rayon - retrait) * k), fill=255)
    m = m.resize(taille, Image.LANCZOS)
    return m.filter(ImageFilter.GaussianBlur(flou)) if flou else m


def carre_centre(cx, cy, cote):
    return (round(cx - cote / 2), round(cy - cote / 2), round(cx + cote / 2), round(cy + cote / 2))


def recadre(im, box, fond=(0, 0, 0, 0)):
    """crop qui complète par [fond] hors image."""
    out = Image.new(im.mode, (box[2] - box[0], box[3] - box[1]), fond if im.mode == "RGBA" else 0)
    out.paste(im, (-box[0], -box[1]), im if im.mode == "RGBA" else None)
    return out


def main():
    src = Image.open(SRC).convert("RGB")
    boite, rayon = bords_tuile(src)
    cote = boite[2] - boite[0]
    cx, cy = (boite[0] + boite[2]) / 2, (boite[1] + boite[3]) / 2

    # --- tuile détourée (le masque mord d'1 px pour ne pas garder l'ombre portée du fond)
    tuile = src.convert("RGBA")
    tuile.putalpha(rectangle_arrondi(src.size, boite, rayon, retrait=1))
    tuile = tuile.crop(boite)
    tuile.save(OUT / "ninereader-logo.png")
    tuile.save(OUT / "mark.png")

    # --- motif seul (prisme + rayon) : « couleur → transparence » contre le noir de la tuile,
    # limité à l'intérieur du filet doré (retrait ≈ 3,5 % du côté)
    interieur = rectangle_arrondi(src.size, boite, rayon, retrait=cote * 0.035, flou=2)
    mx = src.split()
    lum = ImageChops.lighter(ImageChops.lighter(mx[0], mx[1]), mx[2])           # max(R, G, B)
    alpha = lum.point(lambda v: max(0, min(255, round((v - 52) * 255 / 163))))
    alpha = ImageChops.multiply(alpha, interieur)
    # couleur « dé-prémultipliée » pour garder des teintes saturées dans les halos
    motif = Image.new("RGBA", src.size)
    sp, ap, mp = src.load(), alpha.load(), motif.load()
    for y in range(src.height):
        for x in range(src.width):
            a = ap[x, y]
            if a:
                r, g, b = sp[x, y]
                f = 255 / max(a, 1)
                mp[x, y] = (min(255, round(FOND[0] + (r - FOND[0]) * f)), min(255, round(FOND[1] + (g - FOND[1]) * f)),
                            min(255, round(FOND[2] + (b - FOND[2]) * f)), a)
    bbox_motif = alpha.point(lambda v: 255 if v > 128 else 0).getbbox()
    # largeur du prisme (le rayon vertical ne compte pas pour le cadrage)
    largeur = bbox_motif[2] - bbox_motif[0]

    # --- silhouette blanche (parties franches seulement, sans halo)
    nette = alpha.point(lambda v: 255 if v > 150 else 0).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    sil = Image.new("RGBA", src.size, (255, 255, 255, 0))
    sil.putalpha(nette.filter(ImageFilter.GaussianBlur(0.6)))
    recadre(sil, carre_centre(cx, cy, largeur * 1.25)).save(OUT / "mark-silhouette.png")

    # --- web
    tuile.resize((256, 256), Image.LANCZOS).save(WEB / "logo-mark.png")
    tuile.resize((64, 64), Image.LANCZOS).save(WEB / "favicon.png")
    tuile.save(WEB / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    # icônes pleines (iOS arrondit lui-même) : motif sur fond uni, sans le filet doré
    plein = Image.new("RGBA", src.size, FOND + (255,))
    plein.alpha_composite(motif)
    pleine = recadre(plein, carre_centre(cx, cy, largeur * 1.45), FOND + (255,)).convert("RGB")
    pleine.resize((180, 180), Image.LANCZOS).save(WEB / "apple-touch-icon.png")
    pleine.resize((512, 512), Image.LANCZOS).save(WEB / "icon-512.png")

    # --- Android (drawable-nodpi : une seule résolution haute, le système réduit)
    nodpi = RES / "drawable-nodpi"
    nodpi.mkdir(exist_ok=True)
    # icône adaptative 108 dp : le prisme tient dans la zone sûre (cercle de 66 dp) → largeur ≈ 58 dp
    adapt = carre_centre(cx, cy, largeur * 108 / 58)
    recadre(motif, adapt).resize((432, 432), Image.LANCZOS).save(nodpi / "ic_launcher_foreground.png")
    recadre(sil, adapt).resize((432, 432), Image.LANCZOS).save(nodpi / "ic_launcher_monochrome.png")
    # écran de démarrage : icône 240 dp dont seul le disque central de 160 dp est visible → tuile de 120 dp
    recadre(tuile, carre_centre(cote / 2, cote / 2, cote * 2)).resize((480, 480), Image.LANCZOS).save(nodpi / "splash_logo.png")
    # dans l'app
    tuile.resize((256, 256), Image.LANCZOS).save(nodpi / "logo_mark.png")
    # notification (24 dp, silhouette)
    recadre(sil, carre_centre(cx, cy, largeur * 1.15)).resize((96, 96), Image.LANCZOS).save(nodpi / "ic_notification.png")
    print("ok", boite, round(rayon), bbox_motif)


if __name__ == "__main__":
    main()
