"""Rôle applicatif de l'API et du worker (TASK-141, ADR-0021 §10, ADR-0023 §3)."""

import asyncio
import os
import subprocess
import sys
from typing import Any

import pytest
from pydantic import SecretStr, ValidationError
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from aicos.config import MigrationSettings
from aicos.db import create_engine
from aicos.db_role import APP_ROLE, RoleConfigurationError, configure_role
from aicos.domain.agents import AgentRepository, AgentStatus
from aicos.domain.agents.enums import StatusSource
from aicos.domain.agents.ids import uuid7
from aicos.domain.agents.status import change_status
from tests.api_client import payload
from tests.postgres import BACKEND, app_role_url, disposable_database, migrate

PASSWORD = "s3cr3t-app-pw"  # noqa: S105 : valeur que les tests cherchent dans les sorties
DENIED = "42501"  # insufficient_privilege
TABLE_PRIVILEGES = ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER")

# Droits attendus par table, puis colonnes modifiables quand elles sont limitées. Une nouvelle table
# absente d'ici fait échouer le test : ses droits doivent être décidés, jamais oubliés.
READ, APPEND, WRITE = {"SELECT"}, {"SELECT", "INSERT"}, {"SELECT", "INSERT", "UPDATE"}
EXPECTED: dict[str, set[str]] = {
    "agent_instruction_versions": APPEND,
    "agent_model_configs": APPEND,
    "agent_permissions": APPEND,
    "agent_status_events": APPEND,
    "agents": WRITE,
    "alembic_version": set(),
    "audit_log": APPEND,
    "business_units": READ,
    "deliverables": APPEND,
    "llm_models": READ,
    "llm_providers": READ,
    "schema_info": set(),
    "task_events": APPEND,
    "task_runs": APPEND,
    "tasks": WRITE,
    "workers": WRITE,
}
EXPECTED_COLUMNS = {
    "agent_permissions": {"revoked_by", "revoked_at", "revoke_reason"},
    "deliverables": {"review_status", "reviewed_by", "reviewed_at", "review_comment"},
    "task_runs": {
        "status",
        "attempt",
        "worker_id",
        "started_at",
        "finished_at",
        "stop_requested_at",
        "stop_requested_by",
        "stop_reason",
        "lease_until",
        "failures",
        "resume_at",
        "error_code",
        "error_message",
    },
}


def run(url: str, statement: str, **parameters: Any) -> list[tuple[Any, ...]]:
    async def execute() -> list[tuple[Any, ...]]:
        engine = create_engine(url, pooled=False)
        try:
            async with engine.begin() as connection:
                result = await connection.execute(text(statement), parameters)
                return [tuple(row) for row in result] if result.returns_rows else []
        finally:
            await engine.dispose()

    return asyncio.run(execute())


def sqlstate(url: str, statement: str) -> str | None:
    """Code d'erreur PostgreSQL, ou ``None`` si la requête passe."""
    try:
        run(url, statement)
    except DBAPIError as exc:
        return str(getattr(exc.orig, "sqlstate", "inconnu"))
    return None


def settings(url: str, password: str = PASSWORD) -> MigrationSettings:
    return MigrationSettings(database_url=SecretStr(url), app_database_password=SecretStr(password))


def add_agent(url: str) -> None:
    run(
        url,
        "INSERT INTO agents (id, name, job_title, level, description)"
        " VALUES (:id, 'Ada', 'COO', 'lead', 'Coordonne.')",
        id=uuid7(),
    )


# --- Droits ---------------------------------------------------------------------------------------


