"""Utilisateurs : installation, PIN, droits admin / lecteur, progression par profil, sessions de l'app.

(Nommé test_utilisateurs : passe après test_media et test_suite_amelioration, qui créent l'admin de test.)
"""
from fastapi.testclient import TestClient

from server import auth
from server.app import app
from outils import ADMIN, client_admin


def _lecteur(c, nom="Lecteur", pin="5678") -> dict:
    r = c.post("/api/users", json={"name": nom, "pin": pin, "role": "reader"})
    assert r.status_code == 200, r.text
    return r.json()


def _connecte(uid, pin) -> TestClient:
    c = TestClient(app)
    assert c.post("/api/auth/login", json={"user": uid, "pin": pin}).status_code == 200
    return c


def test_pin_hache():
    h = auth.hacher_pin("1234")
    assert "1234" not in h and auth.verifier_pin("1234", h) and not auth.verifier_pin("1235", h)


def test_sans_connexion_refuse():
    with client_admin():
        pass
    c = TestClient(app)
    assert c.get("/api/home").status_code == 401
    assert c.get("/api/auth/users").status_code == 200           # choix du profil : public sur le LAN
    assert c.get("/api/auth/me").json()["user"] is None
    assert c.post("/api/setup/admin", json={"name": "Pirate", "pin": "0000"}).status_code == 409  # déjà installé


def test_etat_des_taches_pour_l_icone_locale():
    """L'icône de la barre des tâches (même PC, sans session) suit l'état du serveur via /api/jobs."""
    with client_admin():
        pass
    local = TestClient(app)                                  # « testclient » compte comme local
    assert local.get("/api/jobs").status_code == 200
    distant = TestClient(app, client=("192.0.2.10", 50000))  # une autre machine du réseau
    assert distant.get("/api/jobs").status_code == 401


def test_droits_lecteur_et_progression_separee():
    with client_admin() as a:
        lec = _lecteur(a, "Lecteur droits")
        serie = a.get("/api/series").json()[0]
        livre = a.get(f"/api/series/{serie['id']}").json()["books"][0]
        a.put(f"/api/books/{livre['id']}/progress", json={"page": 3})

        r = _connecte(lec["id"], "5678")
        # lecture autorisée
        assert r.get("/api/home").status_code == 200
        assert r.get(f"/api/books/{livre['id']}/pages/0").status_code == 200
        # progression séparée : le lecteur ne voit pas celle de l'admin
        assert r.get(f"/api/books/{livre['id']}").json()["progress"] is None
        r.put(f"/api/books/{livre['id']}/progress", json={"page": 1})
        assert r.get(f"/api/books/{livre['id']}").json()["progress"]["page"] == 1
        assert a.get(f"/api/books/{livre['id']}").json()["progress"]["page"] == 3
        # « arrêter de lire » est personnel
        avant = a.get(f"/api/series/{serie['id']}").json()["stopped"]
        assert r.post(f"/api/series/{serie['id']}/stop").status_code == 200
        assert r.get(f"/api/series/{serie['id']}").json()["stopped"] is not None
        assert a.get(f"/api/series/{serie['id']}").json()["stopped"] == avant
        # gestion refusée (refus par défaut)
        for m, url in (("GET", "/api/inbox"), ("GET", "/api/users"), ("PATCH", f"/api/books/{livre['id']}"),
                       ("POST", f"/api/books/{livre['id']}/trash"), ("GET", "/api/settings"),
                       ("POST", "/api/devices/pairing"), ("GET", "/api/claude/status"), ("GET", "/api/trash")):
            assert r.request(m, url, json={}).status_code == 403, url
        # il peut changer son PIN
        assert r.post("/api/auth/pin", json={"current": "5678", "new": "9999"}).status_code == 200
        assert r.post("/api/auth/pin", json={"current": "0000", "new": "1111"}).status_code == 403


