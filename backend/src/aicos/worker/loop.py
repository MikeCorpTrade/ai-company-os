"""Boucle de polling du worker, arrêtable proprement.

Pas encore de file de jobs (ADR-0004) : chaque tour appelle ``poll_once``, qui ne fait rien
pour l'instant. Si un fichier de battement de cœur est configuré, chaque tour met à jour sa date
de modification : le healthcheck du conteneur vérifie qu'elle est récente. L'arrêt est demandé
par ``stop()`` (appelé par les gestionnaires de SIGTERM et SIGINT) ; le tour en cours se
termine, puis la boucle sort.
"""

import logging
import signal
import threading
from pathlib import Path
from types import FrameType

logger = logging.getLogger(__name__)


class Worker:
    def __init__(self, poll_interval_seconds: float, heartbeat_file: Path | None = None) -> None:
        self._poll_interval = poll_interval_seconds
        self._heartbeat_file = heartbeat_file
        self._stop = threading.Event()
        self.iterations = 0

    def poll_once(self) -> None:
        """Un tour de polling. Sans file de jobs pour l'instant (ADR-0004)."""

    def beat(self) -> None:
        """Signale que la boucle tourne (healthcheck du conteneur).

        Une erreur d'écriture (disque plein, /tmp absent…) est journalisée sans arrêter le
        worker : le healthcheck le signalera « unhealthy », ce qui suffit à alerter.
        """
        if self._heartbeat_file is None:
            return
        try:
            self._heartbeat_file.touch()
        except OSError:
            logger.exception(
                "Impossible de mettre à jour le fichier de battement %s", self._heartbeat_file
            )

    def stop(self) -> None:
        self._stop.set()

    @property
    def stopping(self) -> bool:
        return self._stop.is_set()

    def install_signal_handlers(self) -> None:
        def handler(signum: int, _frame: FrameType | None) -> None:
            logger.info("Signal %s reçu, arrêt du worker", signal.Signals(signum).name)
            self.stop()

        signal.signal(signal.SIGTERM, handler)
        signal.signal(signal.SIGINT, handler)

    def run(self) -> None:
        logger.info("Worker démarré (intervalle %.1f s)", self._poll_interval)
        while not self._stop.is_set():
            self.poll_once()
            self.beat()
            self.iterations += 1
            self._stop.wait(self._poll_interval)
        logger.info("Worker arrêté proprement")
