"""Migrations ``0002`` à ``0014`` sur PostgreSQL : aller-retour à vide et peuplée, dérive
modèle/migration (TS-028, CA4 ; TASK-035 et TASK-037)."""

import asyncio
import os
import subprocess
import sys
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

import aicos.domain.runs.model
import aicos.domain.tasks.model
import aicos.governance.audit_chain  # noqa: F401 (remplit ``metadata``)
from aicos.db import create_engine, metadata
from aicos.domain.agents.ids import uuid7
from tests.postgres import BACKEND, alembic, disposable_database, migrate, server_url

INSERT_AGENT = (
    "INSERT INTO agents (id, name, job_title, level, description, supervisor_id)"
    " VALUES (:id, :name, 'COO', 'lead', 'Coordonne.', :supervisor_id)"
)


@pytest.fixture
def empty_url() -> Iterator[str]:
    """Base jetable propre au test, sans aucune migration."""
    with disposable_database() as url:
        yield url


def run(url: str, statement: str, *parameters: dict[str, Any]) -> list[tuple[Any, ...]]:
    async def execute() -> list[tuple[Any, ...]]:
        engine = create_engine(url, pooled=False)
        try:
            async with engine.begin() as connection:
                result = await connection.execute(text(statement), list(parameters) or None)
                return [tuple(row) for row in result] if result.returns_rows else []
        finally:
            await engine.dispose()

    return asyncio.run(execute())


