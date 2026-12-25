"""(Nommé test_suite_… pour passer après test_media, qui suppose la bibliothèque intacte.)

Module d'amélioration : remplacement de l'album, original conservé, retrait, purge.

Le vrai module (GPU) n'est pas lancé : on simule son API HTTP, qui « améliore » en remplaçant
chaque planche par une image reconnaissable.
"""
import io
import json
import time
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from server import amelioration, media
from server.app import app  # noqa: F401
from outils import client_admin
from server.config import BIBLIO

from test_media import attendre


def _marque(couleur) -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (40, 60), couleur).save(b, "JPEG")
    return b.getvalue()


class FauxModule:
    """Imite enhance/service.py : /enhance réécrit le CBZ, /jobs répond « fini »."""

    def __init__(self):
        self.sources: list[str] = []

    def __call__(self, methode, chemin, corps=None, timeout=5):
        if chemin == "/enhance":
            self.sources.append(corps["src"])
            with zipfile.ZipFile(corps["src"]) as zin, zipfile.ZipFile(corps["dest"], "w") as zout:
                pages = set(media.pages_archive(zin))
                for i in zin.infolist():
                    zout.writestr(i, _marque("red") if i.filename in pages else zin.read(i.filename))
                zout.comment = zin.comment
            self.n = len(pages)
            return {"id": 1}
        if chemin.startswith("/jobs/1"):
            return {"status": "done", "phase": "planche", "done": self.n, "total": self.n, "improved": self.n, "error": ""}
        if chemin == "/preview":
            d = Path(corps["out_dir"]); d.mkdir(parents=True, exist_ok=True)
            for n in corps["pages"]:
                for k in ("original", "janai", "esrgan", "thumb"):
                    (d / f"{n}_{k}.jpg").write_bytes(_marque("blue"))
            self.apercu = [{"n": n, "width": 40, "height": 60, "source": [20, 30], "skipped": False, "seconds": 1.0,
                            "mp": 0.0006, "bytes": 3000} for n in corps["pages"]]
            return {"id": 2}
        if chemin.startswith("/jobs/2"):
            return {"status": "done", "phase": "planche", "done": len(self.apercu), "total": len(self.apercu),
                    "error": "", "results": self.apercu, "pages_album": 3, "models_loaded": True}
        raise AssertionError(chemin)


def _premiere_page(p: Path) -> tuple:
    with zipfile.ZipFile(p) as z:
        return Image.open(io.BytesIO(z.read(media.pages_archive(z)[0]))).convert("RGB").getpixel((5, 5))


def pret(c):
    for _ in range(200):
        if c.get("/api/library/status").json()["last"]:
            break
        time.sleep(0.3)
    attendre(c)


def _attendre_tout(c, t=60):
    fin = time.time() + t
    while time.time() < fin:
        if not any(j["status"] in ("pending", "running") for j in c.get("/api/jobs").json()["jobs"]):
            return
        time.sleep(0.2)
    raise TimeoutError


