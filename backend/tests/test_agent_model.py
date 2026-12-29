"""Table ``agents`` sur PostgreSQL : contraintes prouvées en SQL brut, sans passer par le domaine
(TS-028, CA1 à CA3 et CA5 ; TASK-034, TASK-037)."""

from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from aicos.domain.agents import Agent, AgentLevel, AgentRecord, AgentStatus
from aicos.domain.agents.ids import uuid7

pytestmark = pytest.mark.anyio

COLUMNS = {
    "id",
    "name",
    "job_title",
    "department",
    "level",
    "description",
    "responsibilities",
    "objectives",
    "avatar",
    "supervisor_id",
    "model_config_id",
    "active_instruction_version_id",
    "external_budget_cents",
    "status",
    "version",
    "created_at",
    "updated_at",
    "disabled_at",
    "disabled_by",
    "disabled_reason",
    "deleted_at",
    "deleted_by",
    "deleted_reason",
}


DELETE = "UPDATE agents SET deleted_at = now(), deleted_by = 'x', deleted_reason = 'x'"


async def insert_raw(session: AsyncSession, **overrides: Any) -> UUID:
    """INSERT en SQL brut des seuls champs sans valeur par défaut, plus ``overrides``."""
    values: dict[str, Any] = {
        "id": uuid7(),
        "name": "Ada",
        "job_title": "COO",
        "level": "executive",
        "description": "Coordonne.",
        **overrides,
    }
    columns = ", ".join(values)
    parameters = ", ".join(f":{column}" for column in values)
    await session.execute(
        text(f"INSERT INTO agents ({columns}) VALUES ({parameters})"),  # noqa: S608
        values,
    )
    agent_id: UUID = values["id"]
    return agent_id


def violated(exc_info: pytest.ExceptionInfo[IntegrityError]) -> object:
    assert exc_info.value.orig is not None
    return getattr(exc_info.value.orig.__cause__, "constraint_name", None)


async def test_defaults_come_from_the_database(session: AsyncSession) -> None:
    agent_id = await insert_raw(session)

    row = (await session.execute(text("SELECT * FROM agents"))).mappings().one()

    assert row["id"] == agent_id
    assert (row["status"], row["version"]) == ("offline", 1)
    assert (row["responsibilities"], row["objectives"]) == ([], [])
    assert row["created_at"] == row["updated_at"]
    assert row["created_at"].tzinfo is not None
    for column in (
        "department",
        "avatar",
        "supervisor_id",
        "model_config_id",
        "active_instruction_version_id",
        "disabled_at",
        "deleted_at",
    ):
        assert row[column] is None


async def test_orm_round_trip_uses_python_defaults(session: AsyncSession) -> None:
    session.add(Agent(name="Ada", job_title="COO", level=AgentLevel.LEAD, description="Coordonne."))
    await session.flush()
    session.expunge_all()

    agent = (await session.scalars(select(Agent))).one()

    assert agent.id.version == 7
    assert agent.level is AgentLevel.LEAD
    assert agent.status is AgentStatus.OFFLINE
    assert (agent.version, agent.responsibilities, agent.objectives) == (1, [], [])
    assert repr(agent) == f"<Agent {agent.id}>"  # ni nom ni description dans les journaux


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        ({"name": ""}, "ck_agents_name_not_blank"),
        ({"name": " \t\n"}, "ck_agents_name_not_blank"),
        ({"job_title": ""}, "ck_agents_job_title_not_blank"),
        ({"job_title": "  "}, "ck_agents_job_title_not_blank"),
        ({"department": ""}, "ck_agents_department_format"),
        ({"department": "Strategy"}, "ck_agents_department_format"),
        ({"department": "a b"}, "ck_agents_department_format"),
        ({"department": "strategy\n"}, "ck_agents_department_format"),
        ({"level": "boss"}, "ck_agents_level"),
        ({"level": "LEAD"}, "ck_agents_level"),
        ({"description": ""}, "ck_agents_description_length"),
        ({"description": " \n "}, "ck_agents_description_length"),
        ({"description": "x" * 2001}, "ck_agents_description_length"),
        ({"avatar": ""}, "ck_agents_avatar_internal"),
        ({"avatar": "https://example.com/a.png"}, "ck_agents_avatar_internal"),
        ({"avatar": "//example.com/a.png"}, "ck_agents_avatar_internal"),
        ({"avatar": "../a.png"}, "ck_agents_avatar_internal"),
        ({"status": "disabled"}, "ck_agents_status"),
        ({"version": 0}, "ck_agents_version_positive"),
        ({"deleted_by": "x"}, "ck_agents_deletion_complete"),
        ({"disabled_reason": "x"}, "ck_agents_disabling_complete"),
    ],
)
async def test_check_constraints(
    session: AsyncSession, overrides: dict[str, Any], constraint: str
) -> None:
    with pytest.raises(IntegrityError) as exc_info:
        await insert_raw(session, **overrides)

    assert violated(exc_info) == constraint


