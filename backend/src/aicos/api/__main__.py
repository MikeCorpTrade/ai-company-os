"""Point d'entrée ``aicos-api`` : lance l'API avec uvicorn."""

import sys

import uvicorn

from aicos.config import get_api_settings
from aicos.logs import configure_logging


def main() -> None:
    settings = get_api_settings()
    configure_logging(
        service="api",
        environment=settings.env,
        level=settings.log_level,
        stream=getattr(sys, settings.log_stream),
    )
    uvicorn.run(
        "aicos.api:create_app",
        factory=True,
        host=settings.api_host,
        port=settings.api_port,
        # Uvicorn passe par notre configuration. Son log d'accès contient l'adresse du client et les
        # paramètres de recherche : ``CorrelationMiddleware`` le remplace.
        log_config=None,
        access_log=False,
    )


if __name__ == "__main__":
    main()
