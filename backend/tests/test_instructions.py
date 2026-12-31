"""Instructions versionnées sur PostgreSQL : domaine et API (TS-035, TASK-046 à TASK-049)."""

import asyncio
import time
from collections.abc import AsyncIterator
from hashlib import sha256
from typing import Any
from uuid import UUID

import pytest
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aicos.domain.agents import AgentNotFoundError, AgentRepository
from aicos.domain.agents.ids import uuid7
from aicos.domain.agents.instructions import (
    InstructionDraft,
    InstructionRepository,
    InstructionVersion,
    compare_contents,
)
from aicos.domain.agents.model import MAX_INSTRUCTIONS_LENGTH
from tests.api_client import DELETION, Api, payload, running_api, written_logs

pytestmark = pytest.mark.anyio

AUTHOR = "ceo-local"


@pytest.fixture
def instructions(session: AsyncSession) -> InstructionRepository:
    return InstructionRepository(session)


@pytest.fixture
async def agent_id(repo: AgentRepository) -> UUID:
    return (await repo.create(payload())).id


@pytest.fixture
async def api(committing_engine: AsyncEngine, migrated_url: str) -> AsyncIterator[Api]:
    async with running_api(migrated_url) as running:
        yield running


async def add(
    instructions: InstructionRepository, agent_id: UUID, content: str
) -> InstructionVersion:
    return await instructions.create(agent_id, InstructionDraft(content=content), author=AUTHOR)


async def active_id(repo: AgentRepository, agent_id: UUID) -> UUID | None:
    return (await repo.get(agent_id)).active_instruction_version_id


# --- Création : numérotation, hash, inactive par défaut (CA1, CA3, CA6)


async def test_each_change_adds_a_numbered_inactive_version(
    instructions: InstructionRepository, repo: AgentRepository, agent_id: UUID
) -> None:
    other = (await repo.create(payload("Bob"))).id
    contents = ["Coordonne.", "Coordonne et rend compte.", "Coordonne et rend compte."]

    versions = [await add(instructions, agent_id, content) for content in contents]

    assert [version.number for version in versions] == [1, 2, 3]
    assert (await add(instructions, other, "Autre agent.")).number == 1
    assert versions[0].content_sha256 == sha256(b"Coordonne.").hexdigest()
    assert versions[0].author == AUTHOR
    assert await active_id(repo, agent_id) is None


async def test_content_is_kept_to_the_character(
    instructions: InstructionRepository, agent_id: UUID
) -> None:
    content = "  # Rôle\r\n\n\tÉcris en français 🙂 \n"

    version = await add(instructions, agent_id, content)

    assert (await instructions.get(agent_id, version.id)).content == content


@pytest.mark.parametrize("content", ["", " \n\t", "a\x00b", "x" * (MAX_INSTRUCTIONS_LENGTH + 1)])
def test_invalid_content_is_refused(content: str) -> None:
    with pytest.raises(ValidationError):
        InstructionDraft(content=content)


async def test_longest_content_is_accepted(
    instructions: InstructionRepository, agent_id: UUID
) -> None:
    await add(instructions, agent_id, "é" * MAX_INSTRUCTIONS_LENGTH)


async def test_concurrent_creations_lose_nothing(committing_engine: AsyncEngine) -> None:
    async with AsyncSession(committing_engine) as session, session.begin():
        agent_id = (await AgentRepository(session).create(payload())).id

    async def create(index: int) -> None:
        async with AsyncSession(committing_engine) as session, session.begin():
            await add(InstructionRepository(session), agent_id, f"Version {index}")

    await asyncio.gather(*(create(index) for index in range(8)))

    async with AsyncSession(committing_engine) as session:
        repository = InstructionRepository(session)
        listed = await repository.list(agent_id, limit=100)
        contents = {(await repository.get(agent_id, item.id)).content for item in listed}
    assert [item.number for item in listed] == [8, 7, 6, 5, 4, 3, 2, 1]
    assert contents == {f"Version {index}" for index in range(8)}


# --- Immutabilité et intégrité (CA2, CA3)


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE agent_instruction_versions SET content = 'autre'",
        "UPDATE agent_instruction_versions SET comment = 'autre'",
        "DELETE FROM agent_instruction_versions",
    ],
)
async def test_database_refuses_to_change_a_version(
    instructions: InstructionRepository, session: AsyncSession, agent_id: UUID, statement: str
) -> None:
    await add(instructions, agent_id, "Coordonne.")

    with pytest.raises(IntegrityError, match="immuable"):
        await session.execute(text(statement))


async def tamper(session: AsyncSession, version_id: UUID) -> None:
    """Altère un contenu en neutralisant le trigger, comme le ferait un administrateur."""
    toggle = "ALTER TABLE agent_instruction_versions {} TRIGGER immutable"
    await session.execute(text(toggle.format("DISABLE")))
    await session.execute(
        text("UPDATE agent_instruction_versions SET content = 'altéré' WHERE id = :id"),
        {"id": version_id},
    )
    await session.execute(text(toggle.format("ENABLE")))


