"""``AgentRepository`` sur PostgreSQL (TS-028, TASK-036 et TASK-037)."""

import asyncio
from collections.abc import Awaitable
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aicos.domain.agents import (
    Agent,
    AgentHasSubordinatesError,
    AgentLevel,
    AgentNameTakenError,
    AgentNotFoundError,
    AgentRecord,
    AgentRepository,
    AgentStatus,
    AgentVersionConflictError,
    InvalidAgentError,
    InvalidSupervisorError,
)
from aicos.domain.agents.ids import uuid7
from tests.api_client import DELETION
from tests.postgres import LIVE_WORKER

pytestmark = pytest.mark.anyio


def profile(name: str = "Ada", **overrides: object) -> dict[str, object]:
    return {
        "name": name,
        "job_title": "COO",
        "level": "executive",
        "description": "Coordonne.",
        **overrides,
    }


async def count(session: AsyncSession) -> int:
    return await session.scalar(select(func.count()).select_from(Agent)) or 0


async def set_status(session: AsyncSession, agent_id: UUID, status: AgentStatus) -> None:
    """Simule le runtime (TS-020), seul à écrire le statut."""
    await session.execute(LIVE_WORKER)
    await session.execute(
        text("UPDATE agents SET status = :status WHERE id = :id"),
        {"status": status.value, "id": agent_id},
    )


# --- create / get ---------------------------------------------------------------------------


async def test_create_then_get(repo: AgentRepository) -> None:
    boss = await repo.create(profile("Boss"))
    created = await repo.create(
        profile(
            department="strategy",
            responsibilities=["planifier"],
            objectives=["livrer", "mesurer"],
            avatar="avatars/ada.png",
            supervisor_id=boss.id,
        )
    )

    assert created.id.version == 7
    assert created.status is AgentStatus.OFFLINE
    assert created.level is AgentLevel.EXECUTIVE
    assert created.version == 1
    assert created.model_config_id is None
    assert created.supervisor_id == boss.id
    assert created.objectives == ["livrer", "mesurer"]
    assert await repo.get(created.id) == created


async def test_record_is_read_only_and_serializable(repo: AgentRepository) -> None:
    created = await repo.create(profile())

    with pytest.raises(ValueError, match="frozen"):
        created.status = AgentStatus.IDLE  # type: ignore[misc]
    assert AgentRecord.model_validate_json(created.model_dump_json()) == created


async def test_invalid_create_writes_nothing(repo: AgentRepository, session: AsyncSession) -> None:
    with pytest.raises(InvalidAgentError):
        await repo.create(profile(level="boss"))
    with pytest.raises(InvalidAgentError):
        await repo.create(profile(model_config_id=uuid7()))
    with pytest.raises(InvalidSupervisorError):
        await repo.create(profile(supervisor_id=uuid7()))

    assert await count(session) == 0


async def test_get_unknown_agent(repo: AgentRepository) -> None:
    with pytest.raises(AgentNotFoundError):
        await repo.get(uuid7())


async def test_duplicate_name_leaves_the_transaction_usable(
    repo: AgentRepository, session: AsyncSession
) -> None:
    first = await repo.create(profile("Ada"))
    other = await repo.create(profile("Bob"))

    with pytest.raises(AgentNameTakenError):
        await repo.create(profile(" aDA "))
    with pytest.raises(AgentNameTakenError):
        await repo.update(other.id, {"name": "ADA"}, expected_version=1)

    assert await count(session) == 2
    assert await repo.get(first.id) == first
    assert await repo.get(other.id) == other


async def test_other_integrity_errors_are_not_masked(
    repo: AgentRepository, session: AsyncSession
) -> None:
    await session.execute(
        text("ALTER TABLE agents ADD CONSTRAINT test_only CHECK (job_title <> 'interdit')")
    )

    with pytest.raises(IntegrityError, match="test_only"):
        await repo.create(profile(job_title="interdit"))


# --- list -----------------------------------------------------------------------------------


async def test_filters(repo: AgentRepository, session: AsyncSession) -> None:
    boss = await repo.create(profile("Boss"))
    lead = await repo.create(
        profile("Lead", level="lead", department="strategy", supervisor_id=boss.id)
    )
    other = await repo.create(profile("Other", level="specialist", department="strategy"))
    await set_status(session, other.id, AgentStatus.WORKING)

    async def ids(**filters: Any) -> set[UUID]:
        return {agent.id for agent in await repo.list(**filters)}

    assert await ids() == {boss.id, lead.id, other.id}
    assert await ids(status=AgentStatus.WORKING) == {other.id}
    assert await ids(status=AgentStatus.OFFLINE) == {boss.id, lead.id}
    assert await ids(department="strategy") == {lead.id, other.id}
    assert await ids(level=AgentLevel.LEAD) == {lead.id}
    assert await ids(supervisor_id=boss.id) == {lead.id}
    assert await ids(department="strategy", status=AgentStatus.OFFLINE) == {lead.id}
    assert await ids(department="finance") == set()


