"""Permissions sur PostgreSQL : catalogue, attribution, contrôle, escalade (TS-036, TASK-050 à
TASK-053)."""

import ast
import asyncio
import subprocess
import sys
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aicos.domain.agents import (
    AgentNotFoundError,
    AgentRepository,
    PermissionAlreadyGrantedError,
    PermissionAlreadyRevokedError,
    PermissionNotFoundError,
)
from aicos.domain.agents.ids import uuid7
from aicos.domain.agents.permission_admin import grant_permission, revoke_permission
from aicos.domain.agents.permissions import (
    ACTING_STATUSES,
    DecisionReason,
    PermissionRecord,
    authorize,
    list_permissions,
)
from aicos.governance.capabilities import CATALOG, Capability
from tests.api_client import DELETION, Api, payload, running_api
from tests.postgres import BACKEND, LIVE_WORKER

pytestmark = pytest.mark.anyio

CEO = "ceo-local"
READ = Capability.TASKS_READ


@pytest.fixture
async def agent_id(repo: AgentRepository, session: AsyncSession) -> UUID:
    """Agent en train d'agir : seules ses permissions décident du résultat."""
    agent_id = (await repo.create(payload())).id
    await session.execute(LIVE_WORKER)
    await set_status(session, agent_id, "working")
    return agent_id


@pytest.fixture
async def api(committing_engine: AsyncEngine, app_url: str) -> AsyncIterator[Api]:
    async with running_api(app_url) as running:
        yield running


async def set_status(session: AsyncSession, agent_id: UUID, status: str) -> None:
    await session.execute(
        text("UPDATE agents SET status = :status WHERE id = :id"),
        {"status": status, "id": agent_id},
    )


async def grant(
    session: AsyncSession,
    agent_id: UUID,
    capability: Capability = READ,
    business_unit: str = "sales",
) -> PermissionRecord:
    return await grant_permission(
        session, agent_id, capability, business_unit, actor=CEO, reason="Besoin validé."
    )


async def revoke(session: AsyncSession, permission: PermissionRecord) -> PermissionRecord:
    return await revoke_permission(
        session, permission.agent_id, permission.id, actor=CEO, reason="Plus utile."
    )


async def decide(
    session: AsyncSession, agent_id: UUID, capability: str = READ, business_unit: str = "sales"
) -> DecisionReason:
    decision = await authorize(session, agent_id, capability, business_unit)
    assert decision.allowed is (decision.reason is DecisionReason.GRANTED)
    return decision.reason


# --- Catalogue (TASK-050)


def test_catalog_is_exactly_the_approved_one() -> None:
    """Toute capacité ajoutée doit passer par ce test, donc par une revue de sécurité."""
    assert {item.value: info.risk.value for item, info in CATALOG.items()} == {
        "tasks.read": "low",
        "tasks.create": "medium",
        "tasks.retry": "medium",
        "memory.read": "low",
        "approvals.request": "low",
    }
    assert set(CATALOG) == set(Capability)


# --- Refus par défaut et contrôle (CA1, CA4)


async def test_new_agent_can_do_nothing(session: AsyncSession, agent_id: UUID) -> None:
    assert await list_permissions(session, agent_id, limit=10, history=True) == []
    for capability in Capability:
        assert await decide(session, agent_id, capability) is DecisionReason.NOT_GRANTED


async def test_grant_covers_one_agent_one_capability_one_scope(
    session: AsyncSession, repo: AgentRepository, agent_id: UUID
) -> None:
    other = (await repo.create(payload("Bob"))).id
    await set_status(session, other, "working")
    await grant(session, agent_id)

    assert await decide(session, agent_id) is DecisionReason.GRANTED
    assert await decide(session, agent_id, business_unit="finance") is DecisionReason.OUT_OF_SCOPE
    assert await decide(session, agent_id, Capability.TASKS_CREATE) is DecisionReason.NOT_GRANTED
    assert await decide(session, other) is DecisionReason.NOT_GRANTED


@pytest.mark.parametrize("scope", ["", "*", "%", "all", "Sales", "sales\n", "sales ", "sal\x00es"])
async def test_no_wildcard_scope(session: AsyncSession, agent_id: UUID, scope: str) -> None:
    await grant(session, agent_id)

    assert await decide(session, agent_id, business_unit=scope) is DecisionReason.OUT_OF_SCOPE


