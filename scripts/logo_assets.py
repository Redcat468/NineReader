"""Génère toutes les déclinaisons du logo NineReader à partir de assets/logo/ninereader-logo.png.

Relancer après tout changement du logo source :  .venv\\Scripts\\python scripts\\logo_assets.py

- logo « détouré » : l'image source est un logo lumineux sur fond noir ; on la convertit en
  PNG transparent (alpha = luminosité max), ce qui garde le halo et se pose sur n'importe quel fond sombre ;
- marque propre (N + fenêtre, sans halo) pour les petites tailles (favicon) ;
- silhouette blanche pour les icônes monochromes Android (icône à thème, notification).
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "assets" / "logo" / "ninereader-logo.png"
OUT = ROOT / "assets" / "logo"
WEB = ROOT / "web" / "static"
RES = ROOT / "android" / "app" / "src" / "main" / "res"


def detoure(im: Image.Image) -> Image.Image:
    """Lumière sur noir → RGBA : alpha = max(R,G,B), couleur dé-prémultipliée."""
    im = im.convert("RGB")
    px = im.load()
    out = Image.new("RGBA", im.size)
    po = out.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b = px[x, y]
            a = max(r, g, b)
            a = 0 if a < 6 else a  # bruit du fond
            if a == 0:
                po[x, y] = (0, 0, 0, 0)
            else:
                po[x, y] = (min(255, r * 255 // a), min(255, g * 255 // a), min(255, b * 255 // a), a)
    return out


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

    lum = detoure(src)
    # version « N seul » : on efface le mot sous le N par un fondu (le halo du N reste)
    lum_n = lum.copy()
    a = lum_n.getchannel("A")
    pa = a.load()
    y0, y1 = nbox[3] - 5, nbox[3] + 48
    for y in range(y0, lum_n.height):
        t = min(1.0, (y - y0) / (y1 - y0))
        k = 1 - t * t * (3 - 2 * t)  # smoothstep
        for x in range(lum_n.width):
            pa[x, y] = int(pa[x, y] * k)
    lum_n.putalpha(a)

    # --- sources maîtres
    lum.crop(lum.getbbox()).save(OUT / "logo-full.png")  # logo + texte, transparent
    glow = recadre(lum_n, carre(nbox, 1.55))
    glow.save(OUT / "mark-glow.png")
    m = recadre(marque, carre(nbox, 1.0))
    m.save(OUT / "mark.png")
    sil = Image.new("RGBA", src.size, (255, 255, 255, 0))
    sil.putalpha(jaune)
    sil = recadre(sil, carre(nbox, 1.25))
    sil.save(OUT / "mark-silhouette.png")

    # --- web
    full = lum.crop(lum.getbbox())
    full.resize((768, round(768 * full.height / full.width)), Image.LANCZOS).save(WEB / "logo.png")
    glow.resize((256, 256), Image.LANCZOS).save(WEB / "logo-mark.png")
    m.resize((64, 64), Image.LANCZOS).save(WEB / "favicon.png")
    m.save(WEB / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    tuile = Image.new("RGBA", glow.size, (10, 10, 13, 255))
    tuile.alpha_composite(glow)
    tuile.convert("RGB").resize((180, 180), Image.LANCZOS).save(WEB / "apple-touch-icon.png")
    tuile.convert("RGB").resize((512, 512), Image.LANCZOS).save(WEB / "icon-512.png")

    # --- Android (drawable-nodpi : une seule résolution haute, le système réduit)
    nodpi = RES / "drawable-nodpi"
    nodpi.mkdir(exist_ok=True)
    # icône adaptative 108 dp : le N doit tenir dans la zone sûre (cercle de 66 dp) → hauteur ≈ 50 dp
    h = nbox[3] - nbox[1]
    adapt = carre(nbox, 108 / 50 * h / max(nbox[2] - nbox[0], h))
    recadre(lum_n, adapt).resize((432, 432), Image.LANCZOS).save(nodpi / "ic_launcher_foreground.png")
    sil_full = Image.new("RGBA", src.size, (255, 255, 255, 0))
    sil_full.putalpha(jaune)
    recadre(sil_full, adapt).resize((432, 432), Image.LANCZOS).save(nodpi / "ic_launcher_monochrome.png")
    # splash : icône 240 dp dont seul le disque central de 160 dp est visible
    recadre(lum_n, carre(nbox, 240 / 120 * h / max(nbox[2] - nbox[0], h))).resize((480, 480), Image.LANCZOS).save(nodpi / "splash_logo.png")
    # dans l'app
    glow.resize((384, 384), Image.LANCZOS).save(nodpi / "logo_mark.png")
    full = lum.crop(lum.getbbox())
    full.resize((900, round(900 * full.height / full.width)), Image.LANCZOS).save(nodpi / "logo_full.png")
    # notification (24 dp, silhouette)
    sil.resize((96, 96), Image.LANCZOS).save(nodpi / "ic_notification.png")
    print("ok", nbox)


if __name__ == "__main__":
    main()