def test_privileges_are_exactly_the_expected_ones(migrated_url: str) -> None:
    granted: dict[str, set[str]] = {
        name: set()
        for (name,) in run(
            migrated_url,
            "SELECT relname FROM pg_class WHERE relnamespace = 'public'::regnamespace"
            " AND relkind IN ('r', 'p', 'v', 'm', 'f')",
        )
    }
    for privilege in TABLE_PRIVILEGES:
        for (name,) in run(
            migrated_url,
            "SELECT relname FROM pg_class WHERE relnamespace = 'public'::regnamespace"
            " AND relkind IN ('r', 'p', 'v', 'm', 'f')"
            " AND has_table_privilege(:role, oid, :privilege)",
            role=APP_ROLE,
            privilege=privilege,
        ):
            granted[name].add(privilege)
    assert granted == EXPECTED

    columns: dict[str, set[str]] = {}
    for table, column in run(
        migrated_url,
        "SELECT table_name, column_name FROM information_schema.column_privileges"
        " WHERE grantee = :role AND privilege_type = 'UPDATE'",
        role=APP_ROLE,
    ):
        if "UPDATE" not in EXPECTED[table]:
            columns.setdefault(table, set()).add(column)
    assert columns == EXPECTED_COLUMNS


def test_role_has_no_power_over_the_server_and_owns_nothing(app_url: str) -> None:
    role = make_url(app_url).username
    attributes = (
        "SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls"
        " FROM pg_roles WHERE rolname = :role"
    )
    for name in (APP_ROLE, role):
        assert run(app_url, attributes, role=name) == [(False,) * 5]
        owned = (
            "SELECT count(*) FROM pg_shdepend JOIN pg_roles ON pg_roles.oid = refobjid"
            " WHERE deptype = 'o' AND rolname = :role"
        )
        assert run(app_url, owned, role=name) == [(0,)]
    memberships = (
        "SELECT count(*) FROM pg_auth_members JOIN pg_roles ON pg_roles.oid = member"
        " WHERE rolname = :role"
    )
    assert run(app_url, memberships, role=APP_ROLE) == [(0,)]
    assert run(app_url, "SELECT session_user") == [(role,)]


@pytest.mark.parametrize(
    "statement",
    [
        "CREATE TABLE intrus (id integer)",
        "CREATE TEMPORARY TABLE intrus (id integer)",
        "CREATE SCHEMA intrus",
        "CREATE FUNCTION intrus() RETURNS integer LANGUAGE sql AS 'SELECT 1'",
        "CREATE ROLE intrus",
        "ALTER TABLE agents ADD COLUMN intrus integer",
        "ALTER TABLE agent_status_events DISABLE TRIGGER append_only",
        "DROP TABLE agent_status_events",
        "DROP TRIGGER append_only ON agent_status_events",
        "TRUNCATE agent_status_events",
        "SET ROLE aicos",
        "UPDATE agent_status_events SET reason = 'x'",
        "DELETE FROM agent_status_events",
        "DELETE FROM agents",
        "ALTER TABLE audit_log DISABLE TRIGGER append_only",
        "TRUNCATE audit_log",
        "UPDATE audit_log SET hash = prev_hash",
        "DELETE FROM audit_log",
        "ALTER TABLE task_events DISABLE TRIGGER append_only",
        "TRUNCATE task_events",
        "UPDATE task_events SET actor = 'x'",
        "DELETE FROM task_events",
        "UPDATE agent_instruction_versions SET number = 2",
        "UPDATE agent_permissions SET capability = 'tasks.retry'",
        "UPDATE deliverables SET summary = 'x'",
        "INSERT INTO business_units (id, code) VALUES (gen_random_uuid(), 'intrus')",
        "INSERT INTO llm_providers SELECT * FROM llm_providers",
        "SELECT * FROM alembic_version",
        "UPDATE schema_info SET initialized_at = now()",
    ],
)
def test_forbidden_statements_are_refused(app_url: str, statement: str) -> None:
    assert sqlstate(app_url, statement) == DENIED


