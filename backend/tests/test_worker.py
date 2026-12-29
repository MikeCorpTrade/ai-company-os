import os
import signal
import threading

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
