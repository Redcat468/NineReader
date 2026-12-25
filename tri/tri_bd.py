"""
Tri automatique de BD.

Pour chaque fichier déposé dans <bibliothèque>\\_INBOX (ou, avec --bibliotheque, pour chaque BD déjà rangée) :
  1. extrait les pages (CBZ/ZIP, CBR/RAR, CB7/7Z, PDF, dossier d'images) ;
  2. demande à Claude d'identifier l'album (prompt_identification.md) ;
  3. reconstruit un CBZ propre avec un ComicInfo.xml (pages copiées telles quelles, sans recompression) ;
  4. le range dans <bibliothèque>\\<Série>\\<Série> - T01 - Titre.cbz ;
  5. déplace l'original dans <bibliothèque>\\_ORIGINAUX\\<date>\\ (rien n'est supprimé).
Les cas douteux partent dans <bibliothèque>\\_A_VERIFIER avec un rapport.

Usage :
  python tri_bd.py                      trie l'inbox
  python tri_bd.py --simulation         identifie et affiche ce qui serait fait, sans rien déplacer
  python tri_bd.py --bibliotheque       retraite la collection déjà rangée
  python tri_bd.py --limite 3           ne traite que 3 fichiers
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid as uuidlib
import time
import unicodedata
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

# --------------------------------------------------------------------------- configuration
ICI = Path(__file__).resolve().parent
BASE = ICI.parent                                   # dossier du projet (C:\DEV\NineReader)
DATA = Path(os.environ.get("NINEREADER_DATA", BASE / "data"))
_CFG_FICHIER = Path(os.environ.get("NINEREADER_CONFIG", BASE / "config.json"))
_CFG = json.loads(_CFG_FICHIER.read_text(encoding="utf-8")) if _CFG_FICHIER.exists() else {}
RACINE = Path(_CFG.get("bibliotheque") or Path.home() / "Comics")   # même règle que server/config.py
INBOX = RACINE / "_INBOX"
A_VERIFIER = RACINE / "_A_VERIFIER"
ORIGINAUX = RACINE / "_ORIGINAUX"
TRAVAIL = Path(tempfile.gettempdir()) / "tri_bd"   # dossier temporaire sur le SSD (D: est un disque USB lent), vidé après chaque fichier
DOSSIERS_SYSTEME = {"_INBOX", "_A_VERIFIER", "_ORIGINAUX", "_TRAVAIL"}

PROMPT = ICI / "prompt_identification.md"
LOGS = DATA / "logs"
VERROU = DATA / "tri.lock"
REGISTRE_CBR = DATA / "cbr_traites.txt"   # CBR déjà rangés (on ne peut pas y écrire de ComicInfo)


def _trouver_7z() -> str:
    """7-Zip : celui livré avec l'installeur (tools\\7z.exe), sinon celui installé, sinon le PATH."""
    for candidat in (BASE / "tools" / "7z.exe", Path(r"C:\Program Files\7-Zip\7z.exe")):
        if candidat.exists():
            return str(candidat)
    return shutil.which("7z") or r"C:\Program Files\7-Zip\7z.exe"


SEVENZIP = _trouver_7z()
CLAUDE = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
MODELE = "sonnet"
CONFIANCE_MIN = 0.6

SANS_FENETRE = 0x08000000 if os.name == "nt" else 0   # pas de fenêtre console quand lancé en tâche de fond

EXT_ARCHIVES = {".cbz", ".zip", ".cbr", ".rar", ".cb7", ".7z"}
EXT_PDF = {".pdf"}
EXT_IMAGES = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".avif", ".jxl", ".tif", ".tiff"}
EXT_SUPPORTEES = EXT_ARCHIVES | EXT_PDF
EXT_GARDEES: set[str] = set()   # formats à ranger tels quels sans conversion (vide : tout est converti en CBZ, sans perte)

