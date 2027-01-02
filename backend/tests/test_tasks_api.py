"""API de création des tâches : validation, agent, idempotence, audit (US-020, TASK-017)."""

import asyncio
from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import TypeAdapter
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aicos.api.schemas import TaskCreate, TaskRead
from aicos.domain.agents import AgentRepository
from aicos.domain.agents.permission_admin import revoke_permission
from aicos.governance import audit as governance_audit
from tests.api_client import Api, running_api, written_logs
from tests.test_runs import ready_agent
from tests.test_tasks import make_agent

pytestmark = pytest.mark.anyio


@pytest.fixture
async def api(committing_engine: AsyncEngine, app_url: str) -> AsyncIterator[Api]:
    async with running_api(app_url) as running:
        yield running


async def post(api: Api, body: object, key: object = None) -> httpx.Response:
    return await api.client.post(
        "/tasks", json=body, headers={"Idempotency-Key": str(key or uuid4())}
    )


async def rows(engine: AsyncEngine, sql: str) -> list[dict[str, Any]]:
    async with engine.connect() as connection:
        return [dict(row) for row in (await connection.execute(text(sql))).mappings()]


async def nothing_written(engine: AsyncEngine) -> bool:
    counts = await rows(
        engine,
        "SELECT (SELECT count(*) FROM tasks) + (SELECT count(*) FROM task_events)"
        " + (SELECT count(*) FROM task_runs) + (SELECT count(*) FROM audit_log"
        " WHERE event->>'action' LIKE 'task.%') AS total",
    )
    return bool(counts[0]["total"] == 0)


# --- Création


async def test_minimal_task_starts_in_backlog(api: Api, committing_engine: AsyncEngine) -> None:
    response = await post(api, {"title": "  Trouver des prospects  "})

    assert response.status_code == 201, response.text
    task = response.json()
    assert response.headers["Location"] == f"/tasks/{task['id']}"
    assert set(task) == set(TaskRead.model_json_schema(mode="serialization")["properties"])
    expected = {
        "title": "Trouver des prospects",
        "description": None,
        "expected_deliverable": None,
        "priority": "normal",
        "due_at": None,
        "business_unit": "hq",
        "assignee_id": None,
        "status": "backlog",
        "version": 1,
        "created_by": "ceo-local",
    }
    assert {name: task[name] for name in expected} == expected
    (event,) = await rows(committing_engine, "SELECT * FROM task_events")
    assert (event["type"], event["actor"], event["source"]) == ("created", "ceo-local", "ceo")
    assert str(event["correlation_id"]) == response.headers["X-Correlation-ID"]


async def test_full_task_and_its_audit_without_content(
    api: Api, committing_engine: AsyncEngine, caplog: pytest.LogCaptureFixture
) -> None:
    response = await post(
        api,
        {
            "title": "Titre confidentiel",
            "description": "Description confidentielle",
            "expected_deliverable": "Livrable confidentiel",
            "priority": "urgent",
            "due_at": "2030-01-31T18:00:00+01:00",
        },
    )

    task = response.json()
    assert (task["priority"], task["due_at"]) == ("urgent", "2030-01-31T17:00:00Z")
    assert task["expected_deliverable"] == "Livrable confidentiel"
    (entry,) = await rows(committing_engine, "SELECT event FROM audit_log")
    event = entry["event"]
    assert (event["action"], event["actor"]) == ("task.created", "ceo-local")
    assert event["target"] == {"type": "task", "id": task["id"]}
    assert event["context"] == {"business_unit": "hq"}
    assert event["changes"] == {"state": {"before": None, "after": "backlog"}}
    assert event["changed_without_value"] == [
        "description",
        "due_at",
        "expected_deliverable",
        "priority",
        "title",
    ]
    assert "confidentiel" not in str(event) + written_logs(caplog)


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"title": " \t "}, "title"),
        ({"title": "a" * 201}, "title"),
        ({"title": "a\x00b"}, "title"),
        ({"title": None}, "title"),
        ({"description": ""}, "description"),
        ({"description": "a" * 10_001}, "description"),
        ({"expected_deliverable": "a" * 2_001}, "expected_deliverable"),
        ({"priority": "critical"}, "priority"),
        ({"due_at": "demain"}, "due_at"),
        ({"due_at": "2030-01-31T17:00:00"}, "due_at"),
        ({"due_at": "9999-12-31T23:59:59-12:00"}, "due_at"),
        ({"business_unit": "HQ !"}, "business_unit"),
        ({"assignee_id": "ada"}, "assignee_id"),
        # Posés par le backend, ou livrés par d'autres stories (US-023, US-024).
        ({"status": "completed"}, "status"),
        ({"created_by": "autre"}, "created_by"),
        ({"parent_id": str(uuid4())}, "parent_id"),
        ({"dependencies": []}, "dependencies"),
    ],
)
async def test_invalid_request_writes_nothing(
    api: Api, committing_engine: AsyncEngine, change: dict[str, object], field: str
) -> None:
    response = await post(api, {"title": "Tâche", **change})

    assert response.status_code == 422, response.text
    error = response.json()
    assert error["code"] == "validation_error"
    assert [item["field"] for item in error["fields"]] == [field]
    assert await nothing_written(committing_engine)


