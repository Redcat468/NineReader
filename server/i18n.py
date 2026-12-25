"""Traduction des textes renvoyés par le serveur (libellés de tâches, messages d'erreur).

Les textes sont écrits en français dans le code ; `tr()` les traduit en anglais si besoin.
Langue : celle du profil connecté, sinon celle du navigateur, sinon celle choisie à l'installation.
"""
from __future__ import annotations

import re

EN: dict[str, str] = {
    # tâches
    "Retrait d'une amélioration": "Removing an enhancement",
    "Mise à la corbeille": "Moving to trash",
    "Restauration d'un album": "Restoring a book",
    "Suppression définitive": "Permanent deletion",
    "Série à la corbeille": "Moving series to trash",
    "Vidage de la corbeille": "Emptying the trash",
    "Analyse de la bibliothèque": "Scanning the library",
    "Vérification de l'intégrité": "Integrity check",
    "Rangement de la bibliothèque": "Tidying the library",
    "Suppression des originaux": "Deleting originals",
    "Mise à jour d'un album": "Updating a book",
    "démarrage du module": "starting the module",
    "ouverture de l'album": "opening the book",
    "chargement des modèles": "loading models",
    "remplacement du fichier": "replacing the file",
    # droits, installation
    "Réservé aux administrateurs": "Administrators only",
    "Le profil connecté ne peut pas être supprimé": "The signed-in profile cannot be deleted",
    "L'installation se fait depuis le PC serveur (http://localhost)": "Setup must be done on the server PC (http://localhost)",
    "NineReader est déjà installé": "NineReader is already set up",
    "La connexion à Claude Code se fait sur le PC serveur": "Claude Code sign-in must be done on the server PC",
    "Appareil non appairé": "Device not paired",
    "Mise à jour de l'application NineReader requise (profils et PIN)": "NineReader app update required (profiles and PIN)",
    "Session expirée : choisir un profil": "Session expired: choose a profile",
    "Code invalide ou expiré": "Invalid or expired code",
    # profils
    "Le PIN doit contenir de 4 à 8 chiffres": "The PIN must have 4 to 8 digits",
    "Le nom doit contenir de 1 à 40 caractères": "The name must have 1 to 40 characters",
    "Rôle inconnu": "Unknown role",
    "Ce nom est déjà pris": "This name is already taken",
    "Utilisateur introuvable": "User not found",
    "Il faut garder au moins un administrateur": "At least one administrator is required",
    "PIN actuel incorrect": "Current PIN is incorrect",
    "PIN incorrect": "Wrong PIN",
    # bibliothèque
    "Série introuvable": "Series not found",
    "Album introuvable": "Book not found",
    "Un tri, un scan ou une tâche est en cours : réessayer une fois ceux-ci terminés.":
        "Sorting, a scan or a task is running: try again when they are done.",
    # Claude Code
    "Installation automatique disponible sous Windows uniquement": "Automatic installation is only available on Windows",
    "Claude Code n'est pas installé": "Claude Code is not installed",
}

# textes construits (f-strings) : motif français → gabarit anglais
MOTIFS_EN: list[tuple[re.Pattern, str]] = [
    (re.compile(r"^Amélioration : (.+)$"), r"Enhancement: \1"),
    (re.compile(r"^Mise à jour de la série « (.+) »$"), r'Updating series "\1"'),
    (re.compile(r"^Trop d'essais : nouvel essai possible dans (\d+) s$"), r"Too many attempts: try again in \1 s"),
    (re.compile(r"^planche (\d+) / (\d+)$"), r"page \1 / \2"),
]

LANGUES = ("fr", "en")


def tr(texte, langue: str):
    """Traduit un texte français dans `langue` (inchangé si inconnu ou si la langue est le français)."""
    if langue != "en" or not isinstance(texte, str) or not texte:
        return texte
    if texte in EN:
        return EN[texte]
    for motif, gabarit in MOTIFS_EN:
        if motif.match(texte):
            return motif.sub(gabarit, texte)
    return texte


def langue_requete(request, defaut: str) -> str:
    """Langue d'une requête HTTP : profil connecté, puis en-tête Accept-Language, puis `defaut`."""
    u = getattr(request.state, "user", None)
    if u and u.get("lang") in LANGUES:
        return u["lang"]
    accept = request.headers.get("accept-language", "")
    if accept:
        premiere = accept.split(",")[0].strip()[:2].lower()
        if premiere in LANGUES:
            return premiere
    return defaut