SCHEMA = {
    "type": "object",
    "properties": {
        "serie": {"type": "string"},
        "type": {"type": "string", "enum": ["album", "one-shot", "integrale", "hors-serie", "numero", "recueil"]},
        "tome": {"type": ["number", "null"]},
        "tome_fin": {"type": ["number", "null"]},
        "titre": {"type": "string"},
        "annee": {"type": ["integer", "null"]},
        "editeur": {"type": "string"},
        "scenaristes": {"type": "array", "items": {"type": "string"}},
        "dessinateurs": {"type": "array", "items": {"type": "string"}},
        "coloristes": {"type": "array", "items": {"type": "string"}},
        "genres": {"type": "array", "items": {"type": "string"}},
        "resume": {"type": "string"},
        "langue": {"type": "string"},
        "sens_lecture": {"type": "string", "enum": ["gauche_droite", "droite_gauche"]},
        "source_url": {"type": "string"},
        "confiance": {"type": "number"},
        "remarque": {"type": "string"},
    },
    "required": ["serie", "type", "tome", "tome_fin", "titre", "annee", "editeur", "scenaristes",
                 "dessinateurs", "coloristes", "genres", "resume", "langue", "sens_lecture",
                 "source_url", "confiance", "remarque"],
}


# --------------------------------------------------------------------------- journal
class Journal:
    def __init__(self):
        LOGS.mkdir(parents=True, exist_ok=True)
        self.fichier = LOGS / f"tri-{dt.date.today():%Y-%m}.log"

    def __call__(self, msg: str):
        ligne = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S}  {msg}"
        try:
            print(ligne, flush=True)
        except UnicodeEncodeError:
            print(ligne.encode("ascii", "replace").decode(), flush=True)
        with open(self.fichier, "a", encoding="utf-8") as f:
            f.write(ligne + "\n")


log = Journal()


# --------------------------------------------------------------------------- utilitaires
def tri_naturel(chemin: str):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", chemin)]


def nom_propre(texte: str) -> str:
    """Rend un texte utilisable comme nom de fichier/dossier Windows."""
    texte = unicodedata.normalize("NFC", texte or "")
    texte = texte.replace(":", " -").replace("/", "-").replace("\\", "-").replace("?", "")
    texte = re.sub(r'[<>"|*\x00-\x1f]', "", texte)
    texte = re.sub(r"\s+", " ", texte).strip().rstrip(". ")
    return texte[:150]


def num(n) -> str:
    """1 -> '01', 1.5 -> '01.5', 0 -> '00'."""
    if n is None:
        return ""
    if float(n).is_integer():
        return f"{int(n):02d}"
    entier, dec = str(float(n)).split(".")
    return f"{int(entier):02d}.{dec}"


def nom_fichier(m: dict) -> str:
    serie, titre, t = m["serie"], (m["titre"] or "").strip(), m["type"]
    titre_utile = titre and titre.lower() != serie.lower()
    if t == "one-shot":
        base = titre or serie
    elif t == "integrale":
        base = f"{serie} - Intégrale"
        if m["tome"] is not None and m["tome_fin"] is not None and m["tome_fin"] != m["tome"]:
            base += f" T{num(m['tome'])} à T{num(m['tome_fin'])}"
        elif m["tome"] is not None:
            base += f" T{num(m['tome'])}"
        if titre_utile:
            base += f" - {titre}"
    elif t == "hors-serie":
        base = f"{serie} - HS{num(m['tome'])}" if m["tome"] is not None else f"{serie} - Hors-série"
        if titre_utile:
            base += f" - {titre}"
    elif t == "numero":
        base = f"{serie} - n°{num(m['tome'])}" if m["tome"] is not None else serie
        if titre_utile:
            base += f" - {titre}"
    elif t == "album" and m["tome"] is not None:
        base = f"{serie} - T{num(m['tome'])}"
        if titre_utile:
            base += f" - {titre}"
    else:  # recueil, ou album sans numéro
        base = f"{serie} - {titre}" if titre_utile else serie
    return nom_propre(base) + ".cbz"


def deplacer(src: Path, dossier: Path) -> Path:
    dossier.mkdir(parents=True, exist_ok=True)
    cible = dossier / src.name
    i = 2
    while cible.exists():
        cible = dossier / f"{src.stem} ({i}){src.suffix}"
        i += 1
    shutil.move(str(src), str(cible))
    return cible


