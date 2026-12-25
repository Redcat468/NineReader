"""File de tâches de fond : un seul ouvrier, donc un seul chantier disque à la fois.

Les tâches identiques en attente sont fusionnées (clé), ce qui évite de réécrire dix fois
le même fichier quand on enchaîne plusieurs modifications.
"""
from __future__ import annotations

import itertools
import logging
import queue
import threading
import time
import traceback
from collections import deque
from typing import Callable

log = logging.getLogger("ninereader")
_ids = itertools.count(1)


class Estimateur:
    """Temps restant « intelligent » d'une tâche dont on connaît l'avancement (0 → 1).

    - vitesse moyenne depuis la première mesure + vitesse récente (fenêtre glissante),
      la récente pesant plus : s'adapte quand le rythme change (planches plus grandes…) ;
    - une durée a priori (mesurée lors d'un essai, par exemple) sert au début, puis s'efface ;
    - lissage : entre deux mesures, l'ETA décompte au lieu de sauter d'une valeur à l'autre.
    """
    FENETRE = 45.0

    def __init__(self, prior: float | None = None):
        self.prior = prior
        self.points: deque[tuple[float, float]] = deque()
        self._eta: float | None = None
        self._t_eta = 0.0

    def noter(self, p: float, t: float | None = None) -> None:
        t = time.time() if t is None else t
        if self.points and p <= self.points[-1][1]:
            return
        self.points.append((t, p))
        while len(self.points) > 3 and t - self.points[1][0] > self.FENETRE:
            # on garde le tout premier point (vitesse moyenne) et une fenêtre récente
            premier = self.points.popleft()
            self.points.popleft()
            self.points.appendleft(premier)

    def restant(self, p: float, t: float | None = None) -> float | None:
        t = time.time() if t is None else t
        if p >= 1:
            return 0.0
        mesures: list[tuple[float, float]] = []   # (secondes restantes, poids)
        if self.points:
            t0, p0 = self.points[0]
            if p > p0 and t - t0 >= 1.5:
                mesures.append(((1 - p) * (t - t0) / (p - p0), 1.0))
                if len(self.points) >= 3:
                    tr, pr = self.points[1]
                    if p > pr and t - tr >= 3:
                        mesures.append(((1 - p) * (t - tr) / (p - pr), 1.5))
        if self.prior:
            observe = t - self.points[0][0] if self.points else 0.0
            poids = 2.0 * max(0.0, 1 - observe / 60) * max(0.0, 1 - p / 0.15) + (0.0 if mesures else 1.0)
            if poids > 0:
                mesures.append((self.prior * (1 - p), poids))
        if not mesures:
            return None
        brut = sum(v * w for v, w in mesures) / sum(w for _, w in mesures)
        if self._eta is not None:
            attendu = max(0.0, self._eta - (t - self._t_eta))
            brut = attendu + (brut - attendu) * min(1.0, 0.25 + (t - self._t_eta) / 20)
        self._eta, self._t_eta = brut, t
        return brut


class Job:
    def __init__(self, type_: str, label: str, fn: Callable[["Job"], object], cle: str | None):
        self.id = next(_ids)
        self.type = type_
        self.label = label
        self.fn = fn
        self.cle = cle
        self.status = "pending"   # pending | running | done | error
        self.progress = 0.0
        self.detail = ""
        self.error = ""
        self.result: object = None
        self.created = time.time()
        self.started: float | None = None
        self.finished: float | None = None
        self.estim = Estimateur()

    def avancer(self, p: float, detail: str = "") -> None:
        self.progress = max(0.0, min(1.0, p))
        self.estim.noter(self.progress)
        if detail:
            self.detail = detail

    def prevoir(self, secondes: float | None) -> None:
        """Durée totale attendue (a priori), avant les premières mesures."""
        self.estim.prior = secondes

    def eta(self) -> int | None:
        if self.status != "running":
            return None
        r = self.estim.restant(self.progress)
        return None if r is None else round(r)

    def dict(self) -> dict:
        from .config import CFG
        from .i18n import tr
        langue = CFG.get("langue", "fr")
        return {k: getattr(self, k) for k in ("id", "type", "status", "progress", "error",
                                              "created", "started", "finished")} | {
            "label": tr(self.label, langue), "detail": tr(self.detail, langue), "key": self.cle, "eta": self.eta(),
            "result": self.result if isinstance(self.result, (dict, list, str, int, float, type(None))) else None}


class File:
    def __init__(self):
        self._q: queue.Queue[Job] = queue.Queue()
        self._en_attente: dict[str, Job] = {}
        self.historique: deque[Job] = deque(maxlen=200)
        self.courant: Job | None = None
        self._verrou = threading.Lock()
        self.apres: list[Callable[[Job], None]] = []   # rappels en fin de tâche
        threading.Thread(target=self._ouvrier, daemon=True, name="jobs").start()

    def soumettre(self, type_: str, label: str, fn: Callable[[Job], object], cle: str | None = None) -> Job:
        with self._verrou:
            if cle and cle in self._en_attente:
                return self._en_attente[cle]
            j = Job(type_, label, fn, cle)
            if cle:
                self._en_attente[cle] = j
            self.historique.appendleft(j)
            self._q.put(j)
            return j

    def _ouvrier(self) -> None:
        while True:
            j = self._q.get()
            with self._verrou:
                if j.cle:
                    self._en_attente.pop(j.cle, None)
            self.courant = j
            j.status, j.started = "running", time.time()
            j.estim.noter(0.0, j.started)
            try:
                j.result = j.fn(j)
                j.status, j.progress = "done", 1.0
            except Exception as e:
                j.status, j.error = "error", str(e)
                log.error("tâche %s : %s\n%s", j.label, e, traceback.format_exc())
            finally:
                j.finished = time.time()
                self.courant = None
                for cb in self.apres:
                    try:
                        cb(j)
                    except Exception:
                        log.exception("rappel de tâche")

    def liste(self) -> list[dict]:
        return [j.dict() for j in self.historique]

    def occupe(self) -> bool:
        return self.courant is not None or not self._q.empty()

    def get(self, jid: int) -> Job | None:
        return next((j for j in self.historique if j.id == jid), None)


file = File()
