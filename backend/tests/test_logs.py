"""Logs structurés : format, corrélation et masquage (TS-070)."""

import asyncio
import io
import json
import logging
import subprocess
import sys
import threading
from collections.abc import Iterator
from typing import Any
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI

from aicos.api import create_app
from aicos.logs import MASK, configure_logging, correlation_context, current_correlation_id
from tests.api_client import RecordingAudit, api_settings

SENTINEL = "s3cr3t-pw"
FIELDS = {
    "timestamp",
    "level",
    "service",
    "environment",
    "event",
    "logger",
    "correlation_id",
    "run_id",
    "agent_id",
}
logger = logging.getLogger("aicos.test_logs")


class Output(io.StringIO):
    def entries(self) -> list[dict[str, Any]]:
        return [json.loads(line) for line in self.getvalue().splitlines()]

    def entry(self) -> dict[str, Any]:
        (entry,) = self.entries()
        return entry


@pytest.fixture
def output() -> Iterator[Output]:
    root = logging.getLogger()
    saved = root.handlers, root.level, sys.excepthook, threading.excepthook
    stream = Output()
    configure_logging(service="api", environment="test", level="info", stream=stream)
    yield stream
    root.handlers, level, sys.excepthook, threading.excepthook = saved
    root.setLevel(level)


# --- Format --------------------------------------------------------------------------------------


def test_every_line_has_the_same_base_fields(output: Output) -> None:
    logger.info("worker.started", extra={"poll_interval_seconds": 1.5})
    logging.getLogger("sqlalchemy.pool").warning("texte")

    first, second = output.entries()
    assert set(first) == FIELDS | {"poll_interval_seconds"}
    assert set(second) == FIELDS
    assert first["event"] == "worker.started"
    assert (first["level"], first["service"], first["environment"]) == ("info", "api", "test")
    assert first["timestamp"].endswith("+00:00")
    assert first["correlation_id"] is None


def test_level_filters_but_never_hides_errors(output: Output) -> None:
    configure_logging(service="api", environment="test", level="error", stream=output)

    logger.warning("worker.started")
    logger.error("database.error")

    assert output.entry()["event"] == "database.error"


def test_hostile_text_stays_on_one_line(output: Output) -> None:
    logger.info("http.request", extra={"route": 'x\r\n{"event": "faux"}\u2028\x1b[2J'})

    assert len(output.getvalue().splitlines()) == 1
    assert output.getvalue().isascii()


# --- Masquage ------------------------------------------------------------------------------------


def test_unknown_fields_and_message_arguments_are_not_written(output: Output) -> None:
    logger.info(
        "agent.%s",
        SENTINEL,
        extra={"instructions": SENTINEL, "status": {"password": SENTINEL}, "route": "r" * 9000},
    )

    entry = output.entry()
    assert SENTINEL not in output.getvalue()
    assert entry["event"] == "agent.%s"
    assert entry["instructions"] == MASK
    assert entry["status"] == "dict"
    assert len(entry["route"]) == 500


def test_exception_keeps_types_and_places_without_messages(output: Output) -> None:
    def fail() -> None:
        try:
            raise ValueError(SENTINEL)
        except ValueError as cause:
            raise RuntimeError(SENTINEL) from cause

    try:
        fail()
    except RuntimeError:
        logger.exception("process.uncaught_exception")

    entry = output.entry()
    assert SENTINEL not in output.getvalue()
    assert [part["type"] for part in entry["exception"]] == ["RuntimeError", "ValueError"]
    assert entry["exception"][0]["frames"][-1].endswith(" fail")


def test_library_text_is_replaced_by_its_origin(output: Output) -> None:
    logging.getLogger("asyncio").error("Task exception: ValueError('%s')", SENTINEL)

    entry = output.entry()
    assert (entry["event"], entry["logger"], entry["level"]) == (
        "library.message",
        "asyncio",
        "error",
    )
    assert SENTINEL not in output.getvalue()


@pytest.mark.parametrize(
    "text",
    [
        f"postgresql://aicos:{SENTINEL}@db:5432/aicos",
        f"Authorization: Bearer {SENTINEL}",
        f"password={SENTINEL}",
        f"api_key: {SENTINEL}",
        f"Mot de passe : {SENTINEL}",
        f"clé API : {SENTINEL}",
        f"jeton ghp_{SENTINEL}0123",
        f"jeton sk-{SENTINEL}0123",
        f"jeton gsk_{SENTINEL}0123",
        f'Traceback (most recent call last):\n  File "a.py", line 1, in f\nValueError: {SENTINEL}',
    ],
)
def test_uvicorn_text_is_kept_without_credentials(output: Output, text: str) -> None:
    logging.getLogger("uvicorn.error").error("Processus %d : %s", 7, "prêt")
    logging.getLogger("uvicorn.error").error(text)

    assert output.entries()[0]["message"] == "Processus 7 : prêt"
    assert SENTINEL not in output.getvalue()


