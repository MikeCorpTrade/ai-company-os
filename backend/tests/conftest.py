"""Fixtures PostgreSQL : une base jetable migrée par session, isolation par transaction."""

from collections.abc import AsyncIterator, Iterator

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aicos.db import create_engine
from aicos.domain.agents import AgentRepository
from tests.postgres import app_role_url, disposable_database, migrate


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(scope="session")
def migrated_url() -> Iterator[str]:
    with disposable_database() as url:
        migrate(url, "upgrade", "head")
        yield url


@pytest.fixture(scope="session")
def app_url(migrated_url: str) -> Iterator[str]:
    """La même base, avec les seuls droits de l'API et du worker (TASK-141)."""
    with app_role_url(migrated_url) as url:
        yield url


@pytest.fixture
async def engine(anyio_backend: str, migrated_url: str) -> AsyncIterator[AsyncEngine]:
    engine = create_engine(migrated_url, pooled=False)
    yield engine
    await engine.dispose()


@pytest.fixture
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Session dont la transaction est toujours annulée en fin de test."""
    async with AsyncSession(engine) as session:
        yield session
        await session.rollback()


@pytest.fixture
def repo(session: AsyncSession) -> AgentRepository:
    return AgentRepository(session)


@pytest.fixture
async def committing_engine(engine: AsyncEngine) -> AsyncIterator[AsyncEngine]:
    """Pour les tests qui valident vraiment leurs transactions : vide les tables ensuite."""
    yield engine
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE agents, agent_instruction_versions, agent_model_configs,"
                " agent_permissions, agent_status_events, audit_log, deliverables, llm_models,"
                " llm_providers, task_events, task_runs, tasks, workers"
            )
        )
