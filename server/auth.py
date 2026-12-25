"""Utilisateurs, PIN et sessions.

- rôles : « admin » (gère tout) et « reader » (lit, a sa progression) ;
- PIN de 4 à 8 chiffres, haché en PBKDF2-SHA256 ; blocage progressif après 5 échecs ;
- sessions : jeton aléatoire (seul son SHA-256 est en base), web (cookie) ou app (lié à un appareil appairé).
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time

from . import db

ROLES = ("admin", "reader")
COULEURS = ("#e8b04b", "#e0605e", "#5fa8e8", "#6cc78f", "#b48be8", "#e88fc4", "#4fc6c0", "#f08a4b")
ITERATIONS = 200_000
ESSAIS_LIBRES = 5
BLOCAGE_MAX = 15 * 60
DUREE_SESSION = 180 * 86400


class ErreurAuth(Exception):
    def __init__(self, message: str, code: int = 400, **extra):
        super().__init__(message)
        self.code = code
        self.extra = extra


# --------------------------------------------------------------------------- PIN
def hacher_pin(pin: str) -> str:
    sel = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(sel), ITERATIONS).hex()
    return f"pbkdf2${ITERATIONS}${sel}${h}"


def verifier_pin(pin: str, stocke: str) -> bool:
    try:
        _, it, sel, h = stocke.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(sel), int(it)).hex()
    except (ValueError, AttributeError):
        return False
    return hmac.compare_digest(calc, h)


def pin_valide(pin) -> str:
    pin = str(pin or "")
    if not re.fullmatch(r"\d{4,8}", pin):
        raise ErreurAuth("Le PIN doit contenir de 4 à 8 chiffres")
    return pin


def _nom_valide(nom) -> str:
    nom = re.sub(r"\s+", " ", str(nom or "")).strip()
    if not 1 <= len(nom) <= 40:
        raise ErreurAuth("Le nom doit contenir de 1 à 40 caractères")
    return nom


# --------------------------------------------------------------------------- utilisateurs
def _public(r) -> dict:
    return {"id": r["id"], "name": r["name"], "role": r["role"], "color": r["color"], "lang": r["lang"],
            "created": r["created"], "last_login": r["last_login"]}


def admin_existe() -> bool:
    c = db.lire()
    try:
        return c.execute("SELECT 1 FROM users WHERE role = 'admin' LIMIT 1").fetchone() is not None
    finally:
        c.close()


def liste() -> list[dict]:
    c = db.lire()
    try:
        return [_public(r) for r in c.execute("SELECT * FROM users ORDER BY name COLLATE NOCASE")]
    finally:
        c.close()


def utilisateur(uid: int) -> dict | None:
    c = db.lire()
    try:
        r = c.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        return _public(r) if r else None
    finally:
        c.close()


def creer(nom, pin, role: str = "reader", couleur: str | None = None) -> dict:
    nom, pin = _nom_valide(nom), pin_valide(pin)
    if role not in ROLES:
        raise ErreurAuth("Rôle inconnu")
    with db.transaction() as c:
        if c.execute("SELECT 1 FROM users WHERE name = ? COLLATE NOCASE", (nom,)).fetchone():
            raise ErreurAuth("Ce nom est déjà pris", 409)
        premier_admin = role == "admin" and not c.execute("SELECT 1 FROM users WHERE role = 'admin'").fetchone()
        n = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        couleur = couleur if couleur in COULEURS else COULEURS[n % len(COULEURS)]
        uid = c.execute("INSERT INTO users (name, role, pin_hash, color, created, fails, locked_until) "
                        "VALUES (?, ?, ?, ?, ?, 0, 0)", (nom, role, hacher_pin(pin), couleur, time.time())).lastrowid
        if premier_admin:
            _reprendre_ancienne_progression(c, uid)
        db.historique(c, "utilisateur créé", f"{nom} ({role})")
        return _public(c.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone())


def _reprendre_ancienne_progression(c, uid: int) -> None:
    """Base d'avant les utilisateurs : la progression et les « arrêter de lire » vont au premier admin."""
    c.execute("INSERT OR IGNORE INTO user_progress (user_id, book_uuid, page, pages, finished, updated, device, rev) "
              "SELECT ?, book_uuid, page, pages, finished, updated, device, rev FROM progress", (uid,))
    c.execute("INSERT OR IGNORE INTO user_series (user_id, series_uuid, stopped) "
              "SELECT ?, uuid, stopped FROM series WHERE stopped IS NOT NULL", (uid,))


def _admins(c) -> int:
    return c.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'").fetchone()[0]


