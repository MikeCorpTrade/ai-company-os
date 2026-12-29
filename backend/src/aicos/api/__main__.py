"""Point d'entrée ``aicos-api`` : lance l'API avec uvicorn."""

import uvicorn

from aicos.config import get_api_settings


def main() -> None:
    settings = get_api_settings()
    uvicorn.run(
        "aicos.api:create_app",
        factory=True,
        host=settings.api_host,
        port=settings.api_port,
    )


if __name__ == "__main__":
    main()
