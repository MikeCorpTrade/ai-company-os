"""Boucle de polling du worker, arrêtable proprement.

Pas encore de file de jobs (ADR-0004) : chaque tour appelle ``poll_once``, qui ne fait rien
pour l'instant. Le heartbeat est émis par un autre fil (``heartbeat.py``). L'arrêt est demandé
par ``stop()`` (appelé par les gestionnaires de SIGTERM et SIGINT) ; le tour en cours se
termine, puis la boucle sort.
"""

import logging
import signal
import threading
from types import FrameType

logger = logging.getLogger(__name__)


class Worker:
    def __init__(self, poll_interval_seconds: float) -> None:
        self._poll_interval = poll_interval_seconds
        self._stop = threading.Event()
        self.iterations = 0

    def poll_once(self) -> None:
        """Un tour de polling. Sans file de jobs pour l'instant (ADR-0004)."""

    def stop(self) -> None:
        self._stop.set()

    @property
    def stopping(self) -> bool:
        return self._stop.is_set()

    def install_signal_handlers(self) -> None:
        def handler(signum: int, _frame: FrameType | None) -> None:
            logger.info("worker.stop_requested", extra={"signal": signal.Signals(signum).name})
            self.stop()

        signal.signal(signal.SIGTERM, handler)
        signal.signal(signal.SIGINT, handler)

    def run(self) -> None:
        logger.info("worker.started", extra={"poll_interval_seconds": self._poll_interval})
        while not self._stop.is_set():
            self.poll_once()
            self.iterations += 1
            self._stop.wait(self._poll_interval)
        logger.info("worker.stopped")
