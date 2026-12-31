"""Corrélation et log de chaque requête (TS-070, ADR-0021 §8)."""

import logging
import time
from uuid import UUID

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from aicos.api.errors import error_response
from aicos.domain.agents.ids import uuid7
from aicos.logs import correlation_context

logger = logging.getLogger(__name__)

HEADER = "X-Correlation-ID"
# Interrogée toutes les 10 secondes par Docker : journalisée en ``debug`` tant qu'elle réussit.
_PROBE = "/healthz"


class CorrelationMiddleware:
    """À placer en premier : un refus des autres contrôles doit aussi être journalisé.

    L'identifiant est toujours créé ici : une valeur reçue du client est ignorée. Le log contient le
    modèle de la route, jamais l'adresse demandée ni ses paramètres, qui viennent du client.
    """

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        correlation_id = uuid7()
        started = time.perf_counter()
        status: int | None = None

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)[HEADER] = str(correlation_id)
            await send(message)

        with correlation_context(correlation_id):
            try:
                await self._app(scope, receive, send_with_id)
            except Exception:
                logger.exception("http.unhandled_exception")
                if status is not None:
                    raise  # réponse déjà commencée : le serveur doit couper la connexion
                await error_response("internal_error")(scope, receive, send_with_id)
            finally:
                route = getattr(scope.get("route"), "path", None)
                logger.log(
                    _level(route, status),
                    "http.request",
                    extra={
                        "method": scope["method"],
                        "route": route,
                        "agent_id": _agent_id(scope),
                        "status": status,
                        "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                    },
                )


def _agent_id(scope: Scope) -> UUID | None:
    """L'agent visé par l'adresse ; un texte quelconque du client n'est pas repris."""
    try:
        return UUID(scope.get("path_params", {}).get("agent_id", ""))
    except ValueError:
        return None


def _level(route: str | None, status: int | None) -> int:
    if status is None or status >= 500:
        return logging.ERROR
    return logging.DEBUG if route == _PROBE and status < 400 else logging.INFO
