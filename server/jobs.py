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

    def avancer(self, p: float, detail: str = "") -> None:
        self.progress = max(0.0, min(1.0, p))
        if detail:
            self.detail = detail

    def dict(self) -> dict:
        return {k: getattr(self, k) for k in ("id", "type", "label", "status", "progress", "detail", "error",
                                              "created", "started", "finished")} | {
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
