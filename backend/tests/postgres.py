"""Bases PostgreSQL jetables pour les tests (TS-028).

Le serveur est celui de ``AICOS_DATABASE_URL``. La base nommée dans cette URL ne sert qu'à émettre
``CREATE DATABASE`` et ``DROP DATABASE`` : elle n'est jamais migrée ni modifiée.
"""

import asyncio
import os
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import SecretStr, ValidationError
from sqlalchemy import text
from sqlalchemy.engine import make_url

from aicos.config import MigrationSettings, get_settings
from aicos.db import create_engine
from aicos.db_role import APP_ROLE, configure_role

BACKEND = Path(__file__).resolve().parents[1]
CONNECT_TIMEOUT_SECONDS = 10
# Sans worker vivant, l'API et le repository renvoient toujours ``offline`` (ADR-0020).
LIVE_WORKER = text(
    "INSERT INTO workers (id, last_heartbeat_at, offline_after)"
    " VALUES (gen_random_uuid(), now(), '1 hour')"
)

HELP = "Ces tests exigent un vrai PostgreSQL : voir « Tests » dans backend/README.md."


def server_url() -> str:
    try:
        return get_settings().database_url.get_secret_value()
    except ValidationError:
        pass
    pytest.fail(f"AICOS_DATABASE_URL est absente ou la configuration est invalide. {HELP}", False)


async def _execute(url: str, statement: str) -> None:
    engine = create_engine(url, pooled=False)
    try:
        async with asyncio.timeout(CONNECT_TIMEOUT_SECONDS), engine.connect() as connection:
            autocommit = await connection.execution_options(isolation_level="AUTOCOMMIT")
            await autocommit.execute(text(statement))
    finally:
        await engine.dispose()


@contextmanager
def disposable_database() -> Iterator[str]:
    """Crée une base vide au nom unique, fournit son URL, puis la supprime."""
    server = server_url()
    name = f"aicos_pytest_{uuid4().hex}"
    failure = None
    try:
        asyncio.run(_execute(server, f'CREATE DATABASE "{name}"'))
    except Exception as exc:
        # Seul le type est repris : jamais l'URL, qui contient le mot de passe.
        failure = type(exc).__name__
    if failure is not None:
        pytest.fail(f"PostgreSQL injoignable ou CREATE DATABASE refusé ({failure}). {HELP}", False)
    try:
        yield make_url(server).set(database=name).render_as_string(hide_password=False)
    finally:
        asyncio.run(_execute(server, f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))


@contextmanager
def app_role_url(owner_url: str) -> Iterator[str]:
    """Rôle de connexion jetable, membre de ``aicos_app`` : il n'a que ses droits.

    ``aicos_app`` est commun au serveur : les tests ne changent ni sa connexion ni son mot de passe.
    """
    role, password = f"aicos_pytest_app_{uuid4().hex}", uuid4().hex
    asyncio.run(_execute(owner_url, f'CREATE ROLE "{role}" IN ROLE {APP_ROLE}'))
    try:
        settings = MigrationSettings(
            database_url=SecretStr(owner_url), app_database_password=SecretStr(password)
        )
        asyncio.run(configure_role(settings, role))
        yield (
            make_url(owner_url)
            .set(username=role, password=password)
            .render_as_string(hide_password=False)
        )
    finally:
        asyncio.run(_execute(owner_url, f'DROP ROLE "{role}"'))


def alembic(url: str, *args: str) -> subprocess.CompletedProcess[str]:
    """Lance Alembic dans un sous-processus : ``env.py`` appelle ``asyncio.run``."""
    return subprocess.run(  # noqa: S603 (arguments fixes, sans shell)
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND,
        env={**os.environ, "AICOS_DATABASE_URL": url},
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def migrate(url: str, *args: str) -> None:
    result = alembic(url, *args)
    assert result.returncode == 0, result.stderr