def test_startup_traceback_keeps_its_type_and_places(output: Output) -> None:
    text = 'Traceback (most recent call last):\n  File "a.py", line 1, in f\nValueError: x'
    logging.getLogger("uvicorn.error").error(text)

    assert output.entry()["message"] == 'File "a.py", line 1, in f\nValueError'


def test_uncaught_exceptions_are_structured(output: Output) -> None:
    def fail() -> None:
        raise ValueError(SENTINEL)

    thread = threading.Thread(target=fail)
    thread.start()
    thread.join()

    entry = output.entry()
    assert (entry["event"], entry["level"]) == ("thread.uncaught_exception", "critical")
    assert SENTINEL not in output.getvalue()


def test_a_crashing_process_logs_json_and_fails() -> None:
    code = (
        "from aicos.logs import configure_logging\n"
        "configure_logging(service='worker', environment='test', level='info')\n"
        f"raise ValueError('{SENTINEL}')"
    )
    result = subprocess.run(  # noqa: S603 (arguments fixes, sans shell)
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=30, check=False
    )

    assert result.returncode == 1
    assert json.loads(result.stderr)["event"] == "process.uncaught_exception"
    assert SENTINEL not in result.stderr


# --- Corrélation ---------------------------------------------------------------------------------


def test_context_reaches_tasks_and_worker_threads_then_ends(output: Output) -> None:
    correlation, run, agent = uuid4(), uuid4(), uuid4()

    async def work() -> None:
        with correlation_context(correlation, run_id=run, agent_id=agent):
            await asyncio.gather(
                asyncio.create_task(asyncio.sleep(0)),
                asyncio.to_thread(logger.info, "worker.started"),
            )
            assert current_correlation_id() == correlation

    asyncio.run(work())

    entry = output.entry()
    assert (entry["correlation_id"], entry["run_id"], entry["agent_id"]) == (
        str(correlation),
        str(run),
        str(agent),
    )
    assert current_correlation_id() is None


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost")


@pytest.fixture
def app() -> FastAPI:
    app = create_app(api_settings(), RecordingAudit())

    @app.get("/agents/{agent_id}/test")
    async def echo(agent_id: str) -> str:
        return str(current_correlation_id())

    @app.get("/panne")
    async def fail() -> None:
        raise RuntimeError(SENTINEL)

    return app


@pytest.mark.anyio
async def test_request_gets_its_own_id_and_one_log(app: FastAPI, output: Output) -> None:
    agent = str(uuid4())
    async with _client(app) as client:
        response = await client.get(
            f"/agents/{agent}/test?search={SENTINEL}", headers={"X-Correlation-ID": SENTINEL}
        )
        other = await client.get(f"/agents/{SENTINEL}/test")

    first, second = [e for e in output.entries() if e["event"] == "http.request"]
    assert response.json() == response.headers["X-Correlation-ID"] == first["correlation_id"]
    assert other.json() == second["correlation_id"] != first["correlation_id"]
    assert (first["method"], first["route"], first["status"]) == (
        "GET",
        "/agents/{agent_id}/test",
        200,
    )
    assert (first["agent_id"], second["agent_id"]) == (agent, None)
    assert first["duration_ms"] >= 0
    assert SENTINEL not in output.getvalue()


@pytest.mark.anyio
async def test_refused_and_unknown_requests_are_logged(app: FastAPI, output: Output) -> None:
    async with _client(app) as client:
        refused = await client.get("/agents", headers={"Host": "evil.example"})
        await client.get(f"/{SENTINEL}")
        await client.get("/healthz")

    entries = [e for e in output.entries() if e["event"] == "http.request"]
    assert [(e["route"], e["status"]) for e in entries] == [(None, 403), (None, 404)]
    assert refused.headers["X-Correlation-ID"] == entries[0]["correlation_id"]
    assert SENTINEL not in output.getvalue()


@pytest.mark.anyio
async def test_unhandled_exception_is_correlated_without_its_message(
    app: FastAPI, output: Output
) -> None:
    async with _client(app) as client:
        response = await client.get("/panne")

    assert (response.status_code, response.json()["code"]) == (500, "internal_error")
    entries = [e for e in output.entries() if e["logger"] == "aicos.api.correlation"]
    assert [(e["event"], e["level"]) for e in entries] == [
        ("http.unhandled_exception", "error"),
        ("http.request", "error"),
    ]
    assert {e["correlation_id"] for e in entries} == {response.headers["X-Correlation-ID"]}
    assert entries[0]["exception"][0]["type"] == "RuntimeError"
    assert SENTINEL not in output.getvalue()
