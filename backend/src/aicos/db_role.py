"""``aicos-db-role`` : connexion et mot de passe du rôle applicatif (TASK-141, ADR-0021 §10).

Lancée par le service ``migrate`` après ``alembic upgrade head``, avec le rôle propriétaire. Elle
peut être relancée sans risque : une base existante est mise à niveau, et un nouveau mot de passe
remplace l'ancien. Les droits sur les tables viennent des migrations, pas d'ici.
"""

import asyncio
import sys

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from aicos.config import MigrationSettings, get_migration_settings
from aicos.db import async_database_url, create_engine

APP_ROLE = "aicos_app"

# Un ``ALTER ROLE`` n'accepte aucun paramètre lié : le mot de passe passe par un réglage limité à la
# transaction, et n'apparaît donc pas dans le texte de la requête.
_SET_PARAMETERS = text(
    "SELECT set_config('aicos.role', :role, true), set_config('aicos.password', :password, true)"
)
_ALTER_ROLE = text(
    """
    DO $$ BEGIN
        EXECUTE format(
            'ALTER ROLE %I WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION'
            ' NOBYPASSRLS PASSWORD %L',
            current_setting('aicos.role'), current_setting('aicos.password')
        );
    END $$
    """
)


class RoleConfigurationError(ValueError):
    """Configuration refusée ; le message ne contient aucun secret."""


async def configure_role(settings: MigrationSettings, role: str = APP_ROLE) -> None:
    raw_url = settings.database_url.get_secret_value()
    password = settings.app_database_password.get_secret_value()
    if async_database_url(raw_url).password == password:
        msg = "le rôle applicatif et le propriétaire doivent avoir des mots de passe différents"
        raise RoleConfigurationError(msg)
    engine = create_engine(raw_url, pooled=False)
    try:
        async with engine.begin() as connection:
            if await connection.scalar(text("SELECT current_user")) == role:
                msg = f"{role} est réservé à l'API et au worker : migrer avec un autre rôle"
                raise RoleConfigurationError(msg)
            await connection.execute(_SET_PARAMETERS, {"role": role, "password": password})
            await connection.execute(_ALTER_ROLE)
    finally:
        await engine.dispose()


def main() -> None:
    try:
        asyncio.run(configure_role(get_migration_settings()))
    except RoleConfigurationError as exc:
        sys.exit(f"aicos-db-role : {exc}")
    except (SQLAlchemyError, OSError) as exc:
        # Le message de SQLAlchemy recopie les paramètres, dont le mot de passe.
        code = getattr(getattr(exc, "orig", None), "sqlstate", None)
        sys.exit(f"aicos-db-role : échec PostgreSQL ({type(exc).__name__}, SQLSTATE {code})")
    print(f"aicos-db-role : {APP_ROLE} est prêt")


if __name__ == "__main__":
    main()
