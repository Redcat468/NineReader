"""Scénario de bout en bout sur une copie de bibliothèque (NINEREADER_CONFIG / NINEREADER_DATA)."""
import time
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from server import media
from server.app import app  # noqa: F401
from outils import client_admin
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
    with client_admin() as c:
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
        assert c.get("/api/v1/sync").status_code == 401
        assert c.get("/api/v1/sync", headers={"Authorization": f"Bearer {tok}"}).status_code == 426  # app sans profils
        profils = c.get("/api/v1/users", headers={"Authorization": f"Bearer {tok}"}).json()
        admin = next(u for u in profils if u["role"] == "admin")
        ses = c.post("/api/v1/login", headers={"Authorization": f"Bearer {tok}"},
                     json={"user": admin["id"], "pin": "1234"}).json()["session"]
        h = {"Authorization": f"Bearer {ses}"}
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
    with client_admin() as c:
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


def _attendre_tri(c, t=300):
    fin = time.time() + t
    while time.time() < fin:
        if not c.get("/api/inbox").json()["tri"]["running"]:
            return
        time.sleep(0.5)
    raise TimeoutError


def test_ingest_manuel_edition_serie_historique():
    import shutil
    src = next((BIBLIO / "Blast").glob("*.cbz"))
    shutil.copy(src, BIBLIO / "_INBOX" / "scan_inconnu_01.cbz")
    shutil.copy(src, BIBLIO / "_INBOX" / "scan_inconnu_02.cbz")
    with client_admin() as c:
        # 1. ingest manuel : nouvelle série créée, sans IA ; le 2e est mis en file pendant que le 1er tourne
        meta = {"serie": "Série Manuelle", "type": "album", "tome": 1, "titre": "Premier", "annee": 1990,
                "scenaristes": ["Jean Test"], "genres": ["aventure"]}
        r1 = c.post("/api/inbox/manual", json={"name": "scan_inconnu_01.cbz", "meta": meta})
        r2 = c.post("/api/inbox/manual", json={"name": "scan_inconnu_02.cbz", "meta": {**meta, "tome": 2, "titre": "Second"}})
        assert r1.status_code == 200 and r2.status_code == 200, (r1.text, r2.text)
        assert r2.json().get("queued") == 1
        assert c.post("/api/tri/start", json={}).status_code in (200, 409)  # refus tant que la file n'est pas vide
        for _ in range(600):
            st = c.get("/api/inbox").json()
            if not st["tri"]["running"] and not st["tri"]["queued"]:
                break
            time.sleep(0.5)
        attendre(c)
        noms = {s["name"]: s for s in c.get("/api/series").json()}
        assert "Série Manuelle" in noms, list(noms)
        livres = c.get(f"/api/series/{noms['Série Manuelle']['id']}").json()["books"]
        chemins = sorted(b["path"] for b in livres)
        assert chemins == ["Série Manuelle\\Série Manuelle - T01 - Premier.cbz",
                           "Série Manuelle\\Série Manuelle - T02 - Second.cbz"], chemins
        assert not list((BIBLIO / "_INBOX").glob("scan_inconnu_*"))

        # 2. édition en lot de la série : champs communs + un album modifié + renommage
        sid = noms["Série Manuelle"]["id"]
        b1 = next(b for b in livres if b["number"] == 1)
        r = c.patch(f"/api/series/{sid}", json={"name": "Série Éditée", "common": {"publisher": "Éditions Test"},
                                                "books": {b1["id"]: {"title": "Premier (modifié)"}}})
        assert r.status_code == 200, r.text
        attendre(c)
        livres = c.get(f"/api/series/{sid}").json()["books"]
        assert all(b["publisher"] == "Éditions Test" for b in livres)
        assert sorted(b["path"] for b in livres) == ["Série Éditée\\Série Éditée - T01 - Premier (modifié).cbz",
                                                     "Série Éditée\\Série Éditée - T02 - Second.cbz"]
        assert "<Publisher>Éditions Test</Publisher>" in comicinfo(BIBLIO / livres[0]["path"])

        # 3. historique : chaque opération sur un fichier est tracée
        actions = [h["action"] for h in c.get("/api/history").json()]
        for a in ("ajout", "renommage de série", "modification", "déplacement"):
            assert a in actions, (a, actions[:30])


def test_changer_de_bibliotheque(tmp_path, monkeypatch):
    """Vérification d'un dossier candidat + enregistrement (sans redémarrage réel)."""
    import json
    import shutil
    from server import reglages
    from server.config import FICHIER_CONFIG
    relances = []
    monkeypatch.setattr(reglages, "redemarrer", lambda *a, **k: relances.append(1))
    avant = FICHIER_CONFIG.read_text(encoding="utf-8")
    with client_admin() as c:
        attendre(c)
        assert c.get("/api/settings").json()["library"] == str(BIBLIO)
        chk = lambda p: c.post("/api/settings/library/check", json={"path": str(p)}).json()
        assert chk(BIBLIO)["verdict"] == "identique"
        assert chk(tmp_path / "nexistepas")["verdict"] == "introuvable"
        assert chk("C:\\")["verdict"] == "interdit"
        vide = tmp_path / "vide"; vide.mkdir()
        assert chk(vide)["verdict"] == "vide"
        autre = tmp_path / "autre"; (autre / "X").mkdir(parents=True)
        shutil.copy(next(BIBLIO.rglob("*.cbz")), autre / "X" / "X - T01.cbz")
        assert chk(autre)["verdict"] == "autre"
        r = c.post("/api/settings/library", json={"path": str(autre)})
        assert r.status_code == 409 and not relances
        copie = tmp_path / "copie"
        shutil.copytree(BIBLIO, copie)
        v = chk(copie)
        assert v["verdict"] == "meme" and v["ok"], v
        assert c.get("/api/settings/dirs", params={"path": str(copie)}).json()["dirs"]
        try:
            r = c.post("/api/settings/library", json={"path": str(copie)})
            assert r.status_code == 200 and relances == [1], r.text
            assert json.loads(FICHIER_CONFIG.read_text(encoding="utf-8"))["bibliotheque"] == str(copie.resolve())
            assert c.get("/api/history").json()[0]["action"] == "bibliothèque changée"
        finally:
            FICHIER_CONFIG.write_text(avant, encoding="utf-8")


def test_arreter_de_lire():
    """« Arrêter de lire » retire la série des en-cours sans perdre la progression ; relire l'y remet."""
    with client_admin() as c:
        attendre(c)
        s = next(s for s in c.get("/api/series").json() if s["name"] == "Blast")
        b = c.get(f"/api/series/{s['id']}").json()["books"][0]
        assert c.put(f"/api/books/{b['id']}/progress", json={"page": 2}).status_code == 200
        ids = lambda: [x["id"] for x in c.get("/api/home").json()["continue"]]
        assert b["id"] in ids()
        assert c.get(f"/api/series/{s['id']}").json()["in_progress"]
        time.sleep(0.05)
        assert c.post(f"/api/series/{s['id']}/stop").status_code == 200
        assert b["id"] not in ids()
        assert not c.get(f"/api/series/{s['id']}").json()["in_progress"]
        assert c.get(f"/api/books/{b['id']}").json()["progress"]["page"] == 2     # progression conservée
        assert c.get("/api/history").json()[0]["action"] == "lecture arrêtée"
        time.sleep(0.05)
        c.put(f"/api/books/{b['id']}/progress", json={"page": 3})              # relu : revient dans les en-cours
        assert b["id"] in ids()
        assert c.post("/api/series/inconnue/stop").status_code == 404
