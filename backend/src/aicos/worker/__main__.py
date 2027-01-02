"""Point d'entrée ``aicos-worker``."""

import sys
from datetime import timedelta

from aicos.config import get_worker_settings
from aicos.domain.runs import RunPolicy
from aicos.logs import configure_logging
from aicos.worker.heartbeat import Heartbeat
from aicos.worker.loop import Worker


def main() -> None:
    settings = get_worker_settings()
    configure_logging(
        service="worker",
        environment=settings.env,
        level=settings.log_level,
        stream=getattr(sys, settings.log_stream),
    )
    worker = Worker(poll_interval_seconds=settings.worker_poll_interval_seconds)
    heartbeat = Heartbeat(
        settings.database_url.get_secret_value(),
        interval_seconds=settings.worker_heartbeat_interval_seconds,
        offline_after_seconds=settings.worker_offline_after_seconds,
        file=settings.worker_heartbeat_file,
        policy=RunPolicy(
            lease=timedelta(seconds=settings.run_lease_seconds),
            margin=timedelta(seconds=settings.run_lease_margin_seconds),
            max_failures=settings.run_max_failures,
            backoff_base=timedelta(seconds=settings.run_backoff_base_seconds),
            backoff_max=timedelta(seconds=settings.run_backoff_max_seconds),
        ),
    )
    worker.install_signal_handlers()
    heartbeat.start()
    try:
        worker.run()
    finally:
        heartbeat.stop()


if __name__ == "__main__":
    main()