@pytest.mark.parametrize(
    ("search", "expected"),
    [
        ("ada", {"Ada 100%", "Adam_x"}),
        ("  ADA ", {"Ada 100%", "Adam_x"}),
        ("%", {"Ada 100%"}),
        ("_", {"Adam_x"}),
        ("/", {"R/D"}),
        ("\\", set()),
        ("juriste", {"R/D"}),  # fonction
        ("Coordonne", set()),  # la description n'est pas parcourue
        ("' OR 1=1 --", set()),
        ("  ", {"Ada 100%", "Adam_x", "R/D"}),
    ],
)
async def test_search_is_literal_and_ignores_case(
    repo: AgentRepository, search: str, expected: set[str]
) -> None:
    await repo.create(profile("Ada 100%"))
    await repo.create(profile("Adam_x"))
    await repo.create(profile("R/D", job_title="Juriste"))

    assert {agent.name for agent in await repo.list(search=search)} == expected


@pytest.mark.parametrize("search", ["x" * 201, "a\x00b"])
async def test_search_is_bounded(repo: AgentRepository, search: str) -> None:
    with pytest.raises(InvalidAgentError):
        await repo.list(search=search)


async def test_pagination_is_sorted_and_without_duplicates(repo: AgentRepository) -> None:
    created = [await repo.create(profile(f"Agent {n}")) for n in range(7)]

    pages = []
    after_id = None
    while page := await repo.list(limit=3, after_id=after_id):
        pages.append([agent.id for agent in page])
        after_id = page[-1].id

    assert [len(page) for page in pages] == [3, 3, 1]
    assert [i for page in pages for i in page] == sorted(agent.id for agent in created)


async def test_pagination_ignores_changes_in_previous_pages(repo: AgentRepository) -> None:
    ids = sorted([(await repo.create(profile(f"Agent {n}"))).id for n in range(4)])
    first_page = await repo.list(limit=2)
    await repo.soft_delete(ids[0], **DELETION)

    second_page = await repo.list(limit=2, after_id=first_page[-1].id)

    assert [agent.id for agent in second_page] == ids[2:]


@pytest.mark.parametrize("limit", [-1, 0, 101])
async def test_page_size_is_bounded(repo: AgentRepository, limit: int) -> None:
    with pytest.raises(InvalidAgentError):
        await repo.list(limit=limit)


# --- update ---------------------------------------------------------------------------------


async def test_update_changes_only_the_given_fields(repo: AgentRepository) -> None:
    agent = await repo.create(profile(department="strategy", avatar="a.png", objectives=["x"]))

    updated = await repo.update(
        agent.id, {"job_title": "CTO", "department": None}, expected_version=1
    )

    assert updated.updated_at > agent.updated_at
    assert updated == agent.model_copy(
        update={
            "job_title": "CTO",
            "department": None,  # mis à null
            "version": 2,
            "updated_at": updated.updated_at,
        }
    )  # avatar et objectives, omis, sont intacts
    assert await repo.get(agent.id) == updated


async def test_update_refuses_null_on_required_field(repo: AgentRepository) -> None:
    agent = await repo.create(profile())

    with pytest.raises(InvalidAgentError) as exc_info:
        await repo.update(agent.id, {"description": None}, expected_version=1)

    assert list(exc_info.value.errors) == ["description"]
    assert await repo.get(agent.id) == agent


@pytest.mark.parametrize(
    ("field", "reason"),
    [
        *[
            (field, "champ protégé")
            for field in (
                "id",
                "status",
                "version",
                "model_config_id",
                "active_instruction_version_id",
                "created_at",
                "updated_at",
                "deleted_at",
            )
        ],
        ("permissions", "champ inconnu"),
    ],
)
async def test_update_refuses_fields_outside_the_profile(
    repo: AgentRepository, field: str, reason: str
) -> None:
    agent = await repo.create(profile())

    with pytest.raises(InvalidAgentError) as exc_info:
        await repo.update(agent.id, {"name": "Bob", field: None}, expected_version=1)

    assert exc_info.value.errors == {field: reason}
    assert await repo.get(agent.id) == agent