# --------------------------------------------------------------------------- extraction
def extraire(src: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        for f in src.rglob("*"):
            if f.is_file():
                cible = dest / f.relative_to(src)
                cible.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, cible)
    elif src.suffix.lower() in EXT_PDF:
        extraire_pdf(src, dest)
    else:
        # 7-Zip reconnaît le vrai format (beaucoup de .cbr sont en fait des zip et inversement)
        r = subprocess.run([SEVENZIP, "x", "-y", "-p", f"-o{dest}", str(src)],
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace",
                           creationflags=SANS_FENETRE)
        if r.returncode not in (0, 1):
            raise RuntimeError(f"7-Zip n'a pas pu ouvrir l'archive : {r.stderr.strip()[:300]}")


def extraire_pdf(src: Path, dest: Path) -> None:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)   # PDF mal formés : avertissements sans conséquence
    doc = pymupdf.open(src)
    for i, page in enumerate(doc, 1):
        nom = dest / f"{i:04d}"
        images = page.get_images(full=True)
        # Page = une seule image pleine page : on récupère l'image d'origine, sans recompression
        if len(images) == 1:
            try:
                xref = images[0][0]
                rect = page.get_image_bbox(images[0])
                if rect.width * rect.height >= 0.85 * page.rect.width * page.rect.height:
                    info = doc.extract_image(xref)
                    if info and info.get("ext") in ("jpeg", "jpg", "png") and info.get("smask", 0) == 0:
                        ext = "jpg" if info["ext"] in ("jpeg", "jpg") else "png"
                        nom.with_suffix("." + ext).write_bytes(info["image"])
                        continue
            except Exception:
                pass
        # Sinon on rend la page (hauteur ~2400 px)
        zoom = max(1.0, 2400 / max(page.rect.height, 1))
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        nom.with_suffix(".jpg").write_bytes(pix.tobytes("jpeg", jpg_quality=90))
    doc.close()


def lister_contenu(dossier: Path):
    images, archives, comicinfo = [], [], None
    for f in dossier.rglob("*"):
        if not f.is_file():
            continue
        rel = f.relative_to(dossier).as_posix()
        if "__MACOSX" in rel or f.name.startswith("._") or f.name.lower() in ("thumbs.db", "desktop.ini"):
            continue
        ext = f.suffix.lower()
        if ext in EXT_IMAGES:
            images.append(f)
        elif ext in EXT_SUPPORTEES:
            archives.append(f)
        elif f.name.lower() == "comicinfo.xml":
            comicinfo = f
    images.sort(key=lambda p: tri_naturel(p.relative_to(dossier).as_posix()))
    return images, archives, comicinfo


def faire_couverture(image: Path, dest: Path) -> Path | None:
    try:
        from PIL import Image
        with Image.open(image) as im:
            im = im.convert("RGB")
            im.thumbnail((1000, 1400))
            im.save(dest, "JPEG", quality=85)
        return dest
    except Exception:
        return None


# --------------------------------------------------------------------------- identification par Claude
class ClaudeIndisponible(Exception):
    """Claude ne répond pas (déconnecté, quota de l'abonnement atteint, réseau coupé…) : on suspend tout le tri
    au lieu d'envoyer chaque fichier dans « À vérifier ». Les fichiers restent dans l'inbox."""


# messages de Claude qui signalent un problème global (et pas un album difficile à identifier)
SIGNES_INDISPONIBLE = ("login", "log in", "logged", "authenticat", "unauthorized", "oauth", "token",
                       "usage limit", "limit reached", "rate limit", "rate_limit", "quota", "credit",
                       "overloaded", "529", "api error: 5", "internal server error", "service unavailable",
                       "network", "econn", "enotfound", "etimedout", "socket", "fetch failed", "connection")
_delais_depasses = 0


def _indisponible(texte: str) -> bool:
    t = (texte or "").lower()
    return any(m in t for m in SIGNES_INDISPONIBLE)


