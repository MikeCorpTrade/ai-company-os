"""API agents sur PostgreSQL réel (TS-029, TASK-072 à TASK-075)."""

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aicos.api.app import MAX_BODY_BYTES
from aicos.domain.agents import AgentRepository
from aicos.governance import audit_chain
from tests.api_client import DELETION, Api, payload, running_api, written_logs
from tests.postgres import LIVE_WORKER

pytestmark = pytest.mark.anyio

SENTINEL = "valeur-recue-a-ne-pas-renvoyer"
ERROR_KEYS = {"code", "message", "fields", "current_version"}


@pytest.fixture
async def api(committing_engine: AsyncEngine, app_url: str) -> AsyncIterator[Api]:
    async with running_api(app_url) as running:
        yield running


def assert_error(response: httpx.Response, status: int, code: str) -> dict[str, Any]:
    assert response.status_code == status, response.text
    body: dict[str, Any] = response.json()
    assert set(body) == ERROR_KEYS
    assert body["code"] == code
    assert SENTINEL not in response.text
    return body


def fields(body: dict[str, Any]) -> dict[str | None, str]:
    return {error["field"]: error["message"] for error in body["fields"]}


async def count(engine: AsyncEngine) -> int:
    async with engine.connect() as connection:
        return await connection.scalar(text("SELECT count(*) FROM agents")) or 0


async def soft_delete(engine: AsyncEngine, agent_id: str) -> None:
    async with AsyncSession(engine) as session, session.begin():
        await AgentRepository(session).soft_delete(UUID(agent_id), **DELETION)


async def set_status(engine: AsyncEngine, agent_id: str, status: str) -> None:
    async with engine.begin() as connection:
        await connection.execute(LIVE_WORKER)
        await connection.execute(
            text("UPDATE agents SET status = :status WHERE id = :id"),
            {"status": status, "id": UUID(agent_id)},
        )


# --- POST -------------------------------------------------------------------------------------


async def test_create_returns_201_and_an_offline_agent(api: Api) -> None:
    response = await api.client.post("/agents", json=payload(department="strategy"))

    assert response.status_code == 201
    agent = response.json()
    assert UUID(agent["id"]).version == 7
    assert response.headers["location"] == f"/agents/{agent['id']}"
    assert (agent["status"], agent["version"], agent["deleted_at"]) == ("offline", 1, None)
    assert (await api.client.get(f"/agents/{agent['id']}")).json() == agent


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"name": "  "}, "name"),
        ({"name": None}, "name"),
        ({"name": SENTINEL * 10}, "name"),
        ({"job_title": 12345678}, "job_title"),
        ({"level": SENTINEL}, "level"),
        ({"department": f"{SENTINEL} !"}, "department"),
        ({"description": f"{SENTINEL}\x00"}, "description"),
        ({"description": f"{SENTINEL}\ud800"}, "description"),
        ({"avatar": f"https://{SENTINEL}/a.png"}, "avatar"),
        ({"responsibilities": ["ok", ""]}, "responsibilities.1"),
        ({"objectives": ["x"] * 51}, "objectives"),
        ({"objectives": SENTINEL}, "objectives"),
        ({"supervisor_id": SENTINEL}, "supervisor_id"),
        ({"api_key": SENTINEL}, "api_key"),
        ({"id": SENTINEL}, "id"),
        ({"status": "working"}, "status"),
        ({"version": 7}, "version"),
        ({"deleted_at": SENTINEL}, "deleted_at"),
        ({"model_config_id": SENTINEL}, "model_config_id"),
        ({"permissions": [SENTINEL]}, "permissions"),
    ],
)
async def test_invalid_create_is_422_without_write_nor_audit(
    api: Api, engine: AsyncEngine, overrides: dict[str, object], field: str
) -> None:
    response = await api.client.post(
        "/agents",
        content=json.dumps(payload() | overrides),
        headers={"content-type": "application/json"},
    )

    assert set(fields(assert_error(response, 422, "validation_error"))) == {field}
    assert await count(engine) == 0
    assert api.audit.events == []


