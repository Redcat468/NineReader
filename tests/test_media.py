"""Scénario de bout en bout sur une copie de bibliothèque (NINEREADER_CONFIG / NINEREADER_DATA)."""
import time
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from server import media
from server.app import app
from server.config import BIBLIO


def attendre(c, jid=None, t=120):
    fin = time.time() + t
    while time.time() < fin:
        r = c.get("/api/jobs").json()
        if not r["busy"]:
            return r["jobs"]
        time.sleep(0.3)
    raise TimeoutError


def comicinfo(p: Path) -> str:
    with zipfile.ZipFile(p) as z:
        return z.read("ComicInfo.xml").decode()


def test_scenario():
    with TestClient(app) as c:
        # 1. scan initial : chaque CBZ reçoit un UUID inscrit dans son commentaire
        for _ in range(200):
            st = c.get("/api/library/status").json()
            if st["last"]:
                break
            time.sleep(0.3)
        series = c.get("/api/series").json()
        assert {s["name"] for s in series} >= {"Juan Solo", "Blast"}
        juan = next(s for s in series if s["name"] == "Juan Solo")
        livre = c.get(f"/api/series/{juan['id']}").json()["books"][0]
        f = BIBLIO / livre["path"]
        assert media.lire_uuid(f) == livre["id"]

        # 2. modification -> ComicInfo réécrit + renommage canonique
        r = c.patch(f"/api/books/{livre['id']}", json={"title": "Fils de flingue (test)", "year": 1995})
        assert r.status_code == 200
        attendre(c)
        b = c.get(f"/api/books/{livre['id']}").json()
        assert b["path"].endswith("Juan Solo - T01 - Fils de flingue (test).cbz"), b["path"]
        nf = BIBLIO / b["path"]
        assert nf.exists() and not f.exists()
        assert "Fils de flingue (test)" in comicinfo(nf) and media.lire_uuid(nf) == livre["id"]

        # 3. renommage de série -> dossier + fichiers + ComicInfo
        r = c.patch(f"/api/series/{juan['id']}", json={"name": "Juan Solo Test"})
        assert r.status_code == 200
        attendre(c)
        b = c.get(f"/api/books/{livre['id']}").json()
        assert b["path"].startswith("Juan Solo Test\\Juan Solo Test - T01"), b["path"]
        assert "<Series>Juan Solo Test</Series>" in comicinfo(BIBLIO / b["path"])
        assert not (BIBLIO / "Juan Solo").exists()

        # 4. renommage vers une série existante -> conflit, puis fusion
        r = c.patch(f"/api/series/{juan['id']}", json={"name": "Blast"})
        assert r.status_code == 409
        r = c.patch(f"/api/series/{juan['id']}", json={"name": "Blast", "merge": True})
        attendre(c)
        b = c.get(f"/api/books/{livre['id']}").json()
        assert b["path"].startswith("Blast\\"), b["path"]
        assert len([s for s in c.get("/api/series").json() if s["name"].startswith("Juan")]) == 0

        # 5. synchro app : appairage + sync + progression (le plus récent gagne)
        code = c.post("/api/devices/pairing").json()["code"]
        tok = c.post("/api/v1/pair", json={"code": code, "device": "Test"}).json()["token"]
        h = {"Authorization": f"Bearer {tok}"}
        assert c.get("/api/v1/sync").status_code == 401
        s0 = c.get("/api/v1/sync?since=0", headers=h).json()
        assert any(x["uuid"] == livre["id"] for x in s0["books"])
        c.post("/api/v1/progress", headers=h, json=[{"uuid": livre["id"], "page": 5, "updated": time.time()}])
        c.post("/api/v1/progress", headers=h, json=[{"uuid": livre["id"], "page": 2, "updated": time.time() - 999}])
        assert c.get(f"/api/books/{livre['id']}").json()["progress"]["page"] == 5
        rev = s0["rev"]

        # 6. corbeille -> pierre tombale pour l'app -> restauration -> purge
        c.post(f"/api/books/{livre['id']}/trash"); attendre(c)
        assert (BIBLIO / "_CORBEILLE" / f"{livre['id']}.cbz").exists()
        s1 = c.get(f"/api/v1/sync?since={rev}", headers=h).json()
        assert any(d["uuid"] == livre["id"] for d in s1["deleted"])
        c.post(f"/api/books/{livre['id']}/restore"); attendre(c)
        b = c.get(f"/api/books/{livre['id']}").json()
        assert b["status"] == "active" and (BIBLIO / b["path"]).exists()
        s2 = c.get(f"/api/v1/sync?since={s1['rev']}", headers=h).json()
        assert any(x["uuid"] == livre["id"] for x in s2["books"])
        c.post(f"/api/books/{livre['id']}/trash"); attendre(c)
        c.delete(f"/api/books/{livre['id']}"); attendre(c)
        assert c.get(f"/api/books/{livre['id']}").status_code == 404
        assert not (BIBLIO / "_CORBEILLE" / f"{livre['id']}.cbz").exists()

        # 7. intégrité
        c.post("/api/maintenance/check"); jobs = attendre(c)
        rapport = next(j for j in jobs if j["type"] == "verification")["result"]
        assert rapport["corrompus"] == [] and rapport["sans_uuid"] == [], rapport

        # 8. un fichier déplacé « à la main » est retrouvé par son UUID (même identité)
        blast = next(s for s in c.get("/api/series").json() if s["name"] == "Blast")
        bl = c.get(f"/api/series/{blast['id']}").json()["books"][0]
        (BIBLIO / "Ailleurs").mkdir(exist_ok=True)
        (BIBLIO / bl["path"]).rename(BIBLIO / "Ailleurs" / "x.cbz")
        c.post("/api/library/scan"); attendre(c)
        b = c.get(f"/api/books/{bl['id']}").json()
        assert b["path"] == "Ailleurs\\x.cbz" and b["status"] == "active"
        c.post("/api/maintenance/fix"); attendre(c)
        b = c.get(f"/api/books/{bl['id']}").json()
        # la base fait foi : l'album reste dans sa série et retrouve son emplacement canonique
        assert b["path"] == bl["path"], b["path"]
        assert not (BIBLIO / "Ailleurs").exists()


def test_revue_avec_meta_imposee():
    import json
    import shutil
    av = BIBLIO / "_A_VERIFIER"
    av.mkdir(exist_ok=True)
    src = next((BIBLIO / "Blast").glob("*.cbz"))
    shutil.copy(src, av / "fichier mal nommé.cbz")
    (av / "fichier mal nommé.cbz.A_LIRE.json").write_text(json.dumps({"raison": "test", "proposition": None}))
    with TestClient(app) as c:
        items = c.get("/api/inbox").json()["review"]
        it = next(i for i in items if i["name"] == "fichier mal nommé.cbz")
        r = c.post("/api/review/file", json={"id": it["id"], "meta": {
            "serie": "Série Test", "type": "album", "tome": 3, "titre": "Un titre", "annee": 2001,
            "scenaristes": "A, B"}})
        assert r.status_code == 200, r.text
        for _ in range(600):
            if not c.get("/api/inbox").json()["tri"]["running"]:
                break
            time.sleep(0.5)
        noms = {s["name"]: s for s in c.get("/api/series").json()}
        assert "Série Test" in noms, list(noms)
        b = c.get(f"/api/series/{noms['Série Test']['id']}").json()["books"][0]
        assert b["path"] == "Série Test\\Série Test - T03 - Un titre.cbz", b["path"]
        assert media.lire_uuid(BIBLIO / b["path"]) == b["id"]
        assert not (av / "fichier mal nommé.cbz").exists()
