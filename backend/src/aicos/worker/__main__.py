"""Point d'entrée ``aicos-worker``."""

import sys

from aicos.config import get_worker_settings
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
    )
    worker.install_signal_handlers()
    heartbeat.start()
    try:
        worker.run()
    finally:
        heartbeat.stop()


if __name__ == "__main__":
    main()