async def test_missing_fields_are_all_reported_in_french(api: Api) -> None:
    body = assert_error(await api.client.post("/agents", json={}), 422, "validation_error")

    assert fields(body) == dict.fromkeys(
        ("name", "job_title", "level", "description"), "champ obligatoire"
    )


async def test_reasons_are_in_french_with_schema_limits(api: Api) -> None:
    response = await api.client.post("/agents", json=payload("x" * 121, level="boss", avatar="//"))

    assert fields(assert_error(response, 422, "validation_error")) == {
        "name": "120 caractères au maximum",
        "level": "valeurs autorisées : 'executive', 'lead' ou 'specialist'",
        "avatar": "format invalide",
    }


async def test_name_already_taken_is_409(api: Api, engine: AsyncEngine) -> None:
    await api.create("Ada")

    body = assert_error(
        await api.client.post("/agents", json=payload("ADA")), 409, "agent_name_taken"
    )

    assert set(fields(body)) == {"name"}
    assert await count(engine) == 1
    assert len(api.audit.events) == 1


async def test_unknown_or_deleted_supervisor_is_422(api: Api, engine: AsyncEngine) -> None:
    deleted = await api.create("Partie")
    await soft_delete(engine, deleted["id"])
    api.audit.events.clear()

    for supervisor_id in (str(uuid4()), deleted["id"]):
        response = await api.client.post("/agents", json=payload(supervisor_id=supervisor_id))
        assert set(fields(assert_error(response, 422, "invalid_supervisor"))) == {"supervisor_id"}
        assert supervisor_id not in response.text
    assert api.audit.events == []


# --- Corps de requête ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "content_type",
    [
        None,
        "text/plain",
        "text/plain; application/json",
        "application/x-www-form-urlencoded",
        "multipart/form-data; boundary=x",
        "application/merge-patch+json",
    ],
)
async def test_writes_accept_only_json(
    api: Api, engine: AsyncEngine, content_type: str | None
) -> None:
    agent = await api.create()
    headers = {} if content_type is None else {"content-type": content_type}

    created = await api.client.post(
        "/agents", content=json.dumps(payload("Intrus")), headers=headers
    )
    patched = await api.client.patch(
        f"/agents/{agent['id']}",
        content=json.dumps({"expected_version": 1, "name": "Intrus"}),
        headers=headers,
    )

    assert_error(created, 415, "unsupported_media_type")
    assert_error(patched, 415, "unsupported_media_type")
    assert await count(engine) == 1
    assert (await api.client.get(f"/agents/{agent['id']}")).json() == agent


async def test_json_with_charset_is_accepted(api: Api) -> None:
    response = await api.client.post(
        "/agents",
        content=json.dumps(payload()),
        headers={"content-type": "Application/JSON; charset=utf-8"},
    )

    assert response.status_code == 201


async def test_no_cors_header_is_ever_sent(api: Api) -> None:
    origin = {"origin": "https://tiers.example", "access-control-request-method": "POST"}

    for response in (
        await api.client.options("/agents", headers=origin),
        await api.client.get("/agents", headers=origin),
        await api.client.post("/agents", json=payload(), headers=origin),
    ):
        assert not [name for name in response.headers if name.startswith("access-control-")]


@pytest.mark.parametrize(
    ("content", "status", "code"),
    [
        (f'{{"name": "{SENTINEL}"'.encode(), 422, "validation_error"),
        (f'"{SENTINEL}"'.encode(), 422, "validation_error"),
        (b"", 422, "validation_error"),
        (b"null", 422, "validation_error"),
        (b'{"name": "\xff"}', 400, "bad_request"),
        (b"[" * 200_000, 400, "bad_request"),
        (b'{"\\ud800": 1}', 422, "validation_error"),
        (b'{"name": NaN}', 422, "validation_error"),
    ],
    ids=["tronqué", "texte", "vide", "null", "utf-8", "imbriqué", "clé", "nan"],
)
async def test_unreadable_bodies_have_the_same_error_shape(
    api: Api, content: bytes, status: int, code: str
) -> None:
    response = await api.client.post(
        "/agents", content=content, headers={"content-type": "application/json"}
    )

    assert_error(response, status, code)