async def test_update_without_effect_is_idempotent(repo: AgentRepository) -> None:
    agent = await repo.create(profile())

    assert await repo.update(agent.id, {}, expected_version=1) == agent
    same: dict[str, object] = {
        "name": " Ada ",
        "level": "executive",
        "objectives": [],
        "avatar": None,
    }
    assert await repo.update(agent.id, same, expected_version=1) == agent
    assert await repo.get(agent.id) == agent


async def test_stale_version_is_a_conflict(repo: AgentRepository) -> None:
    agent = await repo.create(profile())
    await repo.update(agent.id, {"name": "Bob"}, expected_version=1)

    for changes in ({"name": "Eve"}, {}):
        with pytest.raises(AgentVersionConflictError) as exc_info:
            await repo.update(agent.id, changes, expected_version=1)
        assert (exc_info.value.expected, exc_info.value.current) == (1, 2)


async def test_update_of_missing_or_deleted_agent_is_not_found(repo: AgentRepository) -> None:
    agent = await repo.create(profile())
    await repo.soft_delete(agent.id, **DELETION)

    for agent_id in (agent.id, uuid7()):
        with pytest.raises(AgentNotFoundError):
            await repo.update(agent_id, {"name": "Bob"}, expected_version=1)


async def test_runtime_status_does_not_change_the_version(
    repo: AgentRepository, session: AsyncSession
) -> None:
    agent = await repo.create(profile())
    await set_status(session, agent.id, AgentStatus.WORKING)
    assert (await repo.get(agent.id)).version == 1

    updated = await repo.update(agent.id, {"name": "Bob"}, expected_version=1)

    assert (updated.version, updated.status) == (2, AgentStatus.WORKING)


# --- superviseur ----------------------------------------------------------------------------


async def test_supervisor_can_be_set_and_removed(repo: AgentRepository) -> None:
    boss = await repo.create(profile("Boss"))
    agent = await repo.create(profile())

    updated = await repo.update(agent.id, {"supervisor_id": boss.id}, expected_version=1)
    assert updated.supervisor_id == boss.id
    updated = await repo.update(agent.id, {"supervisor_id": None}, expected_version=2)
    assert updated.supervisor_id is None


async def test_invalid_supervisors_are_refused(repo: AgentRepository) -> None:
    top = await repo.create(profile("Top"))
    middle = await repo.create(profile("Middle", supervisor_id=top.id))
    bottom = await repo.create(profile("Bottom", supervisor_id=middle.id))
    deleted = await repo.create(profile("Deleted"))
    await repo.soft_delete(deleted.id, **DELETION)

    for supervisor_id, reason in (
        (uuid7(), "n'existe pas"),
        (deleted.id, "supprimé"),
        (top.id, "son propre"),
        (middle.id, "boucle"),
        (bottom.id, "boucle"),
    ):
        with pytest.raises(InvalidSupervisorError, match=reason):
            await repo.update(top.id, {"supervisor_id": supervisor_id}, expected_version=1)
    with pytest.raises(InvalidSupervisorError, match="supprimé"):
        await repo.create(profile("New", supervisor_id=deleted.id))


async def delete_directly(session: AsyncSession, agent_id: UUID) -> None:
    """Supprime un superviseur hors de l'application, qui le refuserait."""
    await session.execute(
        text(
            "UPDATE agents SET deleted_at = clock_timestamp(), deleted_by = 'x',"
            " deleted_reason = 'x' WHERE id = :id"
        ),
        {"id": agent_id},
    )


async def test_loop_through_a_deleted_agent_is_refused(
    repo: AgentRepository, session: AsyncSession
) -> None:
    top = await repo.create(profile("Top"))
    middle = await repo.create(profile("Middle", supervisor_id=top.id))
    bottom = await repo.create(profile("Bottom", supervisor_id=middle.id))
    await delete_directly(session, middle.id)

    with pytest.raises(InvalidSupervisorError, match="boucle"):
        await repo.update(top.id, {"supervisor_id": bottom.id}, expected_version=1)


async def test_existing_loop_does_not_hang(repo: AgentRepository, session: AsyncSession) -> None:
    """Boucle écrite hors de l'application : le parcours des ancêtres doit se terminer."""
    a = await repo.create(profile("A"))
    b = await repo.create(profile("B", supervisor_id=a.id))
    await session.execute(
        text("UPDATE agents SET supervisor_id = :b WHERE id = :a"), {"a": a.id, "b": b.id}
    )
    c = await repo.create(profile("C"))

    async with asyncio.timeout(5):
        updated = await repo.update(c.id, {"supervisor_id": a.id}, expected_version=1)

    assert updated.supervisor_id == a.id


