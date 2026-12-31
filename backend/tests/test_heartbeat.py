"""Fil de heartbeat du worker (TS-020, TASK-033)."""

import asyncio
import json
import logging
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from aicos.db import create_engine
from aicos.worker.heartbeat import Heartbeat
from tests.api_client import written_logs
from tests.postgres import BACKEND

UNREACHABLE = "postgresql://aicos:s3cr3t-pw@127.0.0.1:1/aicos"


def wait_for(condition: Callable[[], bool], seconds: float = 20) -> None:
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "condition jamais remplie"
        time.sleep(0.02)


def worker_rows(url: str) -> list[tuple[UUID, datetime]]:
    async def read() -> list[tuple[UUID, datetime]]:
        engine = create_engine(url, pooled=False)
        try:
            async with engine.connect() as connection:
                query = "SELECT id, last_heartbeat_at FROM workers"
                return [(row[0], row[1]) for row in await connection.execute(text(query))]
        finally:
            await engine.dispose()

    return asyncio.run(read())


@pytest.fixture
def clean_url(committing_engine: AsyncEngine, migrated_url: str) -> str:
    return migrated_url


def test_heartbeat_renews_a_single_row_and_touches_the_file(clean_url: str, tmp_path: Path) -> None:
    file = tmp_path / "heartbeat"
    heartbeat = Heartbeat(clean_url, interval_seconds=1, offline_after_seconds=30, file=file)
    heartbeat.start()
    try:
        wait_for(file.exists)  # touché une fois le heartbeat enregistré
        [(worker_id, first_beat)] = worker_rows(clean_url)
        assert worker_id == heartbeat.worker_id
        wait_for(lambda: worker_rows(clean_url)[0][1] > first_beat)
        assert len(worker_rows(clean_url)) == 1
    finally:
        heartbeat.stop()

    file.unlink()
    time.sleep(1.5)
    assert not file.exists()  # le fil est bien arrêté


def test_failed_heartbeats_are_logged_without_secret_and_retried(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    file = tmp_path / "heartbeat"
    heartbeat = Heartbeat(UNREACHABLE, interval_seconds=0.05, offline_after_seconds=1, file=file)

    with caplog.at_level(logging.ERROR, logger="aicos.worker.heartbeat"):
        heartbeat.start()
        try:
            wait_for(lambda: caplog.text.count("worker.heartbeat_failed") >= 2)
        finally:
            heartbeat.stop()

    assert not file.exists()  # conteneur « unhealthy » : l'API ne voit pas ce worker
    assert "s3cr3t-pw" not in written_logs(caplog)


def test_malformed_database_url_prevents_startup() -> None:
    with pytest.raises(ValueError, match="AICOS_DATABASE_URL"):
        Heartbeat("pas une adresse", interval_seconds=1, offline_after_seconds=2)


def test_worker_process_beats_then_stops_on_sigterm(clean_url: str, tmp_path: Path) -> None:
    file = tmp_path / "heartbeat"
    process = subprocess.Popen(
        [sys.executable, "-m", "aicos.worker"],
        cwd=BACKEND,
        env={
            **os.environ,
            "AICOS_DATABASE_URL": clean_url,
            "AICOS_WORKER_HEARTBEAT_FILE": str(file),
        },
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        wait_for(file.exists, 20)
        process.send_signal(signal.SIGTERM)
        _, logs = process.communicate(timeout=15)
    finally:
        process.kill()

    assert process.returncode == 0, logs
    entries = [json.loads(line) for line in logs.splitlines()]
    assert [entry["event"] for entry in entries] == [
        "worker.started",
        "worker.stop_requested",
        "worker.stopped",
    ]
    assert {entry["service"] for entry in entries} == {"worker"}
    assert len(worker_rows(clean_url)) == 1