async def test_body_size_is_bounded(api: Api) -> None:
    async def chunks() -> AsyncIterator[bytes]:
        for _ in range(MAX_BODY_BYTES // 65536 + 1):
            yield b" " * 65536

    json_type = {"content-type": "application/json"}
    announced = await api.client.post(
        "/agents", content=b" " * (MAX_BODY_BYTES + 1), headers=json_type
    )
    streamed = await api.client.post("/agents", content=chunks(), headers=json_type)

    assert_error(announced, 413, "payload_too_large")
    assert_error(streamed, 413, "payload_too_large")


async def test_largest_valid_profile_fits(api: Api) -> None:
    items = ["\U0001f600" * 500] * 50

    agent = await api.create("x" * 120, responsibilities=items, objectives=items)

    assert agent["objectives"] == items


# --- GET ----------------------------------------------------------------------------------------


async def test_pagination_has_no_duplicate_nor_empty_last_page(api: Api) -> None:
    created = [(await api.create(f"Agent {index}"))["id"] for index in range(4)]

    seen: list[str] = []
    sizes = []
    params: dict[str, Any] = {"limit": 2}
    while True:
        page = (await api.client.get("/agents", params=params)).json()
        seen += [agent["id"] for agent in page["items"]]
        sizes.append(len(page["items"]))
        if page["next_cursor"] is None:
            break
        # Un agent créé entre deux pages ne décale rien.
        if len(sizes) == 1:
            created.append((await api.create("Nouveau"))["id"])
        params["cursor"] = page["next_cursor"]

    assert seen == sorted(created)
    assert sizes == [2, 2, 1]


async def test_full_last_page_has_no_cursor(api: Api) -> None:
    for index in range(2):
        await api.create(f"Agent {index}", department="strategy")
    await api.create("Autre")

    page = (await api.client.get("/agents?limit=2&department=strategy")).json()

    assert len(page["items"]) == 2
    assert page["next_cursor"] is None
    assert (await api.client.get("/agents?department=absent")).json() == {
        "items": [],
        "next_cursor": None,
    }


async def test_filters(api: Api, engine: AsyncEngine) -> None:
    boss = await api.create("Boss")
    ada = await api.create(
        "Ada", department="strategy", level="lead", supervisor_id=boss["id"], job_title="100% ops"
    )
    await set_status(engine, ada["id"], "working")

    async def names(**params: str) -> list[str]:
        response = await api.client.get("/agents", params=params)
        assert response.status_code == 200, response.text
        return [agent["name"] for agent in response.json()["items"]]

    assert await names() == ["Boss", "Ada"]
    assert await names(status="working") == ["Ada"]
    assert await names(status="offline") == ["Boss"]
    assert await names(department="strategy") == ["Ada"]
    assert await names(level="executive") == ["Boss"]
    assert await names(supervisor_id=boss["id"]) == ["Ada"]
    assert await names(search=" aDa ") == ["Ada"]
    assert await names(search="0%") == ["Ada"]
    assert await names(search="_") == []
    assert await names(level="executive", status="working") == []


async def test_deleted_agents_are_excluded_unless_requested(api: Api, engine: AsyncEngine) -> None:
    agent = await api.create()
    await soft_delete(engine, agent["id"])
    url = f"/agents/{agent['id']}"

    assert_error(await api.client.get(url), 404, "agent_not_found")
    assert_error(await api.patch(agent["id"], 1, name="Eve"), 404, "agent_not_found")
    assert (await api.client.get("/agents")).json()["items"] == []

    deleted = (await api.client.get(url, params={"include_deleted": True})).json()
    assert deleted["deleted_at"] is not None
    listed = (await api.client.get("/agents", params={"include_deleted": True})).json()
    assert listed["items"] == [deleted]


async def test_missing_agent_is_404_and_malformed_id_is_422(api: Api) -> None:
    unknown = str(uuid4())

    for response in (
        await api.client.get(f"/agents/{unknown}"),
        await api.patch(unknown, 1, name="Eve"),
    ):
        assert_error(response, 404, "agent_not_found")
        assert unknown not in response.text
    for response in (
        await api.client.get(f"/agents/{SENTINEL}"),
        await api.patch(SENTINEL, 1, name="Eve"),
    ):
        assert set(fields(assert_error(response, 422, "validation_error"))) == {"agent_id"}


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("status", SENTINEL),
        ("level", SENTINEL),
        ("department", f"{SENTINEL}\x00"),
        ("supervisor_id", SENTINEL),
        ("search", SENTINEL * 10),
        ("search", f"{SENTINEL}\x00"),
        ("include_deleted", SENTINEL),
        ("limit", "0"),
        ("limit", "101"),
        ("limit", SENTINEL),
        ("cursor", SENTINEL),
        ("deleted", SENTINEL),
    ],
)
async def test_invalid_query_is_422(api: Api, name: str, value: str) -> None:
    response = await api.client.get("/agents", params={name: value})

    assert set(fields(assert_error(response, 422, "validation_error"))) == {name}


