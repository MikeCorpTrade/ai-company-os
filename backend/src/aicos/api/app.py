"""Factory de l'application FastAPI."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from aicos import __version__
from aicos.api.agents import router as agents_router
from aicos.api.errors import install_error_handlers
from aicos.api.request_guard import RequestGuardMiddleware
from aicos.api.services import Services
from aicos.config import Settings, get_settings
from aicos.db import create_engine
from aicos.governance.audit import AuditSink, JsonLogAuditSink

# Au-delà du plus grand profil valide (environ 52 500 caractères, 12 octets au plus par caractère
# échappé en JSON).
MAX_BODY_BYTES = 1024 * 1024


class Health(BaseModel):
    status: Literal["ok"]


def create_app(settings: Settings | None = None, audit: AuditSink | None = None) -> FastAPI:
    """Crée l'application. Configuration et moteur ne sont chargés qu'au démarrage (lifespan)."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Aucune connexion ici : l'API démarre et répond à /healthz même si la base est arrêtée.
        engine = create_engine((settings or get_settings()).database_url.get_secret_value())
        app.state.services = Services(engine=engine, audit=audit or JsonLogAuditSink())
        try:
            yield
        finally:
            await engine.dispose()

    app = FastAPI(
        title="AI Company OS",
        version=__version__,
        lifespan=lifespan,
    )
    app.add_middleware(RequestGuardMiddleware, max_body_bytes=MAX_BODY_BYTES)
    install_error_handlers(app)
    app.include_router(agents_router)

    @app.get("/healthz", tags=["ops"])
    def healthz() -> Health:
        """Sonde de vivacité : ne dépend d'aucun service externe."""
        return Health(status="ok")

    return app
