"""Factory de l'application FastAPI."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from aicos import __version__
from aicos.api.agents import router as agents_router
from aicos.api.correlation import CorrelationMiddleware
from aicos.api.errors import install_error_handlers
from aicos.api.host_guard import HostGuardMiddleware
from aicos.api.instructions import router as instructions_router
from aicos.api.model_config import router as models_router
from aicos.api.permissions import router as permissions_router
from aicos.api.request_guard import RequestGuardMiddleware
from aicos.api.services import Services
from aicos.config import ApiSettings, get_api_settings
from aicos.db import create_engine
from aicos.governance.audit import AuditSink, JsonLogAuditSink

# Au-delà du plus grand profil valide (environ 52 500 caractères, 12 octets au plus par caractère
# échappé en JSON).
MAX_BODY_BYTES = 1024 * 1024


class Health(BaseModel):
    status: Literal["ok"]


def create_app(settings: ApiSettings | None = None, audit: AuditSink | None = None) -> FastAPI:
    """Crée l'application ; lève ``ValidationError`` si la configuration est invalide."""
    config = settings or get_api_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Aucune connexion ici : l'API démarre et répond à /healthz même si la base est arrêtée.
        engine = create_engine(config.database_url.get_secret_value())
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
    app.add_middleware(
        HostGuardMiddleware,
        allowed_hosts=config.allowed_hosts,
        allowed_origins=config.allowed_origins,
    )
    # Ajouté en dernier, donc exécuté en premier.
    app.add_middleware(CorrelationMiddleware)
    install_error_handlers(app)
    app.include_router(agents_router)
    app.include_router(instructions_router)
    app.include_router(permissions_router)
    app.include_router(models_router)

    @app.get("/healthz", tags=["ops"])
    def healthz() -> Health:
        """Sonde de vivacité : ne dépend d'aucun service externe."""
        return Health(status="ok")

    return app