def modifier(uid: int, champs: dict) -> dict:
    with db.transaction() as c:
        r = c.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        if not r:
            raise ErreurAuth("Utilisateur introuvable", 404)
        if "name" in champs:
            nom = _nom_valide(champs["name"])
            if c.execute("SELECT 1 FROM users WHERE name = ? COLLATE NOCASE AND id != ?", (nom, uid)).fetchone():
                raise ErreurAuth("Ce nom est déjà pris", 409)
            c.execute("UPDATE users SET name = ? WHERE id = ?", (nom, uid))
        if "role" in champs:
            if champs["role"] not in ROLES:
                raise ErreurAuth("Rôle inconnu")
            if r["role"] == "admin" and champs["role"] != "admin" and _admins(c) <= 1:
                raise ErreurAuth("Il faut garder au moins un administrateur", 409)
            c.execute("UPDATE users SET role = ? WHERE id = ?", (champs["role"], uid))
        if "color" in champs and champs["color"] in COULEURS:
            c.execute("UPDATE users SET color = ? WHERE id = ?", (champs["color"], uid))
        if "lang" in champs:
            c.execute("UPDATE users SET lang = ? WHERE id = ?", (champs["lang"] if champs["lang"] in ("fr", "en") else None, uid))
        if champs.get("pin"):
            c.execute("UPDATE users SET pin_hash = ?, fails = 0, locked_until = 0 WHERE id = ?",
                      (hacher_pin(pin_valide(champs["pin"])), uid))
            c.execute("DELETE FROM sessions WHERE user_id = ?", (uid,))   # PIN réinitialisé : on déconnecte partout
        return _public(c.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone())


def changer_pin(uid: int, actuel, nouveau) -> None:
    c = db.lire()
    try:
        r = c.execute("SELECT pin_hash FROM users WHERE id = ?", (uid,)).fetchone()
    finally:
        c.close()
    if not r or not verifier_pin(str(actuel or ""), r["pin_hash"]):
        raise ErreurAuth("PIN actuel incorrect", 403)
    with db.transaction() as c:
        c.execute("UPDATE users SET pin_hash = ? WHERE id = ?", (hacher_pin(pin_valide(nouveau)), uid))


def supprimer(uid: int) -> None:
    with db.transaction() as c:
        r = c.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        if not r:
            raise ErreurAuth("Utilisateur introuvable", 404)
        if r["role"] == "admin" and _admins(c) <= 1:
            raise ErreurAuth("Il faut garder au moins un administrateur", 409)
        for t in ("sessions", "user_progress", "user_series"):
            c.execute(f"DELETE FROM {t} WHERE user_id = ?", (uid,))
        c.execute("DELETE FROM users WHERE id = ?", (uid,))
        db.historique(c, "utilisateur supprimé", r["name"])


# --------------------------------------------------------------------------- connexion
def _h(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def connecter(uid, pin, kind: str = "web", appareil: str | None = None) -> tuple[str, dict]:
    """Vérifie le PIN et ouvre une session. Lève ErreurAuth (403 PIN faux, 429 profil bloqué)."""
    try:
        uid = int(uid)
    except (TypeError, ValueError):
        raise ErreurAuth("Utilisateur introuvable", 404)
    maintenant = time.time()
    erreur = None
    with db.transaction() as c:
        r = c.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        if not r:
            raise ErreurAuth("Utilisateur introuvable", 404)
        if (r["locked_until"] or 0) > maintenant:
            attente = int(r["locked_until"] - maintenant) + 1
            raise ErreurAuth(f"Trop d'essais : nouvel essai possible dans {attente} s", 429, retry=attente)
        if not verifier_pin(str(pin or ""), r["pin_hash"]):
            # l'échec est enregistré (commit) avant de lever l'erreur
            fails = (r["fails"] or 0) + 1
            bloque = 0.0
            if fails >= ESSAIS_LIBRES:
                bloque = maintenant + min(BLOCAGE_MAX, 60 * 2 ** (fails - ESSAIS_LIBRES))
            c.execute("UPDATE users SET fails = ?, locked_until = ? WHERE id = ?", (fails, bloque, uid))
            erreur = ErreurAuth("PIN incorrect", 403, remaining=max(0, ESSAIS_LIBRES - fails))
        else:
            token = secrets.token_urlsafe(32)
            c.execute("UPDATE users SET fails = 0, locked_until = 0, last_login = ? WHERE id = ?", (maintenant, uid))
            c.execute("INSERT INTO sessions (token_hash, user_id, device_token, kind, created, last_seen) "
                      "VALUES (?, ?, ?, ?, ?, ?)", (_h(token), uid, appareil, kind, maintenant, maintenant))
            c.execute("DELETE FROM sessions WHERE last_seen < ?", (maintenant - DUREE_SESSION,))
            utilisateur_ = _public(r)
    if erreur:
        raise erreur
    return token, utilisateur_


def session(token: str | None) -> dict | None:
    """Utilisateur de la session (avec « device » : nom de l'appareil pour les sessions de l'app)."""
    if not token:
        return None
    c = db.lire()
    try:
        r = c.execute("SELECT s.token_hash, s.last_seen, s.kind, s.device_token, u.*, d.name AS device_name "
                      "FROM sessions s JOIN users u ON u.id = s.user_id "
                      "LEFT JOIN devices d ON d.token = s.device_token WHERE s.token_hash = ?", (_h(token),)).fetchone()
        if not r or time.time() - r["last_seen"] > DUREE_SESSION:
            return None
        if r["kind"] == "app" and r["device_name"] is None:
            return None                    # appareil révoqué
        if time.time() - r["last_seen"] > 300:
            c.execute("UPDATE sessions SET last_seen = ? WHERE token_hash = ?", (time.time(), r["token_hash"]))
        return {**_public(r), "device": r["device_name"] or "web", "device_token": r["device_token"]}
    finally:
        c.close()


def deconnecter(token: str | None) -> None:
    if token:
        with db.transaction() as c:
            c.execute("DELETE FROM sessions WHERE token_hash = ?", (_h(token),))
