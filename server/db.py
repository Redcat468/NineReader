"""Base SQLite : source de vérité de la bibliothèque.

Chaque modification incrémente un compteur global « rev » ; chaque ligne garde la rev de sa dernière
modification. Les clients (app Android) se synchronisent avec « tout ce qui a changé depuis la rev N ».
Les suppressions laissent une « pierre tombale » (tombstones) pour être propagées.
"""
from __future__ import annotations

import sqlite3
import threading
import time
from contextlib import contextmanager

from .config import DATA

DB = DATA / "library.db"
SCHEMA_VERSION = 2
_verrou = threading.RLock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS series (
    uuid TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    summary TEXT,                 -- résumé personnalisé (sinon celui du 1er album)
    stopped REAL,                 -- « arrêter de lire » : hors des en-cours tant qu'aucune lecture n'est plus récente
    rev INTEGER NOT NULL DEFAULT 0,
    created REAL, updated REAL
);
CREATE UNIQUE INDEX IF NOT EXISTS series_name ON series(name COLLATE NOCASE);
CREATE TABLE IF NOT EXISTS books (
    uuid TEXT PRIMARY KEY,
    series_uuid TEXT NOT NULL,
    path TEXT,                    -- relatif à la bibliothèque (ou à _CORBEILLE si status = trash)
    status TEXT NOT NULL DEFAULT 'active',   -- active | missing | trash
    kind TEXT NOT NULL DEFAULT 'tome', number REAL, number_end REAL, title TEXT,
    year INTEGER, publisher TEXT, writer TEXT, penciller TEXT, colorist TEXT, genre TEXT,
    summary TEXT, notes TEXT, web TEXT, lang TEXT, manga INTEGER DEFAULT 0,
    pages INTEGER DEFAULT 0, size INTEGER DEFAULT 0, mtime REAL, fingerprint TEXT,
    added REAL, updated REAL, rev INTEGER NOT NULL DEFAULT 0,
    color TEXT, cover_page INTEGER DEFAULT 0, cover_rev INTEGER DEFAULT 0,
    enhanced TEXT,                -- JSON {at, force, …} si la version en bibliothèque est améliorée
    meta_dirty INTEGER DEFAULT 0, trashed_at REAL
);
CREATE INDEX IF NOT EXISTS books_series ON books(series_uuid);
CREATE INDEX IF NOT EXISTS books_rev ON books(rev);
CREATE UNIQUE INDEX IF NOT EXISTS books_path ON books(path) WHERE path IS NOT NULL;
CREATE TABLE IF NOT EXISTS progress (
    book_uuid TEXT PRIMARY KEY,
    page INTEGER NOT NULL DEFAULT 0, pages INTEGER, finished INTEGER DEFAULT 0,
    updated REAL NOT NULL,        -- horodatage de la lecture (côté client) : le plus récent gagne
    device TEXT, rev INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS progress_rev ON progress(rev);
CREATE TABLE IF NOT EXISTS tombstones (uuid TEXT PRIMARY KEY, kind TEXT, rev INTEGER);
CREATE TABLE IF NOT EXISTS devices (
    token TEXT PRIMARY KEY, name TEXT, created REAL, last_seen REAL
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    role TEXT NOT NULL DEFAULT 'reader',     -- admin | reader
    pin_hash TEXT NOT NULL, color TEXT, lang TEXT,
    created REAL, last_login REAL, fails INTEGER DEFAULT 0, locked_until REAL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,             -- SHA-256 du jeton (le jeton lui-même n'est pas stocké)
    user_id INTEGER NOT NULL, device_token TEXT, kind TEXT NOT NULL DEFAULT 'web',   -- web | app
    created REAL, last_seen REAL
);
CREATE INDEX IF NOT EXISTS sessions_user ON sessions(user_id);
-- progression par utilisateur (la table « progress » est celle d'avant les utilisateurs, reprise par le 1er admin)
CREATE TABLE IF NOT EXISTS user_progress (
    user_id INTEGER NOT NULL, book_uuid TEXT NOT NULL,
    page INTEGER NOT NULL DEFAULT 0, pages INTEGER, finished INTEGER DEFAULT 0,
    updated REAL NOT NULL, device TEXT, rev INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, book_uuid)
);
CREATE INDEX IF NOT EXISTS user_progress_rev ON user_progress(user_id, rev);
CREATE TABLE IF NOT EXISTS user_series (
    user_id INTEGER NOT NULL, series_uuid TEXT NOT NULL, stopped REAL,   -- « arrêter de lire », par utilisateur
    PRIMARY KEY (user_id, series_uuid)
);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, action TEXT, detail TEXT
);
"""


def connexion() -> sqlite3.Connection:
    c = sqlite3.connect(DB, timeout=30, isolation_level=None, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c


@contextmanager
def transaction():
    """Transaction en écriture, sérialisée (un seul écrivain à la fois)."""
    with _verrou:
        c = connexion()
        try:
            c.execute("BEGIN IMMEDIATE")
            yield c
            c.execute("COMMIT")
        except BaseException:
            c.execute("ROLLBACK")
            raise
        finally:
            c.close()


def lire():
    return connexion()


def _sauvegarder_avant_migration(c: sqlite3.Connection) -> None:
    """Copie de la base avant de passer à un nouveau schéma (data/backups/library-v<n>-<date>.db)."""
    r = c.execute("SELECT value FROM meta WHERE key = 'schema'").fetchone() if c.execute(
        "SELECT 1 FROM sqlite_master WHERE name = 'meta'").fetchone() else None
    if not r or int(r[0]) >= SCHEMA_VERSION:
        return
    dossier = DATA / "backups"
    dossier.mkdir(parents=True, exist_ok=True)
    cible = sqlite3.connect(dossier / f"library-v{r[0]}-{time.strftime('%Y%m%d-%H%M%S')}.db")
    with cible:
        c.backup(cible)
    cible.close()


def initialiser() -> None:
    c = connexion()
    c.execute("PRAGMA journal_mode=WAL")
    _sauvegarder_avant_migration(c)
    c.executescript(SCHEMA)
    colonnes = {r[1] for r in c.execute("PRAGMA table_info(series)")}
    if "stopped" not in colonnes:      # bases créées avant « arrêter de lire »
        c.execute("ALTER TABLE series ADD COLUMN stopped REAL")
    if "enhanced" not in {r[1] for r in c.execute("PRAGMA table_info(books)")}:   # avant le module d'amélioration
        c.execute("ALTER TABLE books ADD COLUMN enhanced TEXT")
    c.execute("INSERT OR REPLACE INTO meta VALUES ('schema', ?)", (str(SCHEMA_VERSION),))
    c.execute("INSERT OR IGNORE INTO meta VALUES ('rev', '0')")
    c.close()


def nouvelle_rev(c: sqlite3.Connection) -> int:
    c.execute("UPDATE meta SET value = CAST(value AS INTEGER) + 1 WHERE key = 'rev'")
    return int(c.execute("SELECT value FROM meta WHERE key = 'rev'").fetchone()[0])


def rev_actuelle() -> int:
    c = connexion()
    try:
        return int(c.execute("SELECT value FROM meta WHERE key = 'rev'").fetchone()[0])
    finally:
        c.close()


def historique(c: sqlite3.Connection, action: str, detail: str) -> None:
    c.execute("INSERT INTO history (ts, action, detail) VALUES (?, ?, ?)", (time.time(), action, detail))


def pierre_tombale(c: sqlite3.Connection, uuid: str, kind: str, rev: int) -> None:
    c.execute("INSERT OR REPLACE INTO tombstones VALUES (?, ?, ?)", (uuid, kind, rev))
