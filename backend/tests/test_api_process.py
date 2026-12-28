"""API lancée comme en production (``aicos-api``, donc uvicorn) : sortie réelle de l'audit."""

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

from tests.api_client import payload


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
async def test_audit_is_written_once_on_stdout(migrated_url: str, tmp_path: Path) -> None:
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    stdout, stderr = tmp_path / "stdout", tmp_path / "stderr"
    with stdout.open("w") as out, stderr.open("w") as err:
        process = subprocess.Popen(
            [sys.executable, "-m", "aicos.api"],
            env={**os.environ, "AICOS_DATABASE_URL": migrated_url, "AICOS_API_PORT": str(port)},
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

    lines = [line for line in stdout.read_text().splitlines() if '"audit"' in line]
    events = [json.loads(line) for line in lines]
    assert [(event["action"], event["version"]) for event in events] == [
        ("agent.created", 1),
        ("agent.updated", 2),
    ]
    assert {event["target"]["id"] for event in events} == {created["id"]}
    assert events[1]["delta"] == {"job_title": {"before": "COO", "after": "CTO"}}
    assert '"audit"' not in stderr.read_text()
    assert "Application shutdown complete" in stderr.read_text()
