"""Factory de l'application FastAPI."""

from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from aicos import __version__


class Health(BaseModel):
    status: Literal["ok"]


def create_app() -> FastAPI:
    app = FastAPI(title="AI Company OS", version=__version__)

    @app.get("/healthz", tags=["ops"])
    def healthz() -> Health:
        """Sonde de vivacité : ne dépend d'aucun service externe."""
        return Health(status="ok")

    return app