# --- soft_delete ----------------------------------------------------------------------------


async def test_soft_delete_is_idempotent_and_keeps_the_row(
    repo: AgentRepository, session: AsyncSession
) -> None:
    agent = await repo.create(profile())

    deleted, changed = await repo.soft_delete(agent.id, **DELETION)
    again, changed_again = await repo.soft_delete(agent.id, actor="autre", reason="Autre.")

    assert (changed, changed_again) == (True, False)
    assert (deleted.deleted_by, deleted.deleted_reason) == ("ceo-local", "Plus utile.")

    assert deleted.deleted_at is not None
    assert deleted.deleted_at >= deleted.created_at
    assert deleted.version == agent.version
    assert again == deleted
    assert await count(session) == 1


async def test_deleted_agents_are_hidden_unless_requested(repo: AgentRepository) -> None:
    agent = await repo.create(profile())
    deleted, _ = await repo.soft_delete(agent.id, **DELETION)

    with pytest.raises(AgentNotFoundError):
        await repo.get(agent.id)
    assert await repo.list() == []
    assert await repo.get(agent.id, include_deleted=True) == deleted
    assert await repo.list(include_deleted=True) == [deleted]


async def test_soft_delete_unknown_agent(repo: AgentRepository) -> None:
    with pytest.raises(AgentNotFoundError):
        await repo.soft_delete(uuid7(), **DELETION)


async def test_name_is_available_after_soft_delete(repo: AgentRepository) -> None:
    first = await repo.create(profile())
    await repo.soft_delete(first.id, **DELETION)

    assert (await repo.create(profile())).id != first.id


async def test_supervisor_cannot_be_deleted_before_its_agents_are_moved(
    repo: AgentRepository,
) -> None:
    boss = await repo.create(profile("Boss"))
    moved = await repo.create(profile("Moved", supervisor_id=boss.id))
    removed = await repo.create(profile("Removed", supervisor_id=boss.id))

    with pytest.raises(AgentHasSubordinatesError):
        await repo.soft_delete(boss.id, **DELETION)
    await repo.update(moved.id, {"supervisor_id": None}, expected_version=1)
    with pytest.raises(AgentHasSubordinatesError):
        await repo.soft_delete(boss.id, **DELETION)
    await repo.soft_delete(removed.id, **DELETION)

    assert (await repo.soft_delete(boss.id, **DELETION))[1]


async def test_already_deleted_supervisor_does_not_cascade(
    repo: AgentRepository, session: AsyncSession
) -> None:
    boss = await repo.create(profile("Boss"))
    agent = await repo.create(profile(supervisor_id=boss.id))
    await delete_directly(session, boss.id)

    assert await repo.get(agent.id) == agent
    # Le reste du profil demeure modifiable malgré le superviseur supprimé.
    updated = await repo.update(
        agent.id, {"name": "Bob", "supervisor_id": boss.id}, expected_version=1
    )
    assert (updated.name, updated.supervisor_id) == ("Bob", boss.id)


# --- transactions et concurrence ------------------------------------------------------------


async def test_caller_owns_the_transaction(committing_engine: AsyncEngine) -> None:
    async with AsyncSession(committing_engine) as writer, AsyncSession(committing_engine) as reader:
        agent = await AgentRepository(writer).create(profile())
        await AgentRepository(writer).update(agent.id, {"name": "Bob"}, expected_version=1)
        await AgentRepository(writer).soft_delete(agent.id, **DELETION)
        assert await count(reader) == 0  # rien n'est validé à l'insu de l'appelant

        await writer.rollback()
        assert await count(writer) == 0

        await AgentRepository(writer).create(profile())
        await writer.commit()
        assert await count(reader) == 1


async def wait_until_blocked(engine: AsyncEngine, blocked: asyncio.Task[Any]) -> None:
    """Attend qu'une connexion de la base soit réellement bloquée par un verrou."""
    waiting = text(
        "SELECT count(*) FROM pg_stat_activity"
        " WHERE datname = current_database() AND wait_event_type = 'Lock'"
    )
    async with asyncio.timeout(10), engine.connect() as connection:
        while not await connection.scalar(waiting):
            assert not blocked.done(), "l'opération concurrente aurait dû attendre"
            await connection.rollback()
            await asyncio.sleep(0.01)