def identifier(src: Path, images: list[Path], dossier_ext: Path, comicinfo: Path | None,
               couverture: Path | None) -> dict:
    series = sorted(d.name for d in RACINE.iterdir() if d.is_dir() and d.name not in DOSSIERS_SYSTEME)
    extrait = [p.relative_to(dossier_ext).as_posix() for p in images[:12]]
    origine = src.parent.name if src.parent not in (INBOX, RACINE) else ""
    infos = {
        "nom_du_fichier": src.name,
        "dossier_d_origine": origine,
        "taille_mo": round((sum(f.stat().st_size for f in src.rglob("*") if f.is_file()) if src.is_dir()
                            else src.stat().st_size) / 1e6, 1),
        "nombre_de_pages": len(images),
        "extrait_fichiers_internes": extrait,
        "comicinfo_existant": comicinfo.read_text(encoding="utf-8", errors="replace")[:3000] if comicinfo else "",
        "series_deja_dans_la_bibliotheque": series,
        "image_de_couverture": str(couverture) if couverture else "",
    }
    if INDICE:
        infos["indice_de_l_utilisateur"] = INDICE
    message = ("Identifie cette BD et renvoie ses métadonnées."
               + ("\nL'utilisateur a donné une indication (prioritaire sur le nom du fichier) : " + INDICE if INDICE else "")
               + "\n\n"
               + json.dumps(infos, ensure_ascii=False, indent=2))
    cmd = [CLAUDE, "-p", "--model", MODELE,
           "--system-prompt-file", str(PROMPT),
           "--tools", "WebSearch,WebFetch,Read", "--allowedTools", "WebSearch,WebFetch,Read",
           "--strict-mcp-config", "--disable-slash-commands", "--setting-sources", "",
           "--no-session-persistence", "--output-format", "json",
           "--json-schema", json.dumps(SCHEMA)]
    if couverture:
        cmd += ["--add-dir", str(couverture.parent)]
    # Toujours passer par l'abonnement Claude (connexion claude.ai), jamais par une clé API payante
    env = {k: v for k, v in os.environ.items()
           if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX",
                        "CLAUDE_CODE_USE_FOUNDRY")}
    global _delais_depasses
    try:
        r = subprocess.run(cmd, input=message, capture_output=True, text=True, encoding="utf-8", env=env,
                           creationflags=SANS_FENETRE, errors="replace", timeout=600,
                           cwd=str(couverture.parent if couverture else ICI))
    except FileNotFoundError:
        raise ClaudeIndisponible(f"Claude Code introuvable ({CLAUDE})")
    except subprocess.TimeoutExpired:
        _delais_depasses += 1
        if _delais_depasses >= 2:   # deux fois de suite sans réponse : problème global
            raise ClaudeIndisponible("aucune réponse depuis 10 minutes, deux fois de suite")
        raise RuntimeError("pas de réponse de Claude en 10 minutes")
    _delais_depasses = 0
    try:
        sortie = json.loads(r.stdout)
    except json.JSONDecodeError:
        brut = (r.stdout or r.stderr or "").strip()
        if r.returncode != 0 or _indisponible(brut) or not brut:
            raise ClaudeIndisponible(brut[:300] or f"code de sortie {r.returncode}")
        raise RuntimeError(f"Réponse illisible de Claude : {brut[:300]}")
    if sortie.get("is_error") and _indisponible(str(sortie.get("result"))):
        raise ClaudeIndisponible(str(sortie.get("result"))[:300])
    if sortie.get("is_error") or not sortie.get("structured_output"):
        raise RuntimeError(f"Claude n'a pas pu identifier : {str(sortie.get('result'))[:300]}")
    if sortie.get("permission_denials"):
        log(f"  (outils refusés : {[d.get('tool_name') for d in sortie['permission_denials']]})")
    m = sortie["structured_output"]
    m["_cout_usd"] = round(sortie.get("total_cost_usd") or 0, 4)
    m["serie"] = nom_propre(m["serie"])
    return m