# --- Rattachement à l'agent


async def test_active_version_must_belong_to_the_agent_in_database(
    instructions: InstructionRepository,
    repo: AgentRepository,
    session: AsyncSession,
    agent_id: UUID,
) -> None:
    other = (await repo.create(payload("Bob"))).id
    version = await add(instructions, other, "Pour Bob.")

    with pytest.raises(IntegrityError, match="fk_agents_active_instruction_version"):
        await session.execute(
            text("UPDATE agents SET active_instruction_version_id = :version WHERE id = :agent"),
            {"version": version.id, "agent": agent_id},
        )


async def test_deleted_agent_refuses_every_operation(
    instructions: InstructionRepository, repo: AgentRepository, agent_id: UUID
) -> None:
    version = await add(instructions, agent_id, "Coordonne.")
    await repo.soft_delete(agent_id, **DELETION)

    for operation in (
        add(instructions, agent_id, "Suite."),
        instructions.get(agent_id, version.id),
        instructions.list(agent_id, limit=10),
        instructions.restore(agent_id, version.id, author=AUTHOR),
        instructions.activate(agent_id, version.id),
    ):
        with pytest.raises(AgentNotFoundError):
            await operation


# --- Comparaison (CA4)


@pytest.mark.parametrize(
    ("before", "after", "expected"),
    [
        ("a\nb", "a\nb", [("equal", ["a", "b"])]),
        ("a\nb", "a\nc", [("equal", ["a"]), ("removed", ["b"]), ("added", ["c"])]),
        ("a", "a\n", [("equal", ["a"]), ("added", [""])]),
        (
            "a\nb\nc",
            "x\nb\ny",
            [
                ("removed", ["a"]),
                ("added", ["x"]),
                ("equal", ["b"]),
                ("removed", ["c"]),
                ("added", ["y"]),
            ],
        ),
        ("a\nb\nc", "b\nc", [("removed", ["a"]), ("equal", ["b", "c"])]),
        ("a\r\nb", "a\nb", [("removed", ["a\r"]), ("added", ["a"]), ("equal", ["b"])]),
    ],
)
def test_comparison(before: str, after: str, expected: list[tuple[str, list[str]]]) -> None:
    blocks = compare_contents(before, after)

    assert [(block.type, block.lines) for block in blocks] == expected
    for text_, skipped in ((before, "added"), (after, "removed")):
        lines = [line for block in blocks if block.type != skipped for line in block.lines]
        assert "\n".join(lines) == text_


def test_comparison_of_a_large_change_stays_exact_and_fast() -> None:
    """Contenus qui occupaient ``difflib`` plus de 50 s avant la limite."""
    lines = [chr(0x4E00 + index % 101) for index in range(24_000)]
    before, after = ["début", *lines, "fin"], ["début", *lines[::-1], "fin"]

    started = time.monotonic()
    blocks = compare_contents("\n".join(before), "\n".join(after))

    assert time.monotonic() - started < 5
    assert [block.type for block in blocks] == ["equal", "removed", "added", "equal"]
    assert [line for block in blocks if block.type != "added" for line in block.lines] == before
    assert [line for block in blocks if block.type != "removed" for line in block.lines] == after


def test_small_change_in_a_long_text_is_still_detailed() -> None:
    before = [f"Ligne {index}" for index in range(3000)]
    after = [*before[:1500], "Ajout", *before[1500:]]

    blocks = compare_contents("\n".join(before), "\n".join(after))

    assert [(block.type, len(block.lines)) for block in blocks] == [
        ("equal", 1500),
        ("added", 1),
        ("equal", 1500),
    ]


# --- API


async def post(api: Api, agent_id: str, content: str, **extra: object) -> dict[str, Any]:
    response = await api.client.post(
        f"/agents/{agent_id}/instructions", json={"content": content, **extra}
    )
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    assert response.headers["location"] == f"/agents/{agent_id}/instructions/{body['id']}"
    return body


async def active(api: Api, agent_id: str) -> object:
    return (await api.client.get(f"/agents/{agent_id}")).json()["active_instruction_version_id"]


async def test_api_full_cycle(api: Api) -> None:
    agent = await api.create()
    base = f"/agents/{agent['id']}/instructions"
    assert (await api.client.get(base)).json() == {"items": [], "next_cursor": None}
    first = await post(api, agent["id"], "Un\nDeux", comment="Première")
    second = await post(api, agent["id"], "Un\nTrois")
    assert await active(api, agent["id"]) is None

    # Activation explicite : seule la référence change (CA6, CA7).
    activated = await api.client.put(f"{base}/active", json={"version_id": second["id"]})
    assert activated.status_code == 200
    assert activated.json() == agent | {"active_instruction_version_id": second["id"]}

    compared = (
        await api.client.get(f"{base}/compare", params={"from": first["id"], "to": second["id"]})
    ).json()
    assert (compared["from_version"]["number"], compared["to_version"]["number"]) == (1, 2)
    assert compared["identical"] is False
    assert [block["type"] for block in compared["blocks"]] == ["equal", "removed", "added"]

    # Restauration : nouvelle version inactive, ancienne intacte, référence inchangée (CA5).
    restored = await api.client.post(f"{base}/{first['id']}/restore", json={})
    assert restored.status_code == 201
    third = restored.json()
    assert (third["number"], third["content"]) == (3, "Un\nDeux")
    assert third["comment"] == "Restauration de la version 1"
    assert (await api.client.get(f"{base}/{first['id']}")).json() == first
    assert await active(api, agent["id"]) == second["id"]


