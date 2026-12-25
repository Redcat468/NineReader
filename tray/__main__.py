"""NineReader dans la zone de notification : démarre, surveille et pilote le serveur.

Lancement :  .venv\\Scripts\\pythonw.exe tray\\__main__.py   (ou « scripts\\NineReader.cmd »)
Version installée (installeur Windows) : runtime\\pythonw.exe tray\\__main__.py, données dans
%LOCALAPPDATA%\\NineReader (même règle que server/config.py).

- au lancement, démarre le serveur s'il ne tourne pas déjà ;
- relance le serveur s'il s'arrête sans qu'on le lui ait demandé (3 fois max. en 10 min) ;
- menu : ouvrir l'interface, démarrer / arrêter / redémarrer, module d'amélioration, journaux,
  lancement avec Windows (en français ou en anglais selon « langue » dans config.json) ;
- premier lancement (aucun administrateur) : ouvre l'assistant d'installation dans le navigateur.

Le serveur reste un processus à part (pythonw -m server) : fermer l'icône n'est pas obligatoire
pour le mettre à jour, et il peut se relancer lui-même (changement de bibliothèque) sans casser l'icône.
"""
from __future__ import annotations

import ctypes
import json
import logging
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

import psutil
import pystray
from PIL import Image, ImageEnhance

BASE = Path(__file__).resolve().parent.parent
# Même logique que server/config.py : version installée (fichier « installed ») → données dans
# %LOCALAPPDATA%\NineReader ; dossier de développement → tout reste dans le projet.
INSTALLE = (BASE / "installed").exists()
DONNEES_UTILISATEUR = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "NineReader"
RACINE_DONNEES = DONNEES_UTILISATEUR if INSTALLE else BASE
DATA = Path(os.environ.get("NINEREADER_DATA", RACINE_DONNEES / "data"))
FICHIER_CONFIG = Path(os.environ.get("NINEREADER_CONFIG", RACINE_DONNEES / "config.json"))
LOGS = DATA / "logs"
LOGS.mkdir(parents=True, exist_ok=True)
# Python embarqué de l'installeur (runtime\) ou .venv du dossier de développement
PYTHONW = BASE / "runtime" / "pythonw.exe"
if not PYTHONW.exists():
    PYTHONW = BASE / ".venv" / "Scripts" / "pythonw.exe"
ICONE = BASE / "assets" / "logo" / "mark.png"
CLE_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
NOM_RUN = "NineReader"
SANS_FENETRE = 0x08000000          # CREATE_NO_WINDOW
DETACHE = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP

logging.basicConfig(filename=LOGS / "tray.log", level=logging.INFO, encoding="utf-8",
                    format="%(asctime)s %(levelname)s : %(message)s")
log = logging.getLogger("tray")


def config() -> dict:
    for f in (FICHIER_CONFIG, BASE / "config.example.json"):
        if f.exists():
            try:
                return json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                pass
    return {}


def port_web() -> int:
    return int(config().get("web", {}).get("port", 8420))


