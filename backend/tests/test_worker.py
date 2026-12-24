import logging
import os
import signal
import threading
from pathlib import Path

import pytest

from aicos.worker import Worker


def test_worker_stops_on_request() -> None:
    worker = Worker(poll_interval_seconds=0.01)
    thread = threading.Thread(target=worker.run)
    thread.start()

    worker.stop()
    thread.join(timeout=2)

    assert not thread.is_alive()


def test_worker_stops_on_sigterm() -> None:
    previous = signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGINT)
    worker = Worker(poll_interval_seconds=0.01)
    try:
        worker.install_signal_handlers()
        os.kill(os.getpid(), signal.SIGTERM)
        assert worker.stopping
        worker.run()  # sort immédiatement : l'arrêt est déjà demandé
        assert worker.iterations == 0
    finally:
        signal.signal(signal.SIGTERM, previous[0])
        signal.signal(signal.SIGINT, previous[1])


def test_worker_touches_heartbeat_file(tmp_path: Path) -> None:
    heartbeat = tmp_path / "heartbeat"
    worker = Worker(poll_interval_seconds=0.01, heartbeat_file=heartbeat)
    thread = threading.Thread(target=worker.run)
    thread.start()
    try:
        for _ in range(200):
            if heartbeat.exists():
                break
            threading.Event().wait(0.01)
    finally:
        worker.stop()
        thread.join(timeout=2)

    assert heartbeat.exists()


def test_worker_survives_heartbeat_write_error(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # Dossier parent inexistant : touch() lève FileNotFoundError (une OSError).
    heartbeat = tmp_path / "absent" / "heartbeat"
    worker = Worker(poll_interval_seconds=0.01, heartbeat_file=heartbeat)

    with caplog.at_level(logging.ERROR, logger="aicos.worker.loop"):
        worker.beat()

    assert not heartbeat.exists()
    assert "fichier de battement" in caplog.text

    thread = threading.Thread(target=worker.run)
    thread.start()
    try:
        for _ in range(200):
            if worker.iterations >= 2:
                break
            threading.Event().wait(0.01)
    finally:
        worker.stop()
        thread.join(timeout=2)

    assert not thread.is_alive()
    assert worker.iterations >= 2