# --- PATCH --------------------------------------------------------------------------------------


async def test_patch_changes_only_given_fields(api: Api) -> None:
    boss = await api.create("Boss")
    agent = await api.create(department="strategy", avatar="a.png", supervisor_id=boss["id"])

    response = await api.patch(agent["id"], 1, job_title="CTO", department=None)

    assert response.status_code == 200
    updated = response.json()
    assert updated["updated_at"] > agent["updated_at"]
    assert updated == {
        **agent,
        "job_title": "CTO",
        "department": None,
        "version": 2,
        "updated_at": updated["updated_at"],
    }
    assert (await api.client.get(f"/agents/{agent['id']}")).json() == updated


@pytest.mark.parametrize(
    "field", ["name", "job_title", "level", "description", "responsibilities", "objectives"]
)
async def test_null_is_refused_for_a_required_value(api: Api, field: str) -> None:
    agent = await api.create()

    response = await api.patch(agent["id"], 1, **{field: None})

    assert set(fields(assert_error(response, 422, "validation_error"))) == {field}


@pytest.mark.parametrize(
    "field",
    [
        "id",
        "status",
        "version",
        "created_at",
        "updated_at",
        "deleted_at",
        "model_config_id",
        "active_instruction_version_id",
        "permissions",
        "budget",
        "instructions",
        "actor",
    ],
)
async def test_protected_and_unknown_fields_are_refused(api: Api, field: str) -> None:
    agent = await api.create()
    api.audit.events.clear()

    response = await api.client.patch(
        f"/agents/{agent['id']}",
        json={"expected_version": 1, "job_title": "CTO", field: SENTINEL},
    )

    assert set(fields(assert_error(response, 422, "validation_error"))) == {field}
    assert (await api.client.get(f"/agents/{agent['id']}")).json() == agent
    assert api.audit.events == []


async def test_expected_version_is_required_and_strict(api: Api) -> None:
    agent = await api.create()
    url = f"/agents/{agent['id']}"

    for body in (
        {"name": "Eve"},
        *({"expected_version": version, "name": "Eve"} for version in ("1", True, 0, None, 1.5)),
    ):
        response = await api.client.patch(url, json=body)
        assert set(fields(assert_error(response, 422, "validation_error"))) == {"expected_version"}


async def test_patch_without_any_field_is_422(api: Api) -> None:
    agent = await api.create()

    body = assert_error(await api.patch(agent["id"], 1), 422, "validation_error")

    assert fields(body) == {None: "aucun champ à modifier"}


async def test_stale_version_is_409_with_the_current_one(api: Api) -> None:
    agent = await api.create()
    assert (await api.patch(agent["id"], 1, job_title="CTO")).status_code == 200
    api.audit.events.clear()

    for version in (1, 3, 10**30):
        response = await api.patch(agent["id"], version, job_title=SENTINEL)
        assert assert_error(response, 409, "agent_version_conflict")["current_version"] == 2
    assert api.audit.events == []


async def test_patch_to_a_taken_name_is_409(api: Api) -> None:
    await api.create("Ada")
    eve = await api.create("Eve")

    assert_error(await api.patch(eve["id"], 1, name="ada"), 409, "agent_name_taken")


async def test_invalid_supervisors_are_422(api: Api) -> None:
    boss = await api.create("Boss")
    ada = await api.create("Ada", supervisor_id=boss["id"])
    api.audit.events.clear()

    for supervisor_id in (boss["id"], ada["id"], str(uuid4())):
        response = await api.patch(boss["id"], 1, supervisor_id=supervisor_id)
        assert_error(response, 422, "invalid_supervisor")
    assert api.audit.events == []


