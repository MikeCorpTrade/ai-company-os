"""Configuration de l'application, lue depuis l'environnement (préfixe ``AICOS_``).

Règle (TS-002, CA2) : aucune variable secrète n'a de valeur par défaut. Un secret absent
fait échouer le démarrage au lieu de basculer silencieusement sur une valeur codée en dur.
"""

import re
from enum import StrEnum
from ipaddress import ip_address
from pathlib import Path
from typing import Annotated, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Nom d'hôte ou adresse IP (IPv6 entre crochets), puis port facultatif. Aucun joker.
_HOST_NAME = r"(?P<name>\[[0-9a-f:.]+\]|[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?)"
HOST_HEADER = re.compile(rf"{_HOST_NAME}(?::[0-9]{{1,5}})?", re.ASCII)
_ORIGIN = re.compile(rf"https?://{HOST_HEADER.pattern}", re.ASCII)


class Environment(StrEnum):
    DEV = "dev"
    TEST = "test"
    PROD = "prod"


class NetworkMode(StrEnum):
    """Où tourne l'API (TS-014) : toujours déclaré, jamais détecté."""

    # Directement sur la machine : écoute sur la boucle locale seulement.
    LOCAL = "local"
    # Dans l'image Docker : écoute sur le réseau interne ; Compose ne publie que sur 127.0.0.1.
    CONTAINER = "container"


class LLMProviderName(StrEnum):
    """Fournisseur choisi par la configuration. Le fournisseur réel du MVP viendra avec TS-030."""

    NONE = "none"
    # Réponses factices déterministes, pour les tests E2E uniquement (TS-007).
    FAKE = "fake"


class LogLevel(StrEnum):
    """S'arrête à ``error`` : aucun réglage ne masque les erreurs (TS-070)."""

    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class LogStream(StrEnum):
    STDERR = "stderr"
    STDOUT = "stdout"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="AICOS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
        # Une erreur de validation recopierait sinon les valeurs lues, dont l'URL de la base.
        hide_input_in_errors=True,
    )

    env: Environment = Environment.DEV
    # Secret : pas de valeur par défaut (CA2).
    database_url: SecretStr

    llm_provider: LLMProviderName = LLMProviderName.NONE

    log_level: LogLevel = LogLevel.INFO
    # Logs techniques ; l'audit est en base (``audit_log``).
    log_stream: LogStream = LogStream.STDERR

    @model_validator(mode="after")
    def _fake_llm_only_in_test(self) -> Self:
        """TS-007 : le fournisseur factice est refusé au démarrage hors ``AICOS_ENV=test``."""
        if self.llm_provider is LLMProviderName.FAKE and self.env is not Environment.TEST:
            msg = "AICOS_LLM_PROVIDER=fake n'est autorisé qu'avec AICOS_ENV=test"
            raise ValueError(msg)
        return self


class MigrationSettings(Settings):
    """Réglages de ``aicos-db-role``, avec l'URL du rôle propriétaire (TASK-141)."""

    # Repris tel quel dans l'URL de l'API et du worker : aucun caractère réservé.
    app_database_password: SecretStr

    @field_validator("app_database_password")
    @classmethod
    def _password_is_url_safe(cls, value: SecretStr) -> SecretStr:
        if not re.fullmatch(r"[A-Za-z0-9._~-]+", value.get_secret_value()):
            msg = "lettres, chiffres et . _ ~ - seulement (ex. openssl rand -hex 32)"
            raise ValueError(msg)
        return value


