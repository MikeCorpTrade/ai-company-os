"""Point d'entrée ``aicos-worker``."""

import logging

from aicos.config import get_worker_settings
from aicos.worker.heartbeat import Heartbeat
from aicos.worker.loop import Worker


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = get_worker_settings()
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