async def test_concurrent_patches_do_not_overwrite_each_other(api: Api) -> None:
    agent = await api.create()
    api.audit.events.clear()

    responses = await asyncio.gather(
        *(api.patch(agent["id"], 1, job_title=f"Fonction {index}") for index in range(8))
    )

    winners = [response for response in responses if response.status_code == 200]
    assert len(winners) == 1
    for response in responses:
        if response is not winners[0]:
            assert assert_error(response, 409, "agent_version_conflict")["current_version"] == 2
    stored = (await api.client.get(f"/agents/{agent['id']}")).json()
    assert stored == winners[0].json()
    assert [event.delta["job_title"].after for event in api.audit.events] == [stored["job_title"]]


async def test_patch_waiting_on_a_row_lock_detects_the_conflict(
    api: Api, engine: AsyncEngine
) -> None:
    """La requête a lu la version 1, puis attend une transaction qui valide la version 2."""
    agent = await api.create()
    api.audit.events.clear()

    async with AsyncSession(engine) as other:
        await AgentRepository(other).update(
            UUID(agent["id"]), {"job_title": "CTO"}, expected_version=1
        )
        request = asyncio.create_task(api.patch(agent["id"], 1, job_title="CFO"))
        async with asyncio.timeout(5):
            while not await count_blocked(engine):
                await asyncio.sleep(0.01)
        await other.commit()

    assert assert_error(await request, 409, "agent_version_conflict")["current_version"] == 2
    assert api.audit.events == []


async def count_blocked(engine: AsyncEngine) -> int:
    async with engine.connect() as connection:
        statement = text(
            "SELECT count(*) FROM pg_stat_activity"
            " WHERE datname = current_database() AND wait_event_type = 'Lock'"
        )
        return await connection.scalar(statement) or 0


# --- Audit --------------------------------------------------------------------------------------


async def test_create_is_audited_once(api: Api) -> None:
    agent = await api.create(department="strategy")

    [event] = api.audit.events
    assert (event.actor, event.action, event.version) == ("ceo-local", "agent.created", 1)
    assert (event.target.type, str(event.target.id)) == ("agent", agent["id"])
    assert event.occurred_at.tzinfo is not None
    assert event.model_dump(mode="json")["delta"] == {
        "name": {"before": None, "after": "Ada"},
        "job_title": {"before": None, "after": "COO"},
        "department": {"before": None, "after": "strategy"},
        "level": {"before": None, "after": "executive"},
        "description": {"before": None, "after": "Coordonne."},
        "responsibilities": {"before": None, "after": []},
        "objectives": {"before": None, "after": []},
    }


async def test_update_is_audited_with_changed_fields_only(api: Api) -> None:
    agent = await api.create(department="strategy")
    api.audit.events.clear()

    await api.patch(agent["id"], 1, name="Ada", job_title="CTO", department=None)

    [event] = api.audit.events
    assert (event.actor, event.action, event.version) == ("ceo-local", "agent.updated", 2)
    assert str(event.target.id) == agent["id"]
    assert event.model_dump(mode="json")["delta"] == {
        "job_title": {"before": "COO", "after": "CTO"},
        "department": {"before": "strategy", "after": None},
    }


async def test_update_without_effect_writes_and_audits_nothing(api: Api) -> None:
    agent = await api.create()
    api.audit.events.clear()

    response = await api.patch(agent["id"], 1, name=" Ada ", department=None)

    assert response.status_code == 200
    assert response.json() == agent
    assert api.audit.events == []


async def test_actor_never_comes_from_the_request(api: Api) -> None:
    headers = dict.fromkeys(("x-actor", "x-user", "x-forwarded-user", "authorization"), SENTINEL)

    response = await api.client.post("/agents?actor=intrus", json=payload(), headers=headers)

    assert response.status_code == 201
    assert [event.actor for event in api.audit.events] == ["ceo-local"]