@pytest.mark.parametrize("capability", ["", "*", "tasks", "tasks.*", "TASKS.READ", "budget.write"])
async def test_unknown_capability_is_refused(
    session: AsyncSession, agent_id: UUID, capability: str
) -> None:
    await grant(session, agent_id)

    assert await decide(session, agent_id, capability) is DecisionReason.UNKNOWN_CAPABILITY


async def test_capability_removed_from_the_catalog_is_no_longer_effective(
    session: AsyncSession, agent_id: UUID
) -> None:
    await session.execute(
        text(
            "INSERT INTO agent_permissions"
            " (id, agent_id, capability, business_unit, granted_by, grant_reason)"
            " VALUES (gen_random_uuid(), :id, 'old.capability', 'sales', 'ceo-local', 'Ancien.')"
        ),
        {"id": agent_id},
    )

    assert await decide(session, agent_id, "old.capability") is DecisionReason.UNKNOWN_CAPABILITY
    assert await list_permissions(session, agent_id, limit=10) == []
    assert len(await list_permissions(session, agent_id, limit=10, history=True)) == 1


@pytest.mark.parametrize(
    "status", ["idle", "thinking", "working", "waiting", "blocked", "error", "offline"]
)
async def test_only_an_acting_agent_is_allowed(
    session: AsyncSession, agent_id: UUID, status: str
) -> None:
    await grant(session, agent_id)
    await set_status(session, agent_id, status)

    allowed = await decide(session, agent_id) is DecisionReason.GRANTED

    assert allowed is (status in {"thinking", "working"})
    assert {"thinking", "working"} == ACTING_STATUSES


async def test_agent_without_live_worker_is_refused(session: AsyncSession, agent_id: UUID) -> None:
    await grant(session, agent_id)
    await session.execute(text("DELETE FROM workers"))

    assert await decide(session, agent_id) is DecisionReason.AGENT_NOT_ACTING


async def test_deleted_or_unknown_agent(
    session: AsyncSession, repo: AgentRepository, agent_id: UUID
) -> None:
    permission = await grant(session, agent_id)
    await repo.soft_delete(agent_id, **DELETION)

    for unknown in (agent_id, uuid7()):
        assert await decide(session, unknown) is DecisionReason.AGENT_NOT_FOUND
        with pytest.raises(AgentNotFoundError):
            await grant(session, unknown, Capability.TASKS_CREATE)
        with pytest.raises(AgentNotFoundError):
            await list_permissions(session, unknown, limit=10)
    with pytest.raises(AgentNotFoundError):
        await revoke(session, permission)


# --- Attribution et révocation (TASK-051)


async def test_revocation_applies_at_once_and_is_kept(
    session: AsyncSession, agent_id: UUID
) -> None:
    permission = await grant(session, agent_id)
    revoked = await revoke(session, permission)

    assert await decide(session, agent_id) is DecisionReason.REVOKED
    assert await list_permissions(session, agent_id, limit=10) == []
    assert await list_permissions(session, agent_id, limit=10, history=True) == [revoked]
    assert (revoked.granted_by, revoked.grant_reason) == (CEO, "Besoin validé.")
    assert (revoked.revoked_by, revoked.revoke_reason) == (CEO, "Plus utile.")
    assert revoked.revoked_at is not None
    assert revoked.revoked_at >= revoked.granted_at
    with pytest.raises(PermissionAlreadyRevokedError):
        await revoke(session, permission)

    again = await grant(session, agent_id)
    assert again.id != permission.id
    assert await decide(session, agent_id) is DecisionReason.GRANTED


async def test_same_permission_twice_is_refused(session: AsyncSession, agent_id: UUID) -> None:
    await grant(session, agent_id)
    with pytest.raises(PermissionAlreadyGrantedError):
        await grant(session, agent_id)
    await grant(session, agent_id, business_unit="finance")


async def test_permission_of_another_agent_cannot_be_revoked(
    session: AsyncSession, repo: AgentRepository, agent_id: UUID
) -> None:
    permission = await grant(session, agent_id)
    other = (await repo.create(payload("Bob"))).id

    for target, permission_id in ((other, permission.id), (agent_id, uuid7())):
        with pytest.raises(PermissionNotFoundError):
            await revoke_permission(session, target, permission_id, actor=CEO, reason="Non.")
    assert await decide(session, agent_id) is DecisionReason.GRANTED


