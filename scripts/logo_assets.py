"""Génère toutes les déclinaisons du logo NineReader à partir de assets/logo/ninereader-logo.png.

Relancer après tout changement du logo source :  .venv\\Scripts\\python scripts\\logo_assets.py

- marque nette (N + porte, sans le halo lumineux de l'image source), sur fond transparent ;
- silhouette blanche pour les icônes monochromes Android (icône à thème, notification).
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "assets" / "logo" / "ninereader-logo.png"
OUT = ROOT / "assets" / "logo"
WEB = ROOT / "web" / "static"
RES = ROOT / "android" / "app" / "src" / "main" / "res"


def masque_jaune(im: Image.Image) -> Image.Image:
    """Le N plein (jaune franc ; le halo ne dépasse jamais R≈220)."""
    im = im.convert("RGB")
    m = Image.new("L", im.size, 0)
    pi, pm = im.load(), m.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b = pi[x, y]
            if r >= 235 and g >= 170 and b <= 120:
                pm[x, y] = 255
    # ne garder que le premier bloc de lignes jaunes (le N), pas le mot « Reader » en dessous
    lignes = [any(pm[x, y] for x in range(0, im.width, 2)) for y in range(im.height)]
    debut = lignes.index(True)
    fin = next((y for y in range(debut, im.height) if not lignes[y]), im.height)
    ImageDraw.Draw(m).rectangle([0, fin, im.width, im.height], fill=0)
    return m


def carre(box, marge):
    l, t, r, b = box
    cx, cy, s = (l + r) / 2, (t + b) / 2, max(r - l, b - t) * marge
    return (round(cx - s / 2), round(cy - s / 2), round(cx + s / 2), round(cy + s / 2))


def recadre(im, box):
    """crop qui complète par du transparent hors image."""
    out = Image.new(im.mode, (box[2] - box[0], box[3] - box[1]), (0, 0, 0, 0) if im.mode == "RGBA" else 0)
    out.paste(im, (-box[0], -box[1]))
    return out


def main():
    src = Image.open(SRC).convert("RGB")
    jaune = masque_jaune(src)
    nbox = jaune.getbbox()  # boîte du N

    # marque pleine : le N + l'intérieur de la fenêtre (trou fermé en bas par une ligne)
    barriere = jaune.copy()
    ImageDraw.Draw(barriere).line([(nbox[0], nbox[3] - 1), (nbox[2], nbox[3] - 1)], fill=255, width=3)
    remplissage = barriere.copy()
    ImageDraw.floodfill(remplissage, (0, 0), 128)
    plein = remplissage.point(lambda v: 0 if v == 128 else 255).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    marque = src.convert("RGBA")
    marque.putalpha(plein)

    # --- sources maîtres (sans halo : le N net, porte comprise)
    m = recadre(marque, carre(nbox, 1.0))
    m.save(OUT / "mark.png")
    sil = Image.new("RGBA", src.size, (255, 255, 255, 0))
    sil.putalpha(jaune)
    sil_full = sil
    sil = recadre(sil, carre(nbox, 1.25))
    sil.save(OUT / "mark-silhouette.png")

    # --- web
    m.resize((256, 256), Image.LANCZOS).save(WEB / "logo-mark.png")
    m.resize((64, 64), Image.LANCZOS).save(WEB / "favicon.png")
    m.save(WEB / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    tuile = Image.new("RGBA", (1000, 1000), (10, 10, 13, 255))
    tuile.alpha_composite(m.resize((620, 620), Image.LANCZOS), (190, 190))
    tuile.convert("RGB").resize((180, 180), Image.LANCZOS).save(WEB / "apple-touch-icon.png")
    tuile.convert("RGB").resize((512, 512), Image.LANCZOS).save(WEB / "icon-512.png")

    # --- Android (drawable-nodpi : une seule résolution haute, le système réduit)
    nodpi = RES / "drawable-nodpi"
    nodpi.mkdir(exist_ok=True)
    # icône adaptative 108 dp : le N doit tenir dans la zone sûre (cercle de 66 dp) → hauteur ≈ 50 dp
    h = nbox[3] - nbox[1]
    adapt = carre(nbox, 108 / 50 * h / max(nbox[2] - nbox[0], h))
    recadre(marque, adapt).resize((432, 432), Image.LANCZOS).save(nodpi / "ic_launcher_foreground.png")
    recadre(sil_full, adapt).resize((432, 432), Image.LANCZOS).save(nodpi / "ic_launcher_monochrome.png")
    # splash : icône 240 dp dont seul le disque central de 160 dp est visible
    recadre(marque, carre(nbox, 240 / 110 * h / max(nbox[2] - nbox[0], h))).resize((480, 480), Image.LANCZOS).save(nodpi / "splash_logo.png")
    # dans l'app
    m.resize((256, 256), Image.LANCZOS).save(nodpi / "logo_mark.png")
    # notification (24 dp, silhouette)
    sil.resize((96, 96), Image.LANCZOS).save(nodpi / "ic_notification.png")
    print("ok", nbox)


if __name__ == "__main__":
    main()