async def test_failed_commit_is_not_audited(api: Api, engine: AsyncEngine) -> None:
    """Contrainte différée : l'INSERT réussit, seul le COMMIT échoue."""
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "CREATE FUNCTION refuse_commit() RETURNS trigger LANGUAGE plpgsql AS"
                f" $$ BEGIN RAISE EXCEPTION '{SENTINEL}'; END $$"
            )
        )
        await connection.execute(
            text(
                "CREATE CONSTRAINT TRIGGER refuse_commit AFTER INSERT ON agents"
                " DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION refuse_commit()"
            )
        )
    try:
        response = await api.client.post("/agents", json=payload())
    finally:
        async with engine.begin() as connection:
            await connection.execute(text("DROP FUNCTION refuse_commit() CASCADE"))

    assert_error(response, 500, "internal_error")
    assert await count(engine) == 0
    async with engine.connect() as connection:
        assert await connection.scalar(text("SELECT count(*) FROM audit_log")) == 0


async def test_failed_audit_cancels_the_mutation(
    api: Api, engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    agent = await api.create()
    # Hash refusé par la contrainte de la table.
    monkeypatch.setattr(audit_chain, "chained_hash", lambda *_: SENTINEL)

    created = await api.client.post("/agents", json=payload("Bob"))
    updated = await api.patch(agent["id"], 1, job_title="CTO")
    disabled = await api.client.post(f"/agents/{agent['id']}/disable", json={"reason": "Pause."})

    for response in (created, updated, disabled):
        assert_error(response, 500, "internal_error")
    assert await count(engine) == 1
    assert (await api.client.get(f"/agents/{agent['id']}")).json() == agent


# --- Pannes ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("failure", ["port", "mot de passe", "base", "hôte"])
async def test_unavailable_database_is_503_without_leak(
    anyio_backend: str, app_url: str, failure: str, caplog: pytest.LogCaptureFixture
) -> None:
    url = make_url(app_url)
    url = {
        "port": url.set(port=1),
        "mot de passe": url.set(password=SENTINEL),
        "base": url.set(database=SENTINEL),
        "hôte": url.set(host=f"{SENTINEL}.invalid"),
    }[failure]
    async with running_api(url.render_as_string(hide_password=False)) as api:
        for response in (
            await api.client.get("/agents"),
            await api.client.post("/agents", json=payload()),
        ):
            assert_error(response, 503, "service_unavailable")
        assert (await api.client.get("/healthz")).status_code == 200
        assert api.audit.events == []
    assert SENTINEL not in written_logs(caplog)
    assert "database.error" in written_logs(caplog)


async def test_unexpected_database_error_is_500_without_sql(
    api: Api, engine: AsyncEngine, caplog: pytest.LogCaptureFixture
) -> None:
    async with engine.begin() as connection:
        await connection.execute(text("ALTER TABLE agents RENAME TO agents_absente"))
    try:
        response = await api.client.post("/agents", json=payload(SENTINEL))
    finally:
        async with engine.begin() as connection:
            await connection.execute(text("ALTER TABLE agents_absente RENAME TO agents"))

    assert_error(response, 500, "internal_error")
    assert "INSERT" not in response.text
    assert SENTINEL not in written_logs(caplog)
    assert "42P01" in written_logs(caplog)
    assert api.audit.events == []


async def test_unexpected_exception_is_a_generic_500(
    api: Api, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def explode(*_: object, **__: object) -> None:
        raise RuntimeError(SENTINEL)

    monkeypatch.setattr(AgentRepository, "get", explode)

    assert_error(await api.client.get(f"/agents/{uuid4()}"), 500, "internal_error")


async def test_connection_lost_between_requests_is_recovered(api: Api, engine: AsyncEngine) -> None:
    agent = await api.create()
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity"
                " WHERE datname = current_database() AND pid <> pg_backend_pid()"
            )
        )

    assert (await api.client.get(f"/agents/{agent['id']}")).status_code == 200


async def test_unknown_routes_and_methods_use_the_error_shape(api: Api) -> None:
    assert_error(await api.client.get(f"/{SENTINEL}"), 404, "not_found")
    agent = await api.create()

    response = await api.client.request(
        "DELETE", f"/agents/{agent['id']}", headers={"content-type": "application/json"}
    )

    assert_error(response, 405, "method_not_allowed")
    assert "allow" in response.headers