async def test_concurrent_writes_give_one_winner(committing_engine: AsyncEngine) -> None:
    async with AsyncSession(committing_engine) as session, session.begin():
        agent_id = (await AgentRepository(session).create(payload())).id

    async def attempt(permission: PermissionRecord | None) -> PermissionRecord:
        async with AsyncSession(committing_engine) as session, session.begin():
            if permission is None:
                return await grant(session, agent_id)
            return await revoke(session, permission)

    async def race(permission: PermissionRecord | None, loser: type[Exception]) -> PermissionRecord:
        results = await asyncio.gather(
            *(attempt(permission) for _ in range(6)), return_exceptions=True
        )
        [won] = [result for result in results if isinstance(result, PermissionRecord)]
        assert sum(isinstance(result, loser) for result in results) == 5
        return won

    granted = await race(None, PermissionAlreadyGrantedError)
    await race(granted, PermissionAlreadyRevokedError)


# --- La base refuse aussi ce que l'application ne fait pas


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE agent_permissions SET capability = 'tasks.create'",
        "UPDATE agent_permissions SET business_unit = 'finance'",
        "UPDATE agent_permissions SET grant_reason = 'Autre.'",
        "UPDATE agent_permissions SET business_unit = 'finance', revoked_at = now() + '1 hour',"
        " revoked_by = 'x', revoke_reason = 'x'",
        "DELETE FROM agent_permissions",
        "UPDATE agent_permissions SET revoked_at = now() + '1 hour'",
        "UPDATE agent_permissions SET revoked_at = '2020-01-01', revoked_by = 'x',"
        " revoke_reason = 'x'",
        "INSERT INTO agent_permissions"
        " (id, agent_id, capability, business_unit, granted_by, grant_reason)"
        " SELECT gen_random_uuid(), agent_id, capability, business_unit, granted_by, grant_reason"
        " FROM agent_permissions",
        "INSERT INTO agent_permissions"
        " (id, agent_id, capability, business_unit, granted_by, grant_reason)"
        " SELECT gen_random_uuid(), agent_id, capability, '*', granted_by, grant_reason"
        " FROM agent_permissions",
    ],
)
async def test_database_refuses_tampering(
    session: AsyncSession, agent_id: UUID, statement: str
) -> None:
    await grant(session, agent_id)
    with pytest.raises(IntegrityError):
        await session.execute(text(statement))


async def test_a_revocation_cannot_be_undone(session: AsyncSession, agent_id: UUID) -> None:
    await revoke(session, await grant(session, agent_id))
    with pytest.raises(IntegrityError):
        await session.execute(
            text(
                "UPDATE agent_permissions"
                " SET revoked_at = NULL, revoked_by = NULL, revoke_reason = NULL"
            )
        )


# --- Escalade : l'écriture est hors de portée du runtime (CA2, CA3, TASK-053)


def _imports_admin(path: Path) -> bool:
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom):
            names = [node.module or "", *(alias.name for alias in node.names)]
        elif isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        else:
            continue
        if any(name.split(".")[-1] == "permission_admin" for name in names):
            return True
    return False


def test_only_the_api_route_can_write_permissions() -> None:
    source = BACKEND / "src"
    importers = {
        str(path.relative_to(source)) for path in source.rglob("*.py") if _imports_admin(path)
    }
    assert importers == {"aicos/api/permissions.py"}


def test_worker_never_loads_the_write_module() -> None:
    code = (
        "import sys, aicos.worker.loop, aicos.worker.heartbeat, aicos.domain.agents.permissions;"
        "print(*[m for m in sys.modules if m.startswith('aicos.api') or 'permission_admin' in m])"
    )
    result = subprocess.run(  # noqa: S603 (arguments fixes, sans shell)
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=30, check=False
    )
    assert (result.returncode, result.stdout.strip()) == (0, ""), result.stderr


@pytest.mark.parametrize("field", ["permissions", "capabilities"])
async def test_profile_cannot_carry_permissions(api: Api, field: str) -> None:
    agent = await api.create()
    value = [{"capability": "tasks.read", "business_unit": "sales"}]

    created = await api.client.post("/agents", json=payload("Bob", **{field: value}))
    patched = await api.patch(agent["id"], 1, **{field: value})

    assert (created.status_code, patched.status_code) == (422, 422)
    assert (await api.client.get(f"/agents/{agent['id']}/permissions")).json()["items"] == []


# --- API et audit (CA5, US-015 CA6)

GRANT = {"capability": "tasks.read", "business_unit": "sales", "reason": "Besoin validé."}


