"""Migration d'une base d'avant les utilisateurs : sauvegarde, puis reprise par le premier admin.
Base isolée (sous C:\\Temp\\nrtest) : ne touche pas à la base des autres tests."""
import importlib
import sqlite3
import time

from conftest import TEST


def test_migration_v1_vers_v2(monkeypatch):
    from server import db
    dossier = TEST / "migration"
    dossier.mkdir(parents=True, exist_ok=True)
    base = dossier / "library.db"
    base.unlink(missing_ok=True)
    c = sqlite3.connect(base)
    c.executescript("""
        CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
        INSERT INTO meta VALUES ('schema', '1'), ('rev', '5');
        CREATE TABLE series (uuid TEXT PRIMARY KEY, name TEXT NOT NULL, summary TEXT, stopped REAL, rev INTEGER, created REAL, updated REAL);
        INSERT INTO series VALUES ('s1', 'Série', NULL, 123.0, 1, 0, 0);
        CREATE TABLE progress (book_uuid TEXT PRIMARY KEY, page INTEGER, pages INTEGER, finished INTEGER, updated REAL, device TEXT, rev INTEGER);
        INSERT INTO progress VALUES ('b1', 7, 20, 0, 1000.0, 'web', 3);
    """)
    c.commit()
    c.close()
    monkeypatch.setattr(db, "DB", base)
    monkeypatch.setattr(db, "DATA", dossier)
    db.initialiser()
    assert list((dossier / "backups").glob("library-v1-*.db")), "pas de sauvegarde avant migration"
    from server import auth
    u = auth.creer("Premier admin", "1234", "admin")
    c = sqlite3.connect(base)
    assert c.execute("SELECT page FROM user_progress WHERE user_id = ? AND book_uuid = 'b1'", (u["id"],)).fetchone()[0] == 7
    assert c.execute("SELECT stopped FROM user_series WHERE user_id = ?", (u["id"],)).fetchone()[0] == 123.0
    assert c.execute("SELECT value FROM meta WHERE key = 'schema'").fetchone()[0] == "2"
    c.close()
