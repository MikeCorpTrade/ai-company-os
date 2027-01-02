"""API lancée comme en production (``aicos-api``, donc uvicorn) : audit en base et logs réels."""

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text

from aicos.db import create_engine
from tests.api_client import ALL_INTERFACES, payload


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


def _wait_until_ready(base_url: str) -> None:
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        try:
            if httpx.get(f"{base_url}/healthz").status_code == 200:
                return
        except httpx.TransportError:
            time.sleep(0.05)
    pytest.fail("L'API n'a pas démarré")


@pytest.mark.usefixtures("committing_engine")
@pytest.mark.anyio
async def test_audit_goes_to_the_database_and_not_to_the_logs(app_url: str, tmp_path: Path) -> None:
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    stdout, stderr = tmp_path / "stdout", tmp_path / "stderr"
    with stdout.open("w") as out, stderr.open("w") as err:
        process = subprocess.Popen(
            [sys.executable, "-m", "aicos.api"],
            env={
                **os.environ,
                "AICOS_NETWORK_MODE": "local",
                "AICOS_DATABASE_URL": app_url,
                "AICOS_API_PORT": str(port),
            },
            stdout=out,
            stderr=err,
        )
        try:
            _wait_until_ready(base_url)
            created = httpx.post(f"{base_url}/agents", json=payload("Ada\n{}")).json()
            url = f"{base_url}/agents/{created['id']}"
            changes = {"expected_version": 1, "job_title": "CTO"}
            assert httpx.patch(url, json=changes).status_code == 200
            assert httpx.patch(url, json=changes).status_code == 409
        finally:
            process.terminate()
            process.wait(timeout=10)

    engine = create_engine(app_url, pooled=False)
    async with engine.connect() as connection:
        events = list(await connection.scalars(text("SELECT event FROM audit_log ORDER BY seq")))
    await engine.dispose()
    assert [(event["action"], event["version"]) for event in events] == [
        ("agent.created", 1),
        ("agent.updated", 2),
    ]
    assert {event["target"]["id"] for event in events} == {created["id"]}
    assert stdout.read_text() == ""
    logs = [json.loads(line) for line in stderr.read_text().splitlines()]
    assert all(log["service"] == "api" for log in logs)
    assert "Application shutdown complete." in [log.get("message") for log in logs]
    # L'audit et le log de la requête portent le même identifiant (TS-070).
    requests = [log for log in logs if log["event"] == "http.request"]
    assert [log["status"] for log in requests] == [201, 200, 409]
    assert [log["correlation_id"] for log in requests[:2]] == [
        event["correlation_id"] for event in events
    ]


@pytest.mark.parametrize(
    ("network", "reason"),
    [
        ({}, "network_mode"),
        ({"AICOS_NETWORK_MODE": "auto"}, "network_mode"),
        ({"AICOS_NETWORK_MODE": "local", "AICOS_API_HOST": ALL_INTERFACES}, "écoute locale"),
    ],
)
def test_startup_fails_without_a_safe_network_mode(
    network: dict[str, str], reason: str, tmp_path: Path
) -> None:
    """TS-014, CA1 : le processus s'arrête, et le message ne contient pas l'URL de la base."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("AICOS_")}
    env |= {"AICOS_DATABASE_URL": "postgresql://user:s3cr3t@localhost/aicos", **network}

    result = subprocess.run(
        [sys.executable, "-m", "aicos.api"],
        env=env,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )

    assert result.returncode != 0
    assert reason in result.stderr
    assert "s3cr3t" not in result.stdout + result.stderr