async def test_api_audits_the_hash_and_never_the_content(api: Api) -> None:
    agent = await api.create()
    base = f"/agents/{agent['id']}/instructions"
    first = await post(api, agent["id"], "Texte confidentiel")
    await api.client.post(f"{base}/{first['id']}/restore", json={"comment": "Retour"})
    for _ in range(2):  # la seconde activation ne change rien : pas d'événement
        await api.client.put(f"{base}/active", json={"version_id": first["id"]})

    created, restored, activated = api.audit.events[1:]
    assert created.action == "agent.instructions_created"
    assert created.target.id == UUID(first["id"])
    assert (created.actor, created.version) == ("ceo-local", 1)
    assert created.delta["content_sha256"].after == first["content_sha256"]
    assert restored.action == "agent.instructions_restored"
    assert restored.version == 2
    assert restored.delta["restored_from"].after == UUID(first["id"])
    assert activated.action == "agent.instructions_activated"
    assert activated.target.id == UUID(agent["id"])
    change = activated.delta["active_instruction_version_id"]
    assert (change.before, change.after) == (None, UUID(first["id"]))
    assert not any("confidentiel" in event.model_dump_json() for event in api.audit.events)


async def test_api_lists_without_content_page_by_page(api: Api) -> None:
    agent = await api.create()
    for index in range(1, 4):
        await post(api, agent["id"], f"Version {index}")
    url = f"/agents/{agent['id']}/instructions"

    first = (await api.client.get(url, params={"limit": 2})).json()
    last = (await api.client.get(url, params={"limit": 2, "cursor": first["next_cursor"]})).json()

    assert [item["number"] for item in first["items"]] == [3, 2]
    assert [item["number"] for item in last["items"]] == [1]
    assert last["next_cursor"] is None
    assert "content" not in first["items"][0]


async def test_api_unknown_agent_or_version(api: Api) -> None:
    ada, bob = await api.create("Ada"), await api.create("Bob")
    version = await post(api, bob["id"], "Pour Bob.")
    client, unknown = api.client, uuid7()
    base = f"/agents/{ada['id']}/instructions"  # la version appartient à Bob

    cases = {
        "agent_not_found": [
            await client.get(f"/agents/{unknown}/instructions"),
            await client.post(f"/agents/{unknown}/instructions", json={"content": "a"}),
        ],
        "instruction_version_not_found": [
            await client.get(f"{base}/{version['id']}"),
            await client.post(f"{base}/{version['id']}/restore", json={}),
            await client.put(f"{base}/active", json={"version_id": version["id"]}),
            await client.get(
                f"{base}/compare", params={"from": version["id"], "to": version["id"]}
            ),
        ],
    }
    for code, responses in cases.items():
        for response in responses:
            assert (response.status_code, response.json()["code"]) == (404, code)


@pytest.mark.parametrize("method", ["PUT", "PATCH", "DELETE"])
async def test_api_has_no_way_to_change_a_version(api: Api, method: str) -> None:
    agent = await api.create()
    version = await post(api, agent["id"], "Coordonne.")

    response = await api.client.request(
        method, f"/agents/{agent['id']}/instructions/{version['id']}", json={"content": "autre"}
    )

    assert (response.status_code, response.json()["code"]) == (405, "method_not_allowed")


@pytest.mark.parametrize(
    "body",
    [{}, {"content": " "}, {"content": "a\x00"}, {"content": "a", "number": 7}, {"content": 1}],
)
async def test_api_refuses_an_invalid_body(api: Api, body: dict[str, object]) -> None:
    agent = await api.create()

    response = await api.client.post(f"/agents/{agent['id']}/instructions", json=body)

    assert (response.status_code, response.json()["code"]) == (422, "validation_error")


async def test_api_refuses_to_serve_or_activate_an_altered_version(
    api: Api, committing_engine: AsyncEngine, caplog: pytest.LogCaptureFixture
) -> None:
    agent = await api.create()
    version = await post(api, agent["id"], "Coordonne.")
    async with AsyncSession(committing_engine) as session, session.begin():
        await tamper(session, UUID(version["id"]))
    base = f"/agents/{agent['id']}/instructions"

    for response in (
        await api.client.get(f"{base}/{version['id']}"),
        await api.client.post(f"{base}/{version['id']}/restore", json={}),
        await api.client.put(f"{base}/active", json={"version_id": version["id"]}),
    ):
        assert (response.status_code, response.json()["code"]) == (
            500,
            "instruction_integrity_error",
        )
    assert await active(api, agent["id"]) is None
    assert version["id"] in written_logs(caplog)
