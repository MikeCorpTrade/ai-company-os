"""Heartbeat du worker, émis par un fil dédié (ADR-0020) : il renouvelle aussi les baux du worker et
reprend les runs abandonnés (TS-024).

Un appel LLM peut occuper la boucle principale plusieurs minutes : le heartbeat ne doit pas en
dépendre, sinon un worker occupé passerait pour un worker arrêté.
"""

import asyncio
import logging
import threading
from datetime import timedelta
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from aicos.application.run_recovery import recover_expired_run
from aicos.db import create_engine
from aicos.domain.agents import record_heartbeat
from aicos.domain.agents.ids import uuid7
from aicos.domain.runs import RunPolicy
from aicos.domain.runs.lease import renew_leases

logger = logging.getLogger(__name__)


class Heartbeat:
    def __init__(
        self,
        database_url: str,
        *,
        interval_seconds: float,
        offline_after_seconds: float,
        file: Path | None = None,
        policy: RunPolicy | None = None,
    ) -> None:
        # Nouvel identifiant à chaque démarrage : un worker relancé n'est pas l'ancien.
        self.worker_id = uuid7()
        # Créé ici et non dans le fil : une adresse mal formée empêche le worker de démarrer.
        # Aucune connexion n'est ouverte avant le premier heartbeat.
        self._engine = create_engine(database_url)
        self._interval = interval_seconds
        self._offline_after = timedelta(seconds=offline_after_seconds)
        self._file = file
        self._policy = policy or RunPolicy()
        self._stop = threading.Event()
        # daemon : si la boucle principale s'arrête sur une erreur, le processus se termine.
        self._thread = threading.Thread(target=self._run, name="heartbeat", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        """Arrête le fil et attend la fin du heartbeat en cours, au plus un intervalle."""
        self._stop.set()
        self._thread.join(timeout=self._interval)

    def _run(self) -> None:
        # Une seule boucle asyncio pour tout le fil : les connexions du moteur y sont attachées.
        with asyncio.Runner() as runner:
            try:
                while not self._stop.is_set():
                    runner.run(self._beat())
                    runner.run(self._recover())
                    self._stop.wait(self._interval)
            finally:
                runner.run(self._engine.dispose())

    async def _beat(self) -> None:
        """Un heartbeat. Un échec est journalisé sans arrêter le fil : le suivant réessaiera."""
        try:
            # Une base bloquée ne doit pas retenir le fil au-delà du heartbeat suivant.
            async with (
                asyncio.timeout(self._interval),
                AsyncSession(self._engine) as session,
                session.begin(),
            ):
                await record_heartbeat(session, self.worker_id, offline_after=self._offline_after)
                await renew_leases(session, self.worker_id, self._policy.lease)
            # Seulement après l'écriture en base : le conteneur n'est sain que si l'API le voit.
            if self._file is not None:
                self._file.touch()
        except Exception as exc:
            # Type seul : le message d'une erreur SQL peut contenir la requête et l'adresse.
            logger.error(
                "worker.heartbeat_failed",
                extra={"worker_id": self.worker_id, "error_type": type(exc).__name__},
            )

    async def _recover(self) -> None:
        """Reprend les runs au bail échu, une transaction chacun. Un échec n'empêche ni le
        heartbeat ni le renouvellement des baux : il est réessayé au tour suivant."""
        try:
            async with asyncio.timeout(self._interval), AsyncSession(self._engine) as session:
                while True:
                    async with session.begin():
                        run = await recover_expired_run(session, self.worker_id, self._policy)
                    if run is None:
                        return
                    logger.warning(
                        "run.recovered",
                        extra={
                            "run_id": run.id,
                            "agent_id": run.agent_id,
                            "status": run.status.value,
                            "failures": run.failures,
                        },
                    )
        except Exception as exc:
            logger.error(
                "worker.recovery_failed",
                extra={"worker_id": self.worker_id, "error_type": type(exc).__name__},
            )