async def race(
    engine: AsyncEngine,
    first: AsyncSession,
    second: AsyncSession,
    first_operation: Awaitable[Any],
    second_operation: Awaitable[Any],
) -> None:
    """Exécute la seconde opération pendant que la première n'est pas validée, puis valide."""
    await first_operation
    task = asyncio.ensure_future(second_operation)
    try:
        await wait_until_blocked(engine, task)
        await first.commit()
        await task
        await second.commit()
    finally:
        task.cancel()


async def committed(engine: AsyncEngine, *names: str) -> list[UUID]:
    async with AsyncSession(engine) as session:
        ids = [(await AgentRepository(session).create(profile(name))).id for name in names]
        await session.commit()
    return ids


async def test_concurrent_updates_one_wins(committing_engine: AsyncEngine) -> None:
    [agent_id] = await committed(committing_engine, "Ada")

    async with AsyncSession(committing_engine) as s1, AsyncSession(committing_engine) as s2:
        with pytest.raises(AgentVersionConflictError) as exc_info:
            await race(
                committing_engine,
                s1,
                s2,
                AgentRepository(s1).update(agent_id, {"name": "Bob"}, expected_version=1),
                AgentRepository(s2).update(agent_id, {"job_title": "CTO"}, expected_version=1),
            )
        await s2.rollback()
        final = await AgentRepository(s2).get(agent_id)

    assert exc_info.value.current == 2
    assert (final.name, final.job_title, final.version) == ("Bob", "COO", 2)


async def test_update_concurrent_with_soft_delete_is_not_found(
    committing_engine: AsyncEngine,
) -> None:
    [agent_id] = await committed(committing_engine, "Ada")

    async with AsyncSession(committing_engine) as s1, AsyncSession(committing_engine) as s2:
        with pytest.raises(AgentNotFoundError):
            await race(
                committing_engine,
                s1,
                s2,
                AgentRepository(s1).soft_delete(agent_id, **DELETION),
                AgentRepository(s2).update(agent_id, {"name": "Bob"}, expected_version=1),
            )


async def test_concurrent_creations_with_the_same_name(committing_engine: AsyncEngine) -> None:
    async with AsyncSession(committing_engine) as s1, AsyncSession(committing_engine) as s2:
        with pytest.raises(AgentNameTakenError):
            await race(
                committing_engine,
                s1,
                s2,
                AgentRepository(s1).create(profile("Ada")),
                AgentRepository(s2).create(profile("ada")),
            )


async def test_concurrent_supervisor_changes_cannot_form_a_loop(
    committing_engine: AsyncEngine,
) -> None:
    a, b = await committed(committing_engine, "A", "B")

    async with AsyncSession(committing_engine) as s1, AsyncSession(committing_engine) as s2:
        with pytest.raises(InvalidSupervisorError, match="boucle"):
            await race(
                committing_engine,
                s1,
                s2,
                AgentRepository(s1).update(a, {"supervisor_id": b}, expected_version=1),
                AgentRepository(s2).update(b, {"supervisor_id": a}, expected_version=1),
            )


async def test_supervisor_assigned_concurrently_blocks_its_deletion(
    committing_engine: AsyncEngine,
) -> None:
    boss, agent = await committed(committing_engine, "Boss", "Ada")

    async with AsyncSession(committing_engine) as s1, AsyncSession(committing_engine) as s2:
        with pytest.raises(AgentHasSubordinatesError):
            await race(
                committing_engine,
                s1,
                s2,
                AgentRepository(s1).update(agent, {"supervisor_id": boss}, expected_version=1),
                AgentRepository(s2).soft_delete(boss, **DELETION),
            )


async def test_supervisor_deleted_concurrently_is_refused(committing_engine: AsyncEngine) -> None:
    boss, agent = await committed(committing_engine, "Boss", "Ada")

    async with AsyncSession(committing_engine) as s1, AsyncSession(committing_engine) as s2:
        with pytest.raises(InvalidSupervisorError, match="supprimé"):
            await race(
                committing_engine,
                s1,
                s2,
                AgentRepository(s1).soft_delete(boss, **DELETION),
                AgentRepository(s2).update(agent, {"supervisor_id": boss}, expected_version=1),
            )


async def test_soft_delete_from_a_transaction_older_than_the_agent(
    committing_engine: AsyncEngine,
) -> None:
    """``now()`` est figé au début de la transaction : il précéderait ici ``created_at``."""
    async with AsyncSession(committing_engine) as older:
        await older.execute(text("SELECT now()"))
        [agent_id] = await committed(committing_engine, "Ada")

        deleted, _ = await AgentRepository(older).soft_delete(agent_id, **DELETION)

    assert deleted.deleted_at is not None
    assert deleted.deleted_at >= deleted.created_at