# =========================================================================== textes (fr / en)
TEXTES = {
    "fr": {
        "ouvrir": "Ouvrir NineReader",
        "demarrer": "Démarrer le serveur",
        "redemarrer": "Redémarrer le serveur",
        "arreter": "Arrêter le serveur",
        "module": "Module d'amélioration",
        "module_marche": "En marche (carte graphique)",
        "module_arret": "Arrêté — démarre à la demande",
        "arreter_module": "Arrêter le module",
        "journaux": "Journaux",
        "journal_serveur": "Journal du serveur",
        "journal_module": "Journal du module d'amélioration",
        "journal_icone": "Journal de cette icône",
        "auto": "Lancer avec Windows",
        "quitter": "Quitter (arrête le serveur)",
        "serveur_arrete": "Serveur arrêté",
        "en_marche": "En marche · port {port}",
        "taches": " · {n} tâche{s} en cours",
        "boucle": "Le serveur s'arrête en boucle. Relance automatique suspendue : voir le journal.",
        "relance": "Le serveur s'était arrêté, il est relancé.",
        "echec": "{action} : échec\n\n{erreur}",
        "confirmer": "Une tâche est en cours (tri, amélioration, scan…).\n\n{quoi} maintenant l'interrompra. Continuer ?",
        "introuvable": "Introuvable :\n{chemin}",
        "deja": "NineReader est déjà dans la zone de notification.",
        "act_demarrage": "Démarrage",
        "act_arret": "Arrêt",
        "act_redemarrage": "Redémarrage",
        "act_arret_module": "Arrêt du module",
        "q_arreter": "Arrêter le serveur",
        "q_redemarrer": "Redémarrer le serveur",
        "q_arreter_module": "Arrêter le module d'amélioration",
        "q_quitter": "Quitter",
    },
    "en": {
        "ouvrir": "Open NineReader",
        "demarrer": "Start the server",
        "redemarrer": "Restart the server",
        "arreter": "Stop the server",
        "module": "Enhancement module",
        "module_marche": "Running (graphics card)",
        "module_arret": "Stopped — starts on demand",
        "arreter_module": "Stop the module",
        "journaux": "Logs",
        "journal_serveur": "Server log",
        "journal_module": "Enhancement module log",
        "journal_icone": "This icon's log",
        "auto": "Start with Windows",
        "quitter": "Quit (stops the server)",
        "serveur_arrete": "Server stopped",
        "en_marche": "Running · port {port}",
        "taches": " · {n} task{s} in progress",
        "boucle": "The server keeps stopping. Automatic restart suspended: see the log.",
        "relance": "The server had stopped, it has been restarted.",
        "echec": "{action}: failed\n\n{erreur}",
        "confirmer": "A task is in progress (sorting, enhancement, scan…).\n\n{quoi} now will interrupt it. Continue?",
        "introuvable": "Not found:\n{chemin}",
        "deja": "NineReader is already in the notification area.",
        "act_demarrage": "Starting",
        "act_arret": "Stopping",
        "act_redemarrage": "Restarting",
        "act_arret_module": "Stopping the module",
        "q_arreter": "Stopping the server",
        "q_redemarrer": "Restarting the server",
        "q_arreter_module": "Stopping the enhancement module",
        "q_quitter": "Quitting",
    },
}


def langue() -> str:
    lg = str(config().get("langue") or "fr").lower()[:2]
    return lg if lg in TEXTES else "fr"


def t(cle: str, langue_: str | None = None, **valeurs) -> str:
    texte = TEXTES[langue_ or langue()].get(cle) or TEXTES["fr"][cle]
    return texte.format(**valeurs) if valeurs else texte


def message(texte: str, titre: str = "NineReader", question: bool = False) -> bool:
    """Boîte de dialogue Windows ; avec question=True, renvoie True si l'utilisateur répond Oui."""
    drapeaux = (0x04 | 0x20) if question else 0x40   # MB_YESNO|MB_ICONQUESTION ou MB_ICONINFORMATION
    return ctypes.windll.user32.MessageBoxW(None, texte, titre, drapeaux | 0x00010000) == 6  # MB_SETFOREGROUND


# =========================================================================== processus
def _meme_dossier(p: psutil.Process) -> bool:
    try:
        return Path(p.cwd()).resolve() == BASE or Path(p.exe()).resolve().is_relative_to(BASE)
    except (psutil.Error, OSError, ValueError):
        return False


def processus_serveur() -> list[psutil.Process]:
    trouves = []
    for p in psutil.process_iter(["name", "cmdline"]):
        cmd = p.info.get("cmdline") or []
        if (p.info.get("name") or "").lower().startswith("python") and "-m" in cmd and "server" in cmd and _meme_dossier(p):
            trouves.append(p)
    return trouves