def test_ameliorer_puis_retirer(monkeypatch):
    faux = FauxModule()
    monkeypatch.setattr(amelioration, "_http", faux)
    monkeypatch.setattr(amelioration, "installe", lambda: True)
    monkeypatch.setattr(amelioration, "demarrer", lambda: {"ok": True})
    with client_admin() as c:
        pret(c)
        s = next(s for s in c.get("/api/series").json() if s["name"] == "Blast")
        b = c.get(f"/api/series/{s['id']}").json()["books"][0]
        u = b["id"]
        c.put(f"/api/books/{u}/progress", json={"page": 1})
        chemin = BIBLIO / b["path"]
        avant = _premiere_page(chemin)
        taille_avant = chemin.stat().st_size

        # aperçu : quatre images par planche, servies par le serveur
        e = c.post(f"/api/books/{u}/enhance/preview", json={"pages": [1, 2]}).json()
        assert e["status"] in ("running", "done")
        for _ in range(100):
            e = c.get(f"/api/books/{u}/enhance/preview").json()
            if e["status"] != "running":
                break
            assert e["eta"] is not None and 0 <= e["progress"] < 1
            time.sleep(0.1)
        assert e["status"] == "done", e
        a = e["result"]
        assert [p["n"] for p in a["pages"]] == [1, 2] and a["estimate"] > 0 and not a["all_hd"]
        assert c.get(a["pages"][0]["images"]["janai"].split("?")[0]).status_code == 200
        assert c.get(a["pages"][0]["images"]["thumb"].split("?")[0]).status_code == 200

        # amélioration : même UUID, original rangé à part, progression conservée
        assert c.post(f"/api/books/{u}/enhance", json={"force": 0.5}).status_code == 200
        _attendre_tout(c)
        d = c.get(f"/api/books/{u}").json()
        assert d["enhanced"]["force"] == 0.5 and d["progress"]["page"] == 1
        assert media.lire_uuid(BIBLIO / d["path"]) == u
        assert _premiere_page(BIBLIO / d["path"])[0] > 200                    # planche « améliorée » (rouge)
        orig = BIBLIO / "_AMELIORATIONS" / f"{u}.cbz"
        assert orig.exists() and _premiere_page(orig) == avant
        assert "Blast" in zipfile.ZipFile(BIBLIO / d["path"]).read("ComicInfo.xml").decode()
        assert c.get("/api/history").json()[0]["action"] in ("amélioration", "métadonnées écrites")

        # une 2e amélioration repart de l'original, jamais de la version déjà améliorée
        c.post(f"/api/books/{u}/enhance", json={"force": 0.9})
        _attendre_tout(c)
        assert faux.sources[-1] == str(orig)
        assert c.get(f"/api/books/{u}").json()["enhanced"]["force"] == 0.9

        # retrait : l'original revient à sa place
        assert c.post(f"/api/books/{u}/enhance/remove").status_code == 200
        attendre(c)
        d = c.get(f"/api/books/{u}").json()
        assert d["enhanced"] is None and not orig.exists()
        assert _premiere_page(BIBLIO / d["path"]) == avant
        assert media.lire_uuid(BIBLIO / d["path"]) == u
        assert abs((BIBLIO / d["path"]).stat().st_size - taille_avant) < 2048
        assert d["progress"]["page"] == 1

        # retirer sans original : erreur propre
        r = c.post(f"/api/books/{u}/enhance/remove").json()
        attendre(c)
        assert next(j for j in c.get("/api/jobs").json()["jobs"] if j["id"] == r["job"]["id"])["status"] == "error"


def test_purge_supprime_l_original(monkeypatch):
    faux = FauxModule()
    monkeypatch.setattr(amelioration, "_http", faux)
    monkeypatch.setattr(amelioration, "installe", lambda: True)
    monkeypatch.setattr(amelioration, "demarrer", lambda: {"ok": True})
    with client_admin() as c:
        pret(c)
        s = next(s for s in c.get("/api/series").json() if s["name"] == "Blast")
        u = c.get(f"/api/series/{s['id']}").json()["books"][-1]["id"]
        c.post(f"/api/books/{u}/enhance", json={"force": 0.66})
        _attendre_tout(c)
        orig = BIBLIO / "_AMELIORATIONS" / f"{u}.cbz"
        assert orig.exists()
        c.post(f"/api/books/{u}/trash"); attendre(c)
        assert orig.exists()                                   # corbeille : restaurable, on garde l'original
        c.delete(f"/api/books/{u}"); attendre(c)
        assert not orig.exists()


def test_module_absent(monkeypatch):
    monkeypatch.setattr(amelioration, "installe", lambda: False)
    with client_admin() as c:
        pret(c)
        e = c.get("/api/enhance/status").json()
        assert e["installed"] is False and e["running"] is False
        b = c.get("/api/inbox").json()["recent"][0]
        r = c.post(f"/api/books/{b['id']}/enhance", json={})
        assert r.status_code == 503 and "pas installé" in r.json()["detail"]


def test_estimateur():
    from server.jobs import Estimateur
    e = Estimateur(prior=100)
    assert round(e.restant(0.0, t=0)) == 100                  # a priori seul au départ
    e = Estimateur()
    e.noter(0.0, t=0)
    assert e.restant(0.0, t=1) is None                        # aucune mesure : pas d'invention
    for i in range(1, 21):                                    # 1 % par seconde
        e.noter(i / 100, t=i)
    r = e.restant(0.20, t=20)
    assert 70 < r < 90                                        # ≈ 80 s restantes
    # le rythme double : l'estimation suit, sans sauter brutalement
    for i in range(21, 41):
        e.noter(0.20 + (i - 20) * 0.02, t=i)
    r2 = e.restant(0.60, t=40)
    assert r2 < 40 and r2 > 15
    assert e.restant(1.0, t=41) == 0