class WorkerSettings(Settings):
    """Réglages du worker seul."""

    worker_poll_interval_seconds: Annotated[float, Field(gt=0)] = 1.0
    # Heartbeat en base (ADR-0020). Sans nouvelles pendant ce seuil, les agents sont ``offline``.
    worker_heartbeat_interval_seconds: Annotated[float, Field(gt=0)] = 10.0
    worker_offline_after_seconds: Annotated[float, Field(gt=0)] = 30.0
    # Fichier touché à chaque heartbeat enregistré (healthcheck Docker) ; aucun si absent.
    worker_heartbeat_file: Path | None = None

    # Baux et reprise des runs (ADR-0020 §6).
    run_lease_seconds: Annotated[float, Field(gt=0)] = 60.0
    run_lease_margin_seconds: Annotated[float, Field(ge=0)] = 10.0
    run_max_failures: Annotated[int, Field(ge=1, le=10)] = 3
    run_backoff_base_seconds: Annotated[float, Field(gt=0)] = 10.0
    run_backoff_max_seconds: Annotated[float, Field(gt=0, le=86_400)] = 300.0

    @model_validator(mode="after")
    def _lease_outlives_the_offline_threshold(self) -> Self:
        if self.run_lease_seconds <= self.worker_offline_after_seconds:
            msg = "AICOS_RUN_LEASE_SECONDS doit être supérieur à AICOS_WORKER_OFFLINE_AFTER_SECONDS"
            raise ValueError(msg)
        if self.run_backoff_max_seconds < self.run_backoff_base_seconds:
            msg = "AICOS_RUN_BACKOFF_MAX_SECONDS doit atteindre AICOS_RUN_BACKOFF_BASE_SECONDS"
            raise ValueError(msg)
        return self

    @model_validator(mode="after")
    def _one_missed_heartbeat_is_tolerated(self) -> Self:
        if self.worker_offline_after_seconds < 2 * self.worker_heartbeat_interval_seconds:
            msg = (
                "AICOS_WORKER_OFFLINE_AFTER_SECONDS doit valoir au moins deux fois "
                "AICOS_WORKER_HEARTBEAT_INTERVAL_SECONDS"
            )
            raise ValueError(msg)
        return self


class ApiSettings(Settings):
    """Réglages de l'API seule : le worker et Alembic n'écoutent sur aucun port."""

    # Pas de valeur par défaut : un réglage absent ou invalide empêche le démarrage (TS-014, CA1).
    network_mode: NetworkMode
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    # Listes séparées par des virgules. Hôtes sans port ; origines complètes (schéma et port).
    allowed_hosts: Annotated[tuple[str, ...], NoDecode] = ("localhost", "127.0.0.1")
    allowed_origins: Annotated[tuple[str, ...], NoDecode] = (
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    )

    @field_validator("allowed_hosts", "allowed_origins", mode="before")
    @classmethod
    def _split_list(cls, value: object) -> object:
        if isinstance(value, str):
            return tuple(item.strip().lower() for item in value.split(",") if item.strip())
        return value

    @field_validator("allowed_hosts")
    @classmethod
    def _hosts_are_exact(cls, hosts: tuple[str, ...]) -> tuple[str, ...]:
        for host in hosts:
            match = HOST_HEADER.fullmatch(host)
            if match is None or match["name"] != host:
                msg = "hôtes exacts attendus, sans port ni joker (ex. localhost,127.0.0.1)"
                raise ValueError(msg)
        return hosts

    @field_validator("allowed_origins")
    @classmethod
    def _origins_are_exact(cls, origins: tuple[str, ...]) -> tuple[str, ...]:
        if not all(_ORIGIN.fullmatch(origin) for origin in origins):
            msg = "origines exactes attendues, sans joker ni chemin (ex. http://localhost:3000)"
            raise ValueError(msg)
        return origins

    @model_validator(mode="after")
    def _local_mode_listens_on_loopback(self) -> Self:
        if self.network_mode is NetworkMode.LOCAL and not _is_loopback(self.api_host):
            msg = "AICOS_NETWORK_MODE=local n'accepte qu'une écoute locale (AICOS_API_HOST)"
            raise ValueError(msg)
        return self


def _is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ip_address(host).is_loopback
    except ValueError:
        return False


def get_settings() -> Settings:
    """Charge la configuration ; lève ``ValidationError`` si un secret manque."""
    return Settings()  # valeurs lues depuis l'environnement (plugin pydantic.mypy)


def get_api_settings() -> ApiSettings:
    """Comme ``get_settings``, avec les réglages réseau obligatoires de l'API."""
    return ApiSettings()


def get_migration_settings() -> MigrationSettings:
    """Comme ``get_settings``, avec le mot de passe à donner au rôle applicatif."""
    return MigrationSettings()


def get_worker_settings() -> WorkerSettings:
    """Comme ``get_settings``, avec les réglages du worker."""
    return WorkerSettings()
