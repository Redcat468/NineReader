"""Client de test connecté en administrateur (crée l'admin au premier appel, comme l'assistant)."""
from contextlib import contextmanager

from fastapi.testclient import TestClient

from server.app import app

ADMIN = {"name": "Admin test", "pin": "1234"}


@contextmanager
def client_admin():
    with TestClient(app) as c:
        if c.get("/api/auth/me").json()["setup"]:
            r = c.post("/api/setup/admin", json=ADMIN)
            assert r.status_code == 200, r.text
        else:
            uid = next(u["id"] for u in c.get("/api/auth/users").json() if u["name"] == ADMIN["name"])
            assert c.post("/api/auth/login", json={"user": uid, "pin": ADMIN["pin"]}).status_code == 200
        yield c
