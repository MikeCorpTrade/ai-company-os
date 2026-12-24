"""Configuration de l'application, lue depuis l'environnement (préfixe ``AICOS_``).

Règle (TS-002, CA2) : aucune variable secrète n'a de valeur par défaut. Un secret absent
fait échouer le démarrage au lieu de basculer silencieusement sur une valeur codée en dur.
"""

from enum import StrEnum
from pathlib import Path
from typing import Self

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(StrEnum):
    DEV = "dev"
    TEST = "test"
    PROD = "prod"


class LLMProvider(StrEnum):
    """Fournisseur LLM. Le fournisseur réel du MVP sera ajouté par TS-030."""

    NONE = "none"
    # Réponses factices déterministes, pour les tests E2E uniquement (TS-007).
    FAKE = "fake"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="AICOS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    env: Environment = Environment.DEV
    # Secret : pas de valeur par défaut (CA2).
    database_url: SecretStr

    api_host: str = "127.0.0.1"
    api_port: int = 8000
    worker_poll_interval_seconds: float = 1.0
    # Fichier touché à chaque tour du worker (healthcheck Docker) ; aucun si absent.
    worker_heartbeat_file: Path | None = None
    llm_provider: LLMProvider = LLMProvider.NONE

    @model_validator(mode="after")
    def _fake_llm_only_in_test(self) -> Self:
        """TS-007 : le fournisseur factice est refusé au démarrage hors ``AICOS_ENV=test``."""
        if self.llm_provider is LLMProvider.FAKE and self.env is not Environment.TEST:
            msg = "AICOS_LLM_PROVIDER=fake n'est autorisé qu'avec AICOS_ENV=test"
            raise ValueError(msg)
        return self


def get_settings() -> Settings:
    """Charge la configuration ; lève ``ValidationError`` si un secret manque."""
    return Settings()  # valeurs lues depuis l'environnement (plugin pydantic.mypy)