async def test_grant_check_and_revoke_through_the_api(api: Api) -> None:
    agent = await api.create()
    url = f"/agents/{agent['id']}/permissions"
    api.audit.events.clear()

    granted = await api.client.post(url, json=GRANT)
    assert granted.status_code == 201
    permission = granted.json()
    duplicate = await api.client.post(url, json=GRANT)
    assert (duplicate.status_code, duplicate.json()["code"]) == (409, "permission_already_granted")
    assert (await api.client.get(url)).json() == {"items": [permission], "next_cursor": None}

    # Accordée, mais l'agent n'est pas en train d'agir.
    query = {"capability": "tasks.read", "business_unit": "sales"}
    check = await api.client.get(f"{url}/check", params=query)
    assert check.json() == {"allowed": False, "reason": "agent_not_acting"}

    revoke_url = f"{url}/{permission['id']}/revoke"
    revoked = await api.client.post(revoke_url, json={"reason": "Plus utile."})
    assert revoked.status_code == 200
    again = await api.client.post(revoke_url, json={"reason": "Encore."})
    assert (again.status_code, again.json()["code"]) == (409, "permission_already_revoked")
    assert (await api.client.get(url)).json()["items"] == []
    history = await api.client.get(url, params={"history": "true"})
    assert history.json()["items"] == [revoked.json()]
    check = await api.client.get(f"{url}/check", params=query)
    assert check.json() == {"allowed": False, "reason": "revoked"}

    # Seules les deux écritures validées sont auditées, avec l'avant, l'après et le motif.
    first, second = api.audit.events
    context = {"agent_id": agent["id"], "capability": "tasks.read", "business_unit": "sales"}
    assert (first.action, second.action) == ("agent.permission_granted", "agent.permission_revoked")
    for event in (first, second):
        assert (event.actor, str(event.target.id)) == (CEO, permission["id"])
        assert event.context == context
    assert (first.version, first.reason) == (1, "Besoin validé.")
    assert set(first.delta) == {"state", "capability", "business_unit"}
    assert (second.version, second.reason) == (2, "Plus utile.")
    assert {name: (c.before, c.after) for name, c in second.delta.items()} == {
        "state": ("granted", "revoked")
    }


@pytest.mark.parametrize(
    "changes",
    [
        {"capability": "budget.write"},
        {"capability": "*"},
        {"business_unit": "*"},
        {"business_unit": None},
        {"business_unit": ["sales", "finance"]},
        {"reason": "  "},
        {"reason": "x" * 501},
        {"granted_by": "ceo-local"},
        {"actor": "ceo-local"},
        {"agent_id": str(uuid7())},
        {"revoked_at": None},
    ],
    ids=str,
)
async def test_forged_grant_is_refused(api: Api, changes: dict[str, Any]) -> None:
    agent = await api.create()
    api.audit.events.clear()

    response = await api.client.post(
        f"/agents/{agent['id']}/permissions", json={**GRANT, **changes}
    )

    assert (response.status_code, response.json()["code"]) == (422, "validation_error")
    assert (await api.client.get(f"/agents/{agent['id']}/permissions")).json()["items"] == []
    assert api.audit.events == []


async def test_unknown_agent_or_permission(api: Api) -> None:
    agent = await api.create()
    query = {"capability": "tasks.read", "business_unit": "sales"}
    unknown = f"/agents/{uuid7()}/permissions"
    reason = {"reason": "Non."}

    for response, code in (
        (await api.client.get(unknown), "agent_not_found"),
        (await api.client.post(unknown, json=GRANT), "agent_not_found"),
        (await api.client.get(f"{unknown}/check", params=query), "agent_not_found"),
        (await api.client.post(f"{unknown}/{uuid7()}/revoke", json=reason), "agent_not_found"),
        (
            await api.client.post(
                f"/agents/{agent['id']}/permissions/{uuid7()}/revoke", json=reason
            ),
            "permission_not_found",
        ),
    ):
        assert (response.status_code, response.json()["code"]) == (404, code)


async def test_pagination_and_catalog(api: Api) -> None:
    agent = await api.create()
    url = f"/agents/{agent['id']}/permissions"
    created = [
        (await api.client.post(url, json={**GRANT, "business_unit": unit})).json()["id"]
        for unit in ("sales", "finance", "legal")
    ]

    first = (await api.client.get(url, params={"limit": 2})).json()
    second = (await api.client.get(url, params={"limit": 2, "cursor": first["next_cursor"]})).json()

    assert len(first["items"]) == 2
    assert second["next_cursor"] is None
    listed = [item["id"] for item in first["items"] + second["items"]]
    assert listed == sorted(created, reverse=True)

    catalog = (await api.client.get("/capabilities")).json()
    assert [item["id"] for item in catalog] == [item.value for item in Capability]
    assert {item["scope"] for item in catalog} == {"business_unit"}
