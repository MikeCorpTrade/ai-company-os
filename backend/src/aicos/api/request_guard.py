"""Contrôle des écritures avant tout traitement : type de contenu et taille du corps.

Sans login (avant E1), une page web tierce pourrait sinon écrire par une requête « simple »
(``text/plain``, formulaire), que le navigateur envoie sans demande CORS préalable. Le DNS
rebinding (contrôle de ``Host`` et ``Origin``) relève de TS-014.
"""

from fastapi import HTTPException
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from aicos.api.errors import error_response

_READ_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


class RequestGuardMiddleware:
    """Préféré à ``max_body_size`` de FastAPI, dont le 413 est en texte brut."""

    def __init__(self, app: ASGIApp, max_body_bytes: int) -> None:
        self._app = app
        self._max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] in _READ_METHODS:
            await self._app(scope, receive, send)
            return
        code = self._refusal(Headers(scope=scope))
        if code is not None:
            await error_response(code)(scope, receive, send)
            return

        received = 0

        async def bounded_receive() -> Message:
            """Compte les octets reçus : ``Content-Length`` peut être absent."""
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > self._max_body_bytes:
                raise HTTPException(status_code=413)
            return message

        await self._app(scope, bounded_receive, send)

    def _refusal(self, headers: Headers) -> str | None:
        media_type = headers.get("content-type", "").partition(";")[0].strip().lower()
        if media_type != "application/json":
            return "unsupported_media_type"
        length = headers.get("content-length", "")
        if length.isdecimal() and int(length) > self._max_body_bytes:
            return "payload_too_large"
        return None