# --------------------------------------------------------------------------- ComicInfo + CBZ
def comicinfo_xml(m: dict, pages: int) -> str:
    champs = {
        "Title": m["titre"] or (m["serie"] if m["type"] == "one-shot" else ""),
        "Series": m["serie"],
        "Number": "" if m["tome"] is None else (str(int(m["tome"])) if float(m["tome"]).is_integer() else str(m["tome"])),
        "Summary": m["resume"],
        "Notes": f"Trié automatiquement le {dt.date.today():%d/%m/%Y}. {m['remarque']}".strip(),
        "Year": "" if not m["annee"] else str(m["annee"]),
        "Writer": ", ".join(m["scenaristes"]),
        "Penciller": ", ".join(m["dessinateurs"]),
        "Colorist": ", ".join(m["coloristes"]),
        "Publisher": m["editeur"],
        "Genre": ", ".join(m["genres"]),
        "Web": m["source_url"],
        "PageCount": str(pages),
        "LanguageISO": m["langue"],
        "Format": {"integrale": "Intégrale", "one-shot": "One-Shot", "hors-serie": "Hors-série"}.get(m["type"], ""),
        "Manga": "YesAndRightToLeft" if m["sens_lecture"] == "droite_gauche" else "No",
    }
    lignes = ['<?xml version="1.0" encoding="utf-8"?>',
              '<ComicInfo xmlns:xsd="http://www.w3.org/2001/XMLSchema" '
              'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">']
    lignes += [f"  <{k}>{escape(v)}</{k}>" for k, v in champs.items() if v]
    lignes.append("</ComicInfo>")
    return "\n".join(lignes)


def construire_cbz(images: list[Path], m: dict, dest: Path) -> None:
    largeur = max(3, len(str(len(images))))
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_STORED) as z:
        for i, img in enumerate(images, 1):
            ext = img.suffix.lower().replace(".jpeg", ".jpg")
            z.write(img, f"{i:0{largeur}d}{ext}")
        z.writestr("ComicInfo.xml", comicinfo_xml(m, len(images)), compress_type=zipfile.ZIP_DEFLATED)
        z.comment = b"ninereader:uuid=" + str(uuidlib.uuid4()).encode("ascii")   # identité permanente
    with zipfile.ZipFile(dest) as z:  # vérification
        if z.testzip() is not None or len(z.namelist()) != len(images) + 1:
            raise RuntimeError("Le CBZ produit est invalide")


# --------------------------------------------------------------------------- chevauchements intégrale / tomes
def contenu_serie(dossier: Path, serie: str):
    """Retourne {nom_fichier: (debut, fin)} pour les tomes et intégrales nommés par ce script."""
    s = re.escape(serie)
    re_tome = re.compile(rf"^{s} - T(\d+(?:\.\d+)?)(?: - .*)?\.cb[zr]$", re.I)
    re_integ = re.compile(rf"^{s} - Intégrale T(\d+(?:\.\d+)?) à T(\d+(?:\.\d+)?)(?: - .*)?\.cb[zr]$", re.I)
    plages = {}
    for f in dossier.iterdir():
        if (mt := re_integ.match(f.name)):
            plages[f.name] = (float(mt.group(1)), float(mt.group(2)))
        elif (mt := re_tome.match(f.name)):
            plages[f.name] = (float(mt.group(1)), float(mt.group(1)))
    return plages


def signaler_chevauchements(cible: Path, serie: str) -> None:
    plages = contenu_serie(cible.parent, serie)
    if cible.name not in plages:
        return
    a, b = plages[cible.name]
    autres = sorted((n for n, (c, d) in plages.items() if n != cible.name and c <= b and a <= d),
                    key=tri_naturel)
    if not autres:
        return
    msg = (f"{serie} : « {cible.name} » recouvre {len(autres)} fichier(s) déjà présent(s) : "
           + " ; ".join(autres) + ". Les deux sont gardés : supprimer ce qui n'est pas utile.")
    log(f"  !! chevauchement : {msg}")
    with open(A_VERIFIER / "CHEVAUCHEMENTS.A_LIRE.txt", "a", encoding="utf-8") as f:
        f.write(f"[{dt.date.today():%d/%m/%Y}] {msg}\n")