async def test_unknown_business_unit_is_refused(api: Api, committing_engine: AsyncEngine) -> None:
    response = await post(api, {"title": "Tâche", "business_unit": "inconnue"})
    assert (response.status_code, response.json()["code"]) == (422, "unknown_business_unit")
    assert await nothing_written(committing_engine)


# --- Avec un agent


async def test_assigned_task_gets_its_run(api: Api, committing_engine: AsyncEngine) -> None:
    async with AsyncSession(committing_engine) as session, session.begin():
        agent_id = await ready_agent(session)

    response = await post(api, {"title": "Tâche", "priority": "high", "assignee_id": str(agent_id)})

    assert response.status_code == 201, response.text
    task = response.json()
    assert (task["status"], task["assignee_id"]) == ("assigned", str(agent_id))
    (run,) = await rows(committing_engine, "SELECT * FROM task_runs")
    assert (str(run["task_id"]), run["agent_id"]) == (task["id"], agent_id)
    assert (run["status"], run["priority"]) == ("queued", 2)
    assert str(run["correlation_id"]) == response.headers["X-Correlation-ID"]
    steps = await rows(committing_engine, "SELECT to_status FROM task_events ORDER BY id")
    assert [step["to_status"] for step in steps] == ["backlog", "pending", "assigned"]
    assert api.audit.events[-1].context == {"business_unit": "hq", "agent_id": str(agent_id)}


async def test_agent_unable_to_work_blocks_the_task(
    api: Api, committing_engine: AsyncEngine
) -> None:
    async with AsyncSession(committing_engine) as session, session.begin():
        agent_id = await make_agent(session)

    response = await post(api, {"title": "Tâche", "assignee_id": str(agent_id)})

    task = response.json()
    assert (response.status_code, task["status"]) == (201, "blocked")
    assert task["status_reason"] == "Run refusé : no_active_instructions"
    assert task["status_source"] == "rule"
    assert await rows(committing_engine, "SELECT id FROM task_runs") == []
    assert api.audit.events[-1].delta["state"].after == "blocked"


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("unknown", "agent introuvable"),
        ("deleted", "agent introuvable"),
        ("disabled", "agent désactivé"),
        ("other_unit", "permission `tasks.read` absente sur cette Business Unit"),
        ("revoked", "permission `tasks.read` absente sur cette Business Unit"),
    ],
)
async def test_unassignable_agent_refuses_the_whole_creation(
    api: Api, committing_engine: AsyncEngine, case: str, message: str
) -> None:
    async with AsyncSession(committing_engine) as session, session.begin():
        agents = AgentRepository(session)
        unit = "sales" if case == "other_unit" else "hq"
        agent_id = await make_agent(session, unit=unit)
        if case == "unknown":
            agent_id = uuid4()
        elif case == "deleted":
            await agents.soft_delete(agent_id, actor="ceo-local", reason="Fin.")
        elif case == "disabled":
            await agents.disable(agent_id, actor="ceo-local", reason="Pause.")
        elif case == "revoked":
            permission_id = await session.scalar(text("SELECT id FROM agent_permissions"))
            assert isinstance(permission_id, UUID)
            await revoke_permission(
                session, agent_id, permission_id, actor="ceo-local", reason="Fin."
            )

    response = await post(api, {"title": "Tâche", "assignee_id": str(agent_id)})

    assert (response.status_code, response.json()["code"]) == (422, "invalid_assignee")
    assert response.json()["fields"] == [{"field": "assignee_id", "message": message}]
    assert await nothing_written(committing_engine)


