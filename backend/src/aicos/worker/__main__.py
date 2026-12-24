"""Point d'entrée ``aicos-worker``."""

import logging

from aicos.config import get_settings
from aicos.worker.loop import Worker


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = get_settings()
    worker = Worker(
        poll_interval_seconds=settings.worker_poll_interval_seconds,
        heartbeat_file=settings.worker_heartbeat_file,
    )
    worker.install_signal_handlers()
    worker.run()


if __name__ == "__main__":
    main()
