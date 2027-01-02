"""Application réelle et client HTTP pour les tests de l'API agents (TS-029)."""

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass, field
from typing import Any
from unittest.mock import patch

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession

from aicos.api import create_app
from aicos.config import ApiSettings, NetworkMode
from aicos.governance import audit as governance_audit
from aicos.governance.audit import AuditEvent
from aicos.governance.audit_chain import Checkpoint
from aicos.logs import json_formatter

DELETION = {"actor": "ceo-local", "reason": "Plus utile."}
ALL_INTERFACES = "0.0.0.0"  # noqa: S104 : valeur que les tests font refuser ou accepter


@dataclass
class RecordingAudit:
    """Garde les événements confiés à l'audit, avant les règles de conservation."""

    events: list[AuditEvent] = field(default_factory=list)

    @contextmanager
    def listen(self) -> Iterator[None]:
        append = governance_audit.append

        async def record(session: AsyncSession, event: AuditEvent) -> Checkpoint:
            entry = await append(session, event)
            self.events.append(event)
            return entry

        with patch.object(governance_audit, "append", record):
            yield


@dataclass
class Api:
    client: httpx.AsyncClient
    audit: RecordingAudit

    async def create(self, name: str = "Ada", **overrides: object) -> dict[str, Any]:
        response = await self.client.post("/agents", json=payload(name, **overrides))
        assert response.status_code == 201, response.text
        body: dict[str, Any] = response.json()
        return body

    async def patch(self, agent_id: str, version: int, **changes: object) -> httpx.Response:
        return await self.client.patch(
            f"/agents/{agent_id}", json={"expected_version": version, **changes}
        )


def written_logs(caplog: pytest.LogCaptureFixture) -> str:
    """Les logs tels qu'ils sortent en production, champs compris (TS-070)."""
    formatter = json_formatter("api", "test")
    return "\n".join(formatter.format(record) for record in caplog.records)


def payload(name: str = "Ada", **overrides: object) -> dict[str, object]:
    return {
        "name": name,
        "job_title": "COO",
        "level": "executive",
        "description": "Coordonne.",
        **overrides,
    }


def api_settings(database_url: str = "postgresql://user:pw@localhost:5432/aicos") -> ApiSettings:
    return ApiSettings(network_mode=NetworkMode.LOCAL, database_url=SecretStr(database_url))


@asynccontextmanager
async def running_api(database_url: str) -> AsyncIterator[Api]:
    """Démarre l'application (lifespan compris) ; une erreur 500 est rendue, pas levée."""
    audit = RecordingAudit()
    app = create_app(api_settings(database_url))
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://localhost") as client,
    ):
        with audit.listen():
            yield Api(client, audit)