# --- Idempotence


async def test_repeated_request_returns_the_same_task(
    api: Api, committing_engine: AsyncEngine
) -> None:
    key = uuid4()
    body = {"title": "Tâche", "due_at": "2030-01-31T18:00:00+01:00"}
    first = await post(api, body, key)
    # Même demande, écrite autrement : valeurs par défaut explicites, autre fuseau.
    second = await post(api, {**body, "due_at": "2030-01-31T17:00:00Z", "priority": "normal"}, key)

    assert (first.status_code, second.status_code) == (201, 200)
    assert second.json() == first.json()
    assert second.headers["Location"] == first.headers["Location"]
    assert len(await rows(committing_engine, "SELECT id FROM task_events")) == 1
    assert len(api.audit.events) == 1


async def test_repeated_request_ignores_what_happened_since(
    api: Api, committing_engine: AsyncEngine
) -> None:
    """La réponse perdue d'une création réussie reste récupérable, même si l'agent a changé."""
    async with AsyncSession(committing_engine) as session, session.begin():
        agent_id = await ready_agent(session)
    key, body = uuid4(), {"title": "Tâche", "assignee_id": str(agent_id)}
    first = await post(api, body, key)
    async with AsyncSession(committing_engine) as session, session.begin():
        await AgentRepository(session).disable(agent_id, actor="ceo-local", reason="Pause.")

    second = await post(api, body, key)

    assert (second.status_code, second.json()["id"]) == (200, first.json()["id"])
    assert len(await rows(committing_engine, "SELECT id FROM task_runs")) == 1


async def test_key_reused_for_another_request_is_a_conflict(
    api: Api, committing_engine: AsyncEngine
) -> None:
    key = uuid4()
    await post(api, {"title": "Une"}, key)
    response = await post(api, {"title": "Autre"}, key)
    assert (response.status_code, response.json()["code"]) == (409, "idempotency_key_reused")
    assert len(await rows(committing_engine, "SELECT id FROM tasks")) == 1


async def test_refused_request_does_not_consume_its_key(api: Api) -> None:
    key = uuid4()
    refused = await post(api, {"title": "Tâche", "assignee_id": str(uuid4())}, key)
    assert refused.status_code == 422
    assert (await post(api, {"title": "Tâche"}, key)).status_code == 201


@pytest.mark.parametrize("headers", [{}, {"Idempotency-Key": "abc"}])
async def test_key_is_required(api: Api, headers: dict[str, str]) -> None:
    response = await api.client.post("/tasks", json={"title": "Tâche"}, headers=headers)
    assert response.status_code == 422
    assert [item["field"] for item in response.json()["fields"]] == ["Idempotency-Key"]


async def test_simultaneous_requests_create_one_task(
    api: Api, committing_engine: AsyncEngine
) -> None:
    async with AsyncSession(committing_engine) as session, session.begin():
        agent_id = await ready_agent(session)
    key, body = uuid4(), {"title": "Tâche", "assignee_id": str(agent_id)}

    responses = await asyncio.gather(*(post(api, body, key) for _ in range(8)))

    assert sorted(response.status_code for response in responses) == [200] * 7 + [201]
    assert len({response.json()["id"] for response in responses}) == 1
    assert len(await rows(committing_engine, "SELECT id FROM task_runs")) == 1


# --- Atomicité et contrat


@pytest.mark.parametrize("broken", ["event", "audit"])
async def test_creation_is_entirely_recorded_or_not_at_all(
    api: Api, committing_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch, broken: str
) -> None:
    async def fail(*_: object, **__: object) -> None:
        raise RuntimeError("écriture impossible")

    if broken == "event":
        monkeypatch.setattr("aicos.domain.tasks.repository.TaskRepository._record", fail)
    else:
        monkeypatch.setattr(governance_audit, "append", fail)

    response = await post(api, {"title": "Tâche"})

    assert (response.status_code, response.json()["code"]) == (500, "internal_error")
    assert await nothing_written(committing_engine)


def test_examples_are_valid() -> None:
    for example in TaskCreate.model_json_schema()["examples"]:
        TypeAdapter(TaskCreate).validate_python(example)