def processus_module() -> list[psutil.Process]:
    service = str(BASE / "enhance" / "service.py").lower()
    trouves = []
    for p in psutil.process_iter(["cmdline"]):
        cmd = [c.lower() for c in (p.info.get("cmdline") or [])]
        if any(c.replace("/", "\\") == service for c in cmd):
            trouves.append(p)
    return trouves


def terminer(procs: list[psutil.Process]) -> None:
    for p in procs:
        try:
            p.terminate()
        except psutil.Error:
            pass
    psutil.wait_procs(procs, timeout=10)


def etat_http(chemin: str = "/api/jobs") -> dict | None:
    """Réponse JSON du serveur (par défaut /api/jobs) s'il répond, sinon None."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port_web()}{chemin}", timeout=2) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError:
        return {}                    # le serveur répond (refus, erreur) : il est bien en marche
    except Exception:
        return None


# =========================================================================== icône
class Tray:
    def __init__(self):
        base = Image.open(ICONE).convert("RGBA").resize((64, 64), Image.LANCZOS)
        gris = ImageEnhance.Brightness(ImageEnhance.Color(base).enhance(0)).enhance(0.55)
        gris.putalpha(base.getchannel("A"))
        self.images = {"marche": base, "arret": gris}
        self.en_marche = False
        self.occupe = False
        self.taches = 0
        self.module = False
        self.voulu = True            # le serveur doit tourner (False après « Arrêter »)
        self.action = ""             # action en cours, affichée dans le menu
        self.relances: list[float] = []
        self.absent_depuis: float | None = None
        self.assistant_vu = False    # premier lancement : l'assistant n'est ouvert qu'une fois par lancement de l'icône
        self.langue = langue()
        self.verrou = threading.Lock()
        self.icon = pystray.Icon("NineReader", self.images["arret"], "NineReader", self.menu())

    # ------------------------------------------------------------------ menu
    def menu(self) -> pystray.Menu:
        M = pystray.MenuItem
        T = lambda cle: (lambda _: self.t(cle))   # libellé recalculé à chaque affichage (langue modifiable)
        return pystray.Menu(
            M(T("ouvrir"), self.ouvrir, default=True, enabled=lambda _: self.en_marche),
            M(lambda _: self.libelle_etat(), None, enabled=False),
            pystray.Menu.SEPARATOR,
            M(T("demarrer"), self.demarrer, visible=lambda _: not self.en_marche, enabled=lambda _: not self.action),
            M(T("redemarrer"), self.redemarrer, visible=lambda _: self.en_marche, enabled=lambda _: not self.action),
            M(T("arreter"), self.arreter, visible=lambda _: self.en_marche, enabled=lambda _: not self.action),
            M(T("module"), pystray.Menu(
                M(lambda _: self.t("module_marche" if self.module else "module_arret"), None, enabled=False),
                M(T("arreter_module"), self.arreter_module, enabled=lambda _: self.module and not self.action),
            )),
            pystray.Menu.SEPARATOR,
            M(T("journaux"), pystray.Menu(
                M(T("journal_serveur"), lambda: self.ouvrir_fichier(LOGS / "serveur.log")),
                M(T("journal_module"), lambda: self.ouvrir_fichier(BASE / "enhance" / "service.log")),
                M(T("journal_icone"), lambda: self.ouvrir_fichier(LOGS / "tray.log")),
            )),
            pystray.Menu.SEPARATOR,
            M(T("auto"), self.basculer_demarrage, checked=lambda _: lancement_auto()),
            M(T("quitter"), self.quitter),
        )

    def t(self, cle: str, **valeurs) -> str:
        return t(cle, self.langue, **valeurs)

    def libelle_etat(self) -> str:
        if self.action:
            return self.action + "…"
        if not self.en_marche:
            return self.t("serveur_arrete")
        txt = self.t("en_marche", port=port_web())
        if self.taches:
            txt += self.t("taches", n=self.taches, s="s" if self.taches > 1 else "")
        return txt

    def rafraichir(self) -> None:
        self.icon.icon = self.images["marche" if self.en_marche else "arret"]
        self.icon.title = "NineReader — " + self.libelle_etat()
        self.icon.update_menu()

    # ------------------------------------------------------------------ surveillance
    def surveiller(self) -> None:
        while True:
            try:
                self.sonder()
            except Exception:
                log.exception("surveillance")
            time.sleep(3)

    def sonder(self) -> None:
        self.langue = langue()
        etat = etat_http()
        en_marche = etat is not None or (bool(processus_serveur()) and self.en_marche)
        self.taches = sum(1 for j in (etat or {}).get("jobs", []) if j.get("status") in ("running", "queued", "pending"))
        self.occupe = bool((etat or {}).get("busy"))
        self.module = bool(processus_module())
        if en_marche:
            self.absent_depuis = None
        elif self.voulu and not self.action:
            # arrêt imprévu : on laisse le temps à un redémarrage interne (changement de bibliothèque)
            self.absent_depuis = self.absent_depuis or time.time()
            if time.time() - self.absent_depuis > 15 and not processus_serveur():
                self.relance_auto()
        if en_marche != self.en_marche:
            log.info("serveur %s", "en marche" if en_marche else "arrêté")
        self.en_marche = en_marche
        if etat is not None and not self.assistant_vu:
            self.ouvrir_assistant_si_besoin()
        self.rafraichir()

    def ouvrir_assistant_si_besoin(self) -> None:
        """Premier lancement (aucun administrateur créé) : ouvre l'assistant d'installation, une seule fois."""
        moi = etat_http("/api/auth/me")
        if moi is None:
            return                   # on réessaiera au prochain sondage
        self.assistant_vu = True
        if moi.get("setup"):
            log.info("premier lancement : ouverture de l'assistant")
            webbrowser.open(f"http://localhost:{port_web()}/setup")

    def relance_auto(self) -> None:
        maintenant = time.time()
        self.relances = [t for t in self.relances if maintenant - t < 600]
        self.absent_depuis = None
        if len(self.relances) >= 3:
            if self.voulu:
                self.voulu = False
                log.error("le serveur s'arrête en boucle : relance automatique suspendue")
                self.icon.notify(self.t("boucle"), "NineReader")
            return
        self.relances.append(maintenant)
        log.warning("serveur arrêté sans demande : relance")
        self.icon.notify(self.t("relance"), "NineReader")
        lancer_serveur()

    # ------------------------------------------------------------------ actions
    def en_tache(self, libelle: str, travail) -> None:
        def go():
            if not self.verrou.acquire(blocking=False):
                return
            self.action = libelle
            self.rafraichir()
            try:
                travail()
            except Exception as e:
                log.exception(libelle)
                message(self.t("echec", action=libelle, erreur=e))
            finally:
                self.action = ""
                self.verrou.release()
                self.sonder()
        threading.Thread(target=go, daemon=True).start()

    def confirmer_arret(self, quoi: str) -> bool:
        if not self.occupe:
            return True
        return message(self.t("confirmer", quoi=quoi), question=True)

    def ouvrir(self, *_):
        webbrowser.open(f"http://localhost:{port_web()}")

    def demarrer(self, *_):
        self.voulu = True
        self.relances.clear()
        self.en_tache(self.t("act_demarrage"), lambda: (lancer_serveur(), attendre(True)))

    def arreter(self, *_):
        if not self.confirmer_arret(self.t("q_arreter")):
            return
        self.voulu = False
        self.en_tache(self.t("act_arret"), arreter_serveur)

    def redemarrer(self, *_):
        if not self.confirmer_arret(self.t("q_redemarrer")):
            return
        self.voulu = True
        self.en_tache(self.t("act_redemarrage"), lambda: (arreter_serveur(), lancer_serveur(), attendre(True)))

    def arreter_module(self, *_):
        if not self.confirmer_arret(self.t("q_arreter_module")):
            return
        self.en_tache(self.t("act_arret_module"), lambda: terminer(processus_module()))

    def ouvrir_fichier(self, chemin: Path):
        if chemin.exists():
            os.startfile(chemin)
        else:
            message(self.t("introuvable", chemin=chemin))

    def basculer_demarrage(self, *_):
        definir_lancement_auto(not lancement_auto())
        self.icon.update_menu()

    def quitter(self, *_):
        if not self.confirmer_arret(self.t("q_quitter")):
            return
        self.voulu = False
        self.action = self.t("act_arret")
        self.rafraichir()
        arreter_serveur()
        log.info("fermeture de l'icône")
        self.icon.visible = False    # retire l'icône de la zone de notification tout de suite
        self.icon.stop()
        # filet : si la boucle Windows ne rend pas la main, le processus se termine quand même
        threading.Timer(3, lambda: os._exit(0)).start()

    def lancer(self):
        def demarrage(icon):
            icon.visible = True
            if not etat_http() and not processus_serveur():
                lancer_serveur()
            threading.Thread(target=self.surveiller, daemon=True).start()
        self.icon.run(setup=demarrage)


# =========================================================================== serveur
def lancer_serveur() -> None:
    log.info("lancement du serveur")
    env = dict(os.environ)
    if INSTALLE:
        # transmis au serveur puis à ses sous-processus (tri/tri_bd.py lit ces variables, sinon BASE\data)
        env.setdefault("NINEREADER_DATA", str(DATA))
        env.setdefault("NINEREADER_CONFIG", str(FICHIER_CONFIG))
    subprocess.Popen([str(PYTHONW), "-m", "server"], cwd=BASE, env=env, creationflags=DETACHE | SANS_FENETRE,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)


def arreter_serveur() -> None:
    log.info("arrêt du serveur et du module")
    terminer(processus_serveur())
    terminer(processus_module())   # lancé par le serveur ; il redémarrera à la demande


def attendre(en_marche: bool, delai: float = 30) -> None:
    limite = time.time() + delai
    while time.time() < limite:
        if (etat_http() is not None) == en_marche:
            return
        time.sleep(0.5)
    raise RuntimeError("le serveur ne répond pas (voir le journal du serveur)")


# =========================================================================== lancement avec Windows
def commande_auto() -> str:
    return f'"{PYTHONW}" "{Path(__file__).resolve()}"'


def lancement_auto() -> bool:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CLE_RUN) as k:
            # sans tenir compte de la casse : l'installeur écrit le chemin tel que saisi (C:\Temp…),
            # Path.resolve() rend la casse réelle du disque (C:\temp…)
            return winreg.QueryValueEx(k, NOM_RUN)[0].casefold() == commande_auto().casefold()
    except OSError:
        return False


def definir_lancement_auto(actif: bool) -> None:
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CLE_RUN, 0, winreg.KEY_SET_VALUE) as k:
        if actif:
            winreg.SetValueEx(k, NOM_RUN, 0, winreg.REG_SZ, commande_auto())
        else:
            try:
                winreg.DeleteValue(k, NOM_RUN)
            except OSError:
                pass
    log.info("lancement avec Windows : %s", "activé" if actif else "désactivé")


# =========================================================================== point d'entrée
def main() -> None:
    k = ctypes.windll.kernel32
    k.CreateMutexW(None, False, "Local\\NineReaderTray")
    if k.GetLastError() == 183:   # ERROR_ALREADY_EXISTS
        message(t("deja"))
        return
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("NineReader.Tray")
    log.info("démarrage de l'icône")
    Tray().lancer()
    log.info("icône fermée")
    logging.shutdown()
    os._exit(0)                      # ne pas attendre les fils de surveillance (requête HTTP en cours…)


if __name__ == "__main__":
    main()