def test_blocage_apres_echecs():
    with client_admin() as a:
        lec = _lecteur(a, "Lecteur blocage", "2468")
        c = TestClient(app)
        for i in range(5):
            r = c.post("/api/auth/login", json={"user": lec["id"], "pin": "0000"})
            assert r.status_code == 403
        assert r.json()["remaining"] == 0
        r = c.post("/api/auth/login", json={"user": lec["id"], "pin": "2468"})   # bon PIN, mais bloqué
        assert r.status_code == 429 and r.json()["retry"] > 0
        # l'admin réinitialise le PIN : débloqué
        assert a.patch(f"/api/users/{lec['id']}", json={"pin": "1357"}).status_code == 200
        assert c.post("/api/auth/login", json={"user": lec["id"], "pin": "1357"}).status_code == 200


def test_dernier_admin_protege():
    with client_admin() as a:
        moi = next(u for u in a.get("/api/users").json() if u["name"] == ADMIN["name"])
        admins = [u for u in a.get("/api/users").json() if u["role"] == "admin"]
        if len(admins) == 1:
            assert a.patch(f"/api/users/{moi['id']}", json={"role": "reader"}).status_code == 409
        assert a.delete(f"/api/users/{moi['id']}").status_code == 409
        assert a.post("/api/users", json={"name": "x", "pin": "12"}).status_code == 400     # PIN trop court
        assert a.post("/api/users", json={"name": ADMIN["name"].upper(), "pin": "1234"}).status_code == 409


def test_app_session_et_revocation():
    with client_admin() as a:
        lec = _lecteur(a, "Lecteur tablette", "4321")
        code = a.post("/api/devices/pairing").json()["code"]
        tok = a.post("/api/v1/pair", json={"code": code, "device": "Tablette test"}).json()["token"]
        hd = {"Authorization": f"Bearer {tok}"}
        assert a.post("/api/v1/login", headers=hd, json={"user": lec["id"], "pin": "0000"}).status_code == 403
        ses = a.post("/api/v1/login", headers=hd, json={"user": lec["id"], "pin": "4321"}).json()["session"]
        hs = {"Authorization": f"Bearer {ses}"}
        assert a.get("/api/v1/me", headers=hs).json()["name"] == "Lecteur tablette"
        s = a.get("/api/v1/sync?since=0", headers=hs).json()
        u = s["books"][0]["uuid"]
        a.post("/api/v1/progress", headers=hs, json=[{"uuid": u, "page": 4, "updated": 2e9}])
        prog = a.get("/api/v1/sync?since=0", headers=hs).json()["progress"]
        assert any(p["uuid"] == u and p["page"] == 4 for p in prog)
        # appareil révoqué : sa session tombe
        did = next(d["id"] for d in a.get("/api/devices").json() if d["name"] == "Tablette test")
        a.delete(f"/api/devices/{did}")
        assert a.get("/api/v1/sync", headers=hs).status_code == 401


def test_messages_traduits():
    """Les messages d'erreur suivent la langue du navigateur (ou du profil)."""
    from server.i18n import tr
    assert tr("PIN incorrect", "en") == "Wrong PIN"
    assert tr("Trop d'essais : nouvel essai possible dans 120 s", "en") == "Too many attempts: try again in 120 s"
    assert tr("Amélioration : Blacksad - T01", "en") == "Enhancement: Blacksad - T01"
    assert tr("PIN incorrect", "fr") == "PIN incorrect"
    with client_admin() as adm:
        r = adm.get("/api/series/inexistante-xyz", headers={"Accept-Language": "en-US,en;q=0.9"})
        assert r.status_code == 404 and r.json()["detail"] == "Series not found"
        r = adm.get("/api/series/inexistante-xyz", headers={"Accept-Language": "fr-FR"})
        assert r.json()["detail"] == "Série introuvable"


def test_langue_du_profil():
    """La langue choisie dans le menu du profil est mémorisée et pilote les messages du serveur."""
    with client_admin() as adm:
        assert adm.patch("/api/auth/me", json={"lang": "en"}).status_code == 200
        assert adm.get("/api/auth/me").json()["user"]["lang"] == "en"
        assert adm.get("/api/series/inexistante-xyz").json()["detail"] == "Series not found"
        adm.patch("/api/auth/me", json={"lang": "fr"})
        assert adm.get("/api/auth/me").json()["user"]["lang"] == "fr"
