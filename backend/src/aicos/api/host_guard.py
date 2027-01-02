"""Contrôle de ``Host`` et ``Origin`` sur toute requête (TS-014).

Sans login (avant E1), une page web hostile dont le nom DNS pointe vers 127.0.0.1 (DNS rebinding)
pourrait lire et modifier les agents : le navigateur la croit de même origine que l'API. Son
``Host`` la trahit, car il porte le nom du site et non ``localhost``.
"""

from collections.abc import Collection

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from aicos.api.errors import error_response
from aicos.config import HOST_HEADER


class HostGuardMiddleware:
    """À placer juste après la corrélation : un refus ne doit rien exécuter d'autre."""

    def __init__(
        self, app: ASGIApp, allowed_hosts: Collection[str], allowed_origins: Collection[str]
    ) -> None:
        self._app = app
        self._allowed_hosts = frozenset(allowed_hosts)
        self._allowed_origins = frozenset(allowed_origins)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            await self._app(scope, receive, send)
            return
        code = self._refusal(Headers(scope=scope), scope["scheme"])
        if code is None:
            await self._app(scope, receive, send)
        elif scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008, "reason": code})
        else:
            await error_response(code)(scope, receive, send)

    def _refusal(self, headers: Headers, scheme: str) -> str | None:
        hosts, origins = headers.getlist("host"), headers.getlist("origin")
        host = hosts[0].lower() if len(hosts) == 1 else ""
        match = HOST_HEADER.fullmatch(host)
        if match is None or match["name"] not in self._allowed_hosts:
            return "host_not_allowed"
        if not origins:
            # Serveur Next.js, curl, navigation directe : protégés par le seul contrôle de Host.
            return None
        # Même origine que l'API (page /docs) : Host vient d'être approuvé.
        accepted = self._allowed_origins | {f"{scheme}://{host}"}
        if len(origins) != 1 or origins[0].lower() not in accepted:
            return "origin_not_allowed"
        return None