# --------------------------------------------------------------------------- traitement d'un élément
SIMULATION = False
META_IMPOSEE: dict | None = None
PROPOSER = False
INDICE = ""


def mettre_de_cote(src: Path, raison: str, m: dict | None = None, sous_dossier: str = "") -> None:
    if SIMULATION:
        log(f"  -> serait mis À VÉRIFIER : {raison}")
        return
    dossier = A_VERIFIER / sous_dossier if sous_dossier else A_VERIFIER
    cible = deplacer(src, dossier)
    rapport = cible.with_name(cible.name + ".A_LIRE.txt")
    texte = f"Fichier : {cible.name}\nRaison : {raison}\n"
    if m:
        texte += f"\nProposition de Claude (nom : {nom_fichier(m)}) :\n" + json.dumps(m, ensure_ascii=False, indent=2)
    texte += ("\n\nQue faire : renommer le fichier plus clairement (ex. « Série - T01 - Titre.cbz ») "
              "puis le remettre dans _INBOX, ou le ranger à la main.\n")
    rapport.write_text(texte, encoding="utf-8")
    cible.with_name(cible.name + ".A_LIRE.json").write_text(json.dumps(
        {"raison": raison, "proposition": {k: v for k, v in (m or {}).items() if not k.startswith("_")} or None},
        ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"  -> À VÉRIFIER : {raison}")


def traiter(src: Path, simulation: bool, stats: dict) -> None:
    log(f"• {src.relative_to(RACINE)}")
    travail = Path(tempfile.mkdtemp(dir=TRAVAIL))
    try:
        ext_dir = travail / "pages"
        try:
            extraire(src, ext_dir)
        except Exception as e:
            stats["a_verifier"] += 1
            mettre_de_cote(src, f"extraction impossible ({e})")
            return
        images, archives, comicinfo = lister_contenu(ext_dir)

        # Archive qui contient d'autres archives (pack de tomes) : on les sort dans l'inbox
        if not images and archives:
            log(f"  pack de {len(archives)} fichiers : déballé dans l'inbox")
            if not simulation:
                dossier = INBOX / nom_propre(src.stem if src.is_file() else src.name)
                for a in archives:
                    deplacer(a, dossier)
                if src.is_file():
                    deplacer(src, ORIGINAUX / f"{dt.date.today():%Y-%m-%d}")
                stats["packs"] += 1
            return
        if len(images) < 3:
            stats["a_verifier"] += 1
            mettre_de_cote(src, f"seulement {len(images)} image(s) trouvée(s), ce n'est pas une BD lisible")
            return

        couverture = faire_couverture(images[0], travail / "couverture.jpg")
        try:
            m = dict(META_IMPOSEE, confiance=1.0) if META_IMPOSEE else identifier(src, images, ext_dir, comicinfo, couverture)
        except ClaudeIndisponible:
            raise   # le fichier reste dans l'inbox, le tri s'arrête
        except Exception as e:
            stats["a_verifier"] += 1
            mettre_de_cote(src, f"identification impossible ({e})")
            return
        stats["cout"] += m.get("_cout_usd", 0)
        if PROPOSER:
            print("PROPOSITION " + json.dumps({k: v for k, v in m.items() if not k.startswith("_")}, ensure_ascii=False), flush=True)
            log(f"  -> proposition : {nom_fichier(m)}  (confiance {m['confiance']:.2f})")
            stats["ok"] += 1
            return
        nom = nom_fichier(m)
        # CBR : gardé tel quel (pas de conversion), seulement renommé et rangé
        garder_cbr = src.is_file() and src.suffix.lower() in EXT_GARDEES
        if garder_cbr:
            nom = nom[:-4] + ".cbr"
        dossier_serie = RACINE / m["serie"]
        log(f"  -> {m['serie']}\\{nom}  (confiance {m['confiance']:.2f}, {len(images)} p.)"
            + (f"  [{m['remarque']}]" if m["remarque"] else ""))

        if m["confiance"] < CONFIANCE_MIN:
            stats["a_verifier"] += 1
            mettre_de_cote(src, f"identification incertaine (confiance {m['confiance']:.2f})", m)
            return
        if simulation:
            stats["ok"] += 1
            return

        cible = dossier_serie / nom
        existants = [c for c in (cible.with_suffix(".cbz"), cible.with_suffix(".cbr"))
                     if c.exists() and c.resolve() != src.resolve()]
        if existants:
            stats["a_verifier"] += 1
            mettre_de_cote(src, f"doublon probable : « {m['serie']}\\{existants[0].name} » existe déjà", m, "doublons")
            return

        if garder_cbr:
            dossier_serie.mkdir(parents=True, exist_ok=True)
            if cible.resolve() != src.resolve():
                shutil.move(str(src), str(cible))
            with open(REGISTRE_CBR, "a", encoding="utf-8") as f:
                f.write(str(cible) + "\n")
            stats["ok"] += 1
            signaler_chevauchements(cible, m["serie"])
            return

        cbz_tmp = travail / nom
        construire_cbz(images, m, cbz_tmp)
        # l'original part aux archives AVANT de poser le nouveau fichier (il peut avoir le même chemin)
        deplacer(src, ORIGINAUX / f"{dt.date.today():%Y-%m-%d}")
        dossier_serie.mkdir(parents=True, exist_ok=True)
        shutil.move(str(cbz_tmp), str(cible))
        stats["ok"] += 1
        signaler_chevauchements(cible, m["serie"])
    finally:
        shutil.rmtree(travail, ignore_errors=True)


# --------------------------------------------------------------------------- recherche des éléments
def elements_inbox() -> list[Path]:
    trouves = []

    def parcourir(dossier: Path):
        contenu = list(dossier.iterdir())
        images = [f for f in contenu if f.is_file() and f.suffix.lower() in EXT_IMAGES]
        if dossier != INBOX and len(images) >= 3:   # dossier d'images = un album
            trouves.append(dossier)
            return
        for f in sorted(contenu, key=lambda p: tri_naturel(p.name)):
            if f.is_dir():
                parcourir(f)
            elif f.suffix.lower() in EXT_SUPPORTEES:
                trouves.append(f)

    parcourir(INBOX)
    return trouves


def elements_bibliotheque() -> list[Path]:
    trouves = []
    for d in sorted(RACINE.iterdir(), key=lambda p: tri_naturel(p.name)):
        if d.is_dir() and d.name not in DOSSIERS_SYSTEME:
            trouves += sorted((f for f in d.rglob("*") if f.is_file() and f.suffix.lower() in EXT_SUPPORTEES),
                              key=lambda p: tri_naturel(str(p)))
    return trouves


def deja_propre(f: Path) -> bool:
    """Fichier déjà traité par ce script : inutile de le retraiter."""
    if f.suffix.lower() == ".cbr":
        return REGISTRE_CBR.exists() and str(f) in REGISTRE_CBR.read_text(encoding="utf-8").splitlines()
    if f.suffix.lower() != ".cbz":
        return False
    try:
        with zipfile.ZipFile(f) as z:
            return "Trié automatiquement" in z.read("ComicInfo.xml").decode("utf-8", "replace")
    except Exception:
        return False


def nettoyer_dossiers_vides(base: Path) -> None:
    for d in sorted((p for p in base.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
        if d.name in DOSSIERS_SYSTEME:
            continue
        try:
            d.rmdir()  # ne supprime que si vide
        except OSError:
            pass


def processus_actif(pid: str) -> bool:
    """Vrai si le tri qui a posé le verrou tourne encore (verrou orphelin sinon)."""
    import ctypes
    try:
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
    except (ValueError, OSError):
        return False
    if not h:
        return False
    code = ctypes.c_ulong()
    ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(h)
    return code.value == 259  # STILL_ACTIVE


# --------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Tri automatique de BD")
    ap.add_argument("--simulation", action="store_true", help="identifie sans rien déplacer")
    ap.add_argument("--bibliotheque", action="store_true", help="retraite la collection déjà rangée")
    ap.add_argument("--limite", type=int, default=0, help="nombre max de fichiers à traiter")
    ap.add_argument("--fichier", action="append", default=[], help="traite seulement ce(s) fichier(s)")
    ap.add_argument("--meta-json", help="métadonnées imposées (JSON au format du schéma) : pas d'appel à Claude")
    ap.add_argument("--proposer", action="store_true", help="identifie et affiche la proposition (JSON) sans rien déplacer")
    ap.add_argument("--indice", default="", help="indication donnée à Claude pour l'identification")
    args = ap.parse_args()
    global SIMULATION, META_IMPOSEE, INDICE, PROPOSER
    PROPOSER = args.proposer
    SIMULATION = args.simulation or args.proposer
    INDICE = args.indice.strip()
    if args.meta_json:
        META_IMPOSEE = json.loads(Path(args.meta_json).read_text(encoding="utf-8"))
        META_IMPOSEE.setdefault("remarque", "")
        META_IMPOSEE["serie"] = nom_propre(META_IMPOSEE["serie"])

    for d in (INBOX, A_VERIFIER, ORIGINAUX, TRAVAIL):
        d.mkdir(parents=True, exist_ok=True)

    # un seul tri à la fois (tâche planifiée + double-clic)
    if VERROU.exists() and processus_actif(VERROU.read_text().strip()):
        print("Un tri est déjà en cours, on attend qu'il se termine.")
        return
    VERROU.write_text(str(os.getpid()))
    stats = {"ok": 0, "a_verifier": 0, "packs": 0, "cout": 0.0}
    try:
        suspendu = None
        try:
            deja_vus: set[Path] = set()
            while True:
                if args.fichier:
                    elements = [Path(f) for f in args.fichier]
                elif args.bibliotheque:
                    elements = [f for f in elements_bibliotheque() if not deja_propre(f)]
                else:
                    elements = elements_inbox()
                elements = [e for e in elements if e not in deja_vus]
                if not elements:
                    break
                for e in elements:
                    if args.limite and len(deja_vus) >= args.limite:
                        break
                    deja_vus.add(e)
                    VERROU.touch()
                    try:
                        traiter(e, args.simulation, stats)
                    except ClaudeIndisponible:
                        raise
                    except Exception as ex:  # on ne bloque jamais tout le tri pour un fichier
                        stats["a_verifier"] += 1
                        log(f"  !! erreur inattendue : {ex}")
                        if e.exists():
                            mettre_de_cote(e, f"erreur inattendue ({ex})")
                if args.simulation or args.fichier or args.bibliotheque or (args.limite and len(deja_vus) >= args.limite):
                    break  # l'inbox est rebouclée seulement pour traiter les packs déballés
        except ClaudeIndisponible as ex:
            suspendu = str(ex)
            restants = len(elements_inbox()) if not args.fichier else len([f for f in args.fichier if Path(f).exists()])
            log(f"!! Claude indisponible : {suspendu}")
            log(f"Tri suspendu : {restants} fichier(s) laissé(s) dans l'inbox, rien n'a été mis de côté. "
                "Vérifier la connexion de Claude Code (commande « claude », puis /login) et relancer l'analyse.")
        if not args.simulation:
            nettoyer_dossiers_vides(INBOX)
            if args.bibliotheque:
                for d in RACINE.iterdir():
                    if d.is_dir() and d.name not in DOSSIERS_SYSTEME:
                        nettoyer_dossiers_vides(d)
                        try:
                            d.rmdir()
                        except OSError:
                            pass
        if suspendu:
            print("Tri suspendu : Claude indisponible.")
            sys.exit(3)
        if stats["ok"] or stats["a_verifier"] or stats["packs"]:
            log(f"Terminé : {stats['ok']} rangé(s), {stats['a_verifier']} à vérifier, "
                f"{stats['packs']} pack(s) déballé(s)")
        else:
            print("Rien à trier.")
    finally:
        VERROU.unlink(missing_ok=True)
        shutil.rmtree(TRAVAIL, ignore_errors=True)


if __name__ == "__main__":
    main()
