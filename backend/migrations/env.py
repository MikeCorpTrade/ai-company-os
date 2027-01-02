"""Environnement Alembic : URL lue dans ``AICOS_DATABASE_URL`` (aicos.config), driver asyncpg.

Aucune URL n'est écrite dans alembic.ini ni passée par la configuration Alembic : le secret
reste dans l'environnement et n'apparaît dans aucun journal.
"""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.engine import Connection
from sqlalchemy.schema import SchemaItem

# Chaque module de modèles est importé ici pour que ``metadata`` soit complet.
import aicos.domain.agents.model
import aicos.domain.runs.model
import aicos.domain.tasks.model
import aicos.domain.workers
import aicos.governance.audit_chain  # noqa: F401
from aicos.config import get_settings
from aicos.db import async_database_url, create_engine, metadata

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = metadata


def _include_object(
    _item: SchemaItem,
    name: str | None,
    type_: str,
    reflected: bool,
    _compare_to: SchemaItem | None,
) -> bool:
    """Ignore la seule table sans modèle (``schema_info``, 0001) dans ``alembic check``.

    Toute autre table présente en base mais absente des modèles reste signalée.
    """
    return not (type_ == "table" and reflected and name == "schema_info")


def _database_url() -> str:
    return get_settings().database_url.get_secret_value()


def run_migrations_offline() -> None:
    """Mode ``--sql`` : génère le SQL sans se connecter."""
    context.configure(
        url=async_database_url(_database_url()),
        target_metadata=target_metadata,
        include_object=_include_object,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def _run_sync(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        include_object=_include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    engine = create_engine(_database_url(), pooled=False)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(_run_sync)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