@pytest.mark.usefixtures("committing_engine")
@pytest.mark.anyio
async def test_status_events_can_only_be_added(app_url: str) -> None:
    engine = create_engine(app_url, pooled=False)
    try:
        async with AsyncSession(engine) as session, session.begin():
            agent = await AgentRepository(session).create(payload())
            assert await change_status(
                session,
                agent.id,
                AgentStatus.IDLE,
                source=StatusSource.HEARTBEAT,
                reason="worker_started",
                correlation_id=uuid7(),
            )
        async with engine.connect() as connection:
            count = await connection.scalar(text("SELECT count(*) FROM agent_status_events"))
            assert count == 1
        for statement in (
            "UPDATE agent_status_events SET reason = 'x'",
            "DELETE FROM agent_status_events",
        ):
            with pytest.raises(DBAPIError) as refused:
                async with engine.begin() as connection:
                    await connection.execute(text(statement))
            assert getattr(refused.value.orig, "sqlstate", None) == DENIED
    finally:
        await engine.dispose()


# --- Base existante et commande -------------------------------------------------------------------


def test_existing_database_is_migrated_without_losing_data() -> None:
    with disposable_database() as url:
        migrate(url, "upgrade", "0008")
        add_agent(url)
        before = run(url, "SELECT * FROM agents")

        migrate(url, "upgrade", "head")
        with app_role_url(url) as app:
            assert run(app, "SELECT * FROM agents") == before
            run(app, "UPDATE agents SET job_title = 'CTO'")

            migrate(url, "downgrade", "0008")
            assert sqlstate(app, "SELECT * FROM agents") == DENIED
            assert sqlstate(app, "CREATE TEMPORARY TABLE t (id integer)") is None
            migrate(url, "upgrade", "head")
            assert run(app, "SELECT job_title FROM agents") == [("CTO",)]
            assert sqlstate(app, "CREATE TEMPORARY TABLE t (id integer)") == DENIED


def test_command_can_be_replayed_and_changes_the_password(migrated_url: str) -> None:
    with app_role_url(migrated_url) as url:
        parsed = make_url(url)
        role = parsed.username
        assert role is not None
        run(migrated_url, f'ALTER ROLE "{role}" SUPERUSER CREATEDB CREATEROLE')
        for _ in range(2):
            asyncio.run(configure_role(settings(migrated_url), role))

        with pytest.raises(Exception, match="password authentication failed"):
            run(url, "SELECT 1")
        changed = parsed.set(password=PASSWORD).render_as_string(hide_password=False)
        assert run(
            changed,
            "SELECT rolsuper, rolcreatedb, rolcreaterole FROM pg_roles"
            " WHERE rolname = current_user",
        ) == [(False, False, False)]


def test_owner_role_and_shared_password_are_refused(migrated_url: str) -> None:
    owner = make_url(migrated_url)
    assert owner.username is not None
    assert owner.password is not None
    with pytest.raises(RoleConfigurationError, match="migrer avec un autre rôle"):
        asyncio.run(configure_role(settings(migrated_url), owner.username))
    with pytest.raises(RoleConfigurationError, match="différents"):
        asyncio.run(configure_role(settings(migrated_url, str(owner.password))))


@pytest.mark.parametrize("password", ["", "a b", "p@ss", "a/b", "a:b", "é", "abc\n"])
def test_password_must_fit_in_a_url(password: str) -> None:
    with pytest.raises(ValidationError, match="app_database_password") as refused:
        settings("postgresql://user:pw@localhost/aicos", password)
    assert "input_value" not in str(refused.value)  # la valeur refusée n'est pas recopiée


def test_command_failure_never_shows_the_passwords() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "aicos.db_role"],
        cwd=BACKEND,
        env={
            **os.environ,
            "AICOS_DATABASE_URL": "postgresql://user:s3cr3t-owner@127.0.0.1:1/aicos",
            "AICOS_APP_DATABASE_PASSWORD": PASSWORD,
        },
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert result.returncode == 1
    assert result.stderr.startswith("aicos-db-role : échec PostgreSQL")
    assert "s3cr3t" not in result.stdout + result.stderr
