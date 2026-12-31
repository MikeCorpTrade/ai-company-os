"""Ressources partagées par les requêtes : sessions de base de données et audit."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Annotated, cast

from fastapi import Depends, Request
from sqlalchemy.exc import DBAPIError, InterfaceError, OperationalError, SQLAlchemyError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aicos.api.errors import DatabaseFailureError, DatabaseUnavailableError
from aicos.governance.audit import AuditSink

logger = logging.getLogger(__name__)

# Classes SQLSTATE : connexion, authentification, base absente, ressources épuisées, arrêt.
_UNAVAILABLE_SQLSTATES = ("08", "28", "3D", "53", "57P")


@dataclass(frozen=True)
class Services:
    engine: AsyncEngine
    audit: AuditSink

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[AsyncSession]:
        """Une transaction : commit en sortie normale, rollback sur toute exception.

        À fermer dans la route, avant l'audit et la réponse : une dépendance ``yield`` ne ferait le
        commit qu'après l'envoi de la réponse.
        """
        try:
            async with AsyncSession(self.engine) as session, session.begin():
                yield session
        except (OSError, SQLAlchemyError) as exc:
            # Le message contient le SQL et ses paramètres : seuls le type et le SQLSTATE sortent.
            sqlstate = _sqlstate(exc)
            logger.error(
                "database.error", extra={"error_type": type(exc).__name__, "sqlstate": sqlstate}
            )
            error = (
                DatabaseUnavailableError if _is_unavailable(exc, sqlstate) else DatabaseFailureError
            )
            raise error from None


def _sqlstate(exc: BaseException) -> str | None:
    return getattr(exc.orig, "sqlstate", None) if isinstance(exc, DBAPIError) else None


def _is_unavailable(exc: BaseException, sqlstate: str | None) -> bool:
    return (
        isinstance(exc, OSError | PoolTimeoutError | OperationalError | InterfaceError)
        or (isinstance(exc, DBAPIError) and exc.connection_invalidated)
        or (sqlstate is not None and sqlstate.startswith(_UNAVAILABLE_SQLSTATES))
    )


def _get_services(request: Request) -> Services:
    return cast(Services, request.app.state.services)


ServicesDep = Annotated[Services, Depends(_get_services)]