async def test_deleted_at_cannot_precede_created_at(session: AsyncSession) -> None:
    await insert_raw(session)

    with pytest.raises(IntegrityError) as exc_info:
        await session.execute(
            text("UPDATE agents SET deleted_at = created_at - interval '1 second'")
        )

    assert violated(exc_info) == "ck_agents_deleted_after_created"


@pytest.mark.parametrize("level", list(AgentLevel))
async def test_every_level_is_accepted(session: AsyncSession, level: AgentLevel) -> None:
    await insert_raw(session, level=level.value)


@pytest.mark.parametrize("status", list(AgentStatus))
async def test_every_status_is_accepted(session: AsyncSession, status: AgentStatus) -> None:
    await insert_raw(session, status=status.value)


@pytest.mark.parametrize(
    ("column", "length"), [("name", 120), ("job_title", 120), ("department", 64), ("avatar", 255)]
)
async def test_varchar_lengths(session: AsyncSession, column: str, length: int) -> None:
    await insert_raw(session, **{column: "x" * length})

    with pytest.raises(DBAPIError, match="value too long"):
        await insert_raw(session, **{column: "x" * (length + 1)})


@pytest.mark.parametrize(
    "column",
    sorted(
        COLUMNS
        - {
            "department",
            "avatar",
            "supervisor_id",
            "model_config_id",
            "active_instruction_version_id",
            "disabled_at",
            "disabled_by",
            "disabled_reason",
            "deleted_at",
            "deleted_by",
            "deleted_reason",
        },
    ),
)
async def test_required_columns_refuse_null(session: AsyncSession, column: str) -> None:
    with pytest.raises(IntegrityError) as exc_info:
        await insert_raw(session, **{column: None})

    assert getattr(exc_info.value.orig, "sqlstate", None) == "23502"  # not_null_violation
    assert f'"{column}"' in str(exc_info.value.orig)


async def test_primary_key_is_unique(session: AsyncSession) -> None:
    agent_id = await insert_raw(session)

    with pytest.raises(IntegrityError) as exc_info:
        await insert_raw(session, id=agent_id, name="Bob")

    assert violated(exc_info) == "pk_agents"


async def test_supervisor_must_exist(session: AsyncSession) -> None:
    with pytest.raises(IntegrityError) as exc_info:
        await insert_raw(session, supervisor_id=uuid7())

    assert violated(exc_info) == "fk_agents_supervisor_id_agents"


async def test_supervisor_cannot_be_self(session: AsyncSession) -> None:
    agent_id = uuid7()

    with pytest.raises(IntegrityError) as exc_info:
        await insert_raw(session, id=agent_id, supervisor_id=agent_id)

    assert violated(exc_info) == "ck_agents_supervisor_not_self"


async def test_supervisor_row_cannot_be_physically_deleted(session: AsyncSession) -> None:
    boss = await insert_raw(session)
    await insert_raw(session, name="Bob", supervisor_id=boss)

    with pytest.raises(IntegrityError) as exc_info:
        await session.execute(text("DELETE FROM agents WHERE id = :id"), {"id": boss})

    assert violated(exc_info) == "fk_agents_supervisor_id_agents"


async def test_name_is_unique_ignoring_case_among_active_agents(session: AsyncSession) -> None:
    await insert_raw(session, name="Élodie")

    with pytest.raises(IntegrityError) as exc_info:
        await insert_raw(session, name="éLODIE")

    assert violated(exc_info) == "uq_agents_lower_name_active"


async def test_deleted_agents_do_not_reserve_their_name(session: AsyncSession) -> None:
    await insert_raw(session)
    await session.execute(text(DELETE))
    await insert_raw(session)
    await session.execute(text(DELETE))

    await insert_raw(session)


async def test_indexes(session: AsyncSession) -> None:
    rows = await session.execute(
        text("SELECT indexname, indexdef FROM pg_indexes WHERE tablename = 'agents'")
    )
    indexes = {name: definition for name, definition in rows}

    assert set(indexes) == {
        "pk_agents",
        "ix_agents_status",
        "ix_agents_supervisor_id",
        "ix_agents_deleted_at",
        "uq_agents_lower_name_active",
    }
    for column in ("status", "supervisor_id", "deleted_at"):
        assert indexes[f"ix_agents_{column}"].endswith(f"USING btree ({column})")
    unique = indexes["uq_agents_lower_name_active"]
    assert unique.startswith("CREATE UNIQUE INDEX")
    assert unique.endswith("(lower((name)::text)) WHERE (deleted_at IS NULL)")


def test_no_secret_nor_permission_field() -> None:
    """CA5 : liste exacte des champs ; tout ajout doit être décidé ici, donc relu."""
    assert set(Agent.__table__.columns.keys()) == COLUMNS
    # ``state`` est calculé à la lecture, sans colonne.
    assert set(AgentRecord.model_fields) == COLUMNS | {"state"}