def tables(url: str) -> set[str]:
    return {
        name for (name,) in run(url, "SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
    }


def revision(url: str) -> str:
    [(value,)] = run(url, "SELECT version_num FROM alembic_version")
    return str(value)


@pytest.mark.parametrize("populated", [False, True], ids=["vide", "peuplée"])
def test_upgrade_downgrade_upgrade(empty_url: str, populated: bool) -> None:
    migrate(empty_url, "upgrade", "0001")
    # Date reconnaissable : prouve que la ligne de 0001 survit au lieu d'être recréée.
    run(empty_url, "UPDATE schema_info SET initialized_at = '2020-01-02T03:04:05Z'")
    schema_info = run(empty_url, "SELECT * FROM schema_info")

    migrate(empty_url, "upgrade", "0002")
    assert "agents" in tables(empty_url)
    if populated:
        boss = {"id": uuid7(), "name": "Boss", "supervisor_id": None}
        run(empty_url, INSERT_AGENT, boss)
        run(empty_url, INSERT_AGENT, {"id": uuid7(), "name": "Ada", "supervisor_id": boss["id"]})
        agents = run(empty_url, "SELECT * FROM agents ORDER BY id")
        migrate(empty_url, "upgrade", "head")
        assert len(agents) == 2
        # Lignes intactes ; s'ajoutent la référence d'instructions, vide (0004), le budget à 0
        # (0006), la désactivation et la suppression, vides (0007).
        assert run(empty_url, "SELECT * FROM agents ORDER BY id") == [
            (*row, None, 0, *[None] * 5) for row in agents
        ]

    migrate(empty_url, "downgrade", "0001")
    assert revision(empty_url) == "0001"
    assert tables(empty_url) == {"alembic_version", "schema_info"}
    assert run(empty_url, "SELECT * FROM schema_info") == schema_info
    assert run(empty_url, "SELECT extname FROM pg_extension WHERE extname = 'vector'")

    migrate(empty_url, "upgrade", "0002")
    assert revision(empty_url) == "0002"
    assert run(empty_url, "SELECT count(*) FROM agents") == [(0,)]
    assert run(empty_url, "SELECT * FROM schema_info") == schema_info


def test_downgrade_0003_leaves_no_status_without_heartbeat(empty_url: str) -> None:
    migrate(empty_url, "upgrade", "head")
    run(empty_url, INSERT_AGENT, {"id": uuid7(), "name": "Ada", "supervisor_id": None})
    run(empty_url, "UPDATE agents SET status = 'idle'")

    migrate(empty_url, "downgrade", "0002")

    assert run(empty_url, "SELECT name, status FROM agents") == [("Ada", "offline")]
    assert tables(empty_url) == {"alembic_version", "schema_info", "agents"}
    assert run(empty_url, "SELECT proname FROM pg_proc WHERE proname LIKE '%append_only'") == []
    migrate(empty_url, "upgrade", "head")


def test_downgrade_0004_keeps_agents(empty_url: str) -> None:
    migrate(empty_url, "upgrade", "head")
    agent_id, version_id = uuid7(), uuid7()
    run(empty_url, INSERT_AGENT, {"id": agent_id, "name": "Ada", "supervisor_id": None})
    run(
        empty_url,
        "INSERT INTO agent_instruction_versions"
        " (id, agent_id, number, content, content_sha256, author)"
        " VALUES (:id, :agent_id, 1, 'Coordonne.', repeat('0', 64), 'ceo-local')",
        {"id": version_id, "agent_id": agent_id},
    )
    run(empty_url, "UPDATE agents SET active_instruction_version_id = :id", {"id": version_id})

    migrate(empty_url, "downgrade", "0003")

    assert run(empty_url, "SELECT name FROM agents") == [("Ada",)]
    assert "agent_instruction_versions" not in tables(empty_url)
    assert run(empty_url, "SELECT proname FROM pg_proc WHERE proname LIKE '%immutable'") == []
    migrate(empty_url, "upgrade", "head")


def test_downgrade_0005_leaves_nothing_behind(empty_url: str) -> None:
    migrate(empty_url, "upgrade", "head")
    agent_id = uuid7()
    run(empty_url, INSERT_AGENT, {"id": agent_id, "name": "Ada", "supervisor_id": None})
    run(
        empty_url,
        "INSERT INTO agent_permissions"
        " (id, agent_id, capability, business_unit, granted_by, grant_reason)"
        " VALUES (:id, :agent_id, 'tasks.read', 'sales', 'ceo-local', 'Besoin validé.')",
        {"id": uuid7(), "agent_id": agent_id},
    )

    migrate(empty_url, "downgrade", "0004")

    assert run(empty_url, "SELECT name FROM agents") == [("Ada",)]
    assert "agent_permissions" not in tables(empty_url)
    assert run(empty_url, "SELECT proname FROM pg_proc WHERE proname LIKE '%revoke_only'") == []
    migrate(empty_url, "upgrade", "head")


def test_downgrade_0006_keeps_agents_and_can_be_replayed(empty_url: str) -> None:
    migrate(empty_url, "upgrade", "head")
    ids = {"agent": uuid7(), "provider": uuid7(), "model": uuid7(), "config": uuid7()}
    run(empty_url, INSERT_AGENT, {"id": ids["agent"], "name": "Ada", "supervisor_id": None})
    for statement in (
        "INSERT INTO llm_providers (id, code, cost_class) VALUES (:provider, 'local', 'free')",
        "INSERT INTO llm_models (id, provider_id, code, cost_class, max_output_tokens)"
        " VALUES (:model, :provider, 'small', 'free', 10)",
        "INSERT INTO agent_model_configs (id, agent_id, number, model_id, author)"
        " VALUES (:config, :agent, 1, :model, 'ceo-local')",
        "UPDATE agents SET model_config_id = :config",
    ):
        run(empty_url, statement, {key: ids[key] for key in ids if f":{key}" in statement})

    migrate(empty_url, "downgrade", "0005")

    assert run(empty_url, "SELECT name, model_config_id FROM agents") == [("Ada", None)]
    assert not {"llm_providers", "llm_models", "agent_model_configs"} & tables(empty_url)
    assert run(empty_url, "SELECT proname FROM pg_proc WHERE proname LIKE 'llm_%'") == []
    migrate(empty_url, "upgrade", "head")
    assert run(empty_url, "SELECT external_budget_cents FROM agents") == [(0,)]


def test_downgrade_0007_never_reactivates_an_agent(empty_url: str) -> None:
    migrate(empty_url, "upgrade", "0006")
    run(empty_url, INSERT_AGENT, {"id": uuid7(), "name": "Ada", "supervisor_id": None})
    run(empty_url, "UPDATE agents SET deleted_at = now()")
    migrate(empty_url, "upgrade", "0007")
    assert run(empty_url, "SELECT deleted_by FROM agents") == [("inconnu",)]
    run(empty_url, INSERT_AGENT, {"id": uuid7(), "name": "Bob", "supervisor_id": None})
    disable = "UPDATE agents SET disabled_at = {}, disabled_by = {}, disabled_reason = {}"
    run(empty_url, disable.format("now()", "'x'", "'x'") + " WHERE name = 'Bob'")

    refused = alembic(empty_url, "downgrade", "0006")
    assert refused.returncode != 0
    assert "désactivés" in refused.stderr
    assert revision(empty_url) == "0007"

    run(empty_url, disable.format("NULL", "NULL", "NULL"))
    migrate(empty_url, "downgrade", "0006")
    migrate(empty_url, "upgrade", "head")


def test_0008_takes_over_the_business_units_of_permissions(empty_url: str) -> None:
    migrate(empty_url, "upgrade", "0007")
    agent_id = uuid7()
    run(empty_url, INSERT_AGENT, {"id": agent_id, "name": "Ada", "supervisor_id": None})
    for capability, unit in (("tasks.read", "sales"), ("tasks.read", "hq"), ("kb.read", "sales")):
        run(
            empty_url,
            "INSERT INTO agent_permissions"
            " (id, agent_id, capability, business_unit, granted_by, grant_reason)"
            " VALUES (:id, :agent_id, :capability, :unit, 'ceo-local', 'Besoin validé.')",
            {"id": uuid7(), "agent_id": agent_id, "capability": capability, "unit": unit},
        )
    permissions = run(empty_url, "SELECT * FROM agent_permissions ORDER BY id")

    migrate(empty_url, "upgrade", "head")
    assert run(empty_url, "SELECT code FROM business_units ORDER BY code") == [("hq",), ("sales",)]
    run(
        empty_url,
        "INSERT INTO tasks (id, business_unit_id, title, status_changed_by, status_source,"
        " created_by) SELECT gen_random_uuid(), id, 'T', 'ceo-local', 'ceo', 'ceo-local'"
        " FROM business_units",
    )

    migrate(empty_url, "downgrade", "0007")
    assert not {"business_units", "tasks", "deliverables", "task_events", "task_runs"} & tables(
        empty_url
    )
    assert run(empty_url, "SELECT * FROM agent_permissions ORDER BY id") == permissions
    migrate(empty_url, "upgrade", "head")


def test_alembic_check_detects_real_drift_only(empty_url: str) -> None:
    migrate(empty_url, "upgrade", "head")
    migrate(empty_url, "check")  # schema_info, sans modèle, est la seule table ignorée

    run(empty_url, "CREATE TABLE rogue (id integer)")
    result = alembic(empty_url, "check")

    assert result.returncode != 0
    assert "rogue" in result.stderr + result.stdout


async def _describe(connection: AsyncConnection, table: str) -> dict[str, list[tuple[Any, ...]]]:
    """Définition complète de ``table`` dans le schéma courant, lue dans le catalogue."""
    queries = {
        "columns": """
            SELECT a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull,
                   pg_get_expr(d.adbin, d.adrelid), a.attidentity::text
            FROM pg_attribute a
            LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
            WHERE a.attrelid = CAST(:table AS regclass) AND a.attnum > 0 ORDER BY 1""",
        "constraints": """
            SELECT conname, contype::text, pg_get_constraintdef(oid)
            FROM pg_constraint WHERE conrelid = CAST(:table AS regclass) ORDER BY 1""",
        "indexes": """
            SELECT indexname, replace(indexdef, ' ON ' || schemaname || '.', ' ON ')
            FROM pg_indexes
            WHERE tablename = :table AND schemaname = current_schema() ORDER BY 1""",
    }
    return {
        name: [tuple(row) for row in await connection.execute(text(query), {"table": table})]
        for name, query in queries.items()
    }


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("table", "columns", "checks", "indexes"),
    [
        ("agents", 23, 13, 5),
        ("workers", 4, 1, 1),
        ("agent_status_events", 9, 5, 2),
        ("agent_instruction_versions", 8, 3, 3),
        ("agent_permissions", 10, 6, 3),
        ("llm_providers", 5, 2, 2),
        ("llm_models", 7, 3, 2),
        ("agent_model_configs", 8, 3, 3),
        ("business_units", 3, 1, 2),
        ("tasks", 19, 13, 5),
        ("deliverables", 12, 9, 4),
        ("task_events", 16, 10, 2),
        ("task_runs", 20, 15, 5),
        ("audit_log", 5, 4, 1),
    ],
)
async def test_model_and_migration_define_the_same_table(
    engine: AsyncEngine, table: str, columns: int, checks: int, indexes: int
) -> None:
    """``alembic check`` ignore les CHECK et compare mal les index d'expression : on compare donc
    dans le catalogue la table migrée et celle que le modèle créerait."""
    async with engine.connect() as connection:
        migrated = await _describe(connection, table)
        await connection.execute(text("CREATE SCHEMA from_model"))
        await connection.execute(text("SET LOCAL search_path TO from_model"))
        await connection.run_sync(metadata.create_all, checkfirst=False)
        from_model = await _describe(connection, table)
        await connection.rollback()

    assert len(migrated["columns"]) == columns
    assert len([row for row in migrated["constraints"] if row[1] == "c"]) == checks
    assert len(migrated["indexes"]) == indexes
    assert migrated == from_model


def test_disposable_database_is_unique_and_removed() -> None:
    server = server_url()
    with disposable_database() as url:
        name = make_url(url).database
        assert name != make_url(server).database
        exists = "SELECT count(*) FROM pg_database WHERE datname = :name"
        assert run(server, exists.replace(":name", f"'{name}'")) == [(1,)]
    assert run(server, exists.replace(":name", f"'{name}'")) == [(0,)]


@pytest.mark.parametrize(
    ("url", "reason"),
    [
        ("postgresql://aicos:s3cr3t-pw@127.0.0.1:1/aicos", "PostgreSQL injoignable"),
        (None, "AICOS_DATABASE_URL est absente"),
    ],
)
def test_missing_postgres_fails_instead_of_skipping(url: str | None, reason: str) -> None:
    env = {key: value for key, value in os.environ.items() if key != "AICOS_DATABASE_URL"}
    if url is not None:
        env["AICOS_DATABASE_URL"] = url

    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-k", "test_get_unknown_agent"],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert result.returncode == 1, result.stdout
    assert reason in result.stdout
    assert "skipped" not in result.stdout
    assert "s3cr3t-pw" not in result.stdout + result.stderr
