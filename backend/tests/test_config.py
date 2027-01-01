import os
from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from aicos.config import (
    Environment,
    LLMProviderName,
    NetworkMode,
    Settings,
    WorkerSettings,
    get_api_settings,
    get_settings,
)
from tests.api_client import ALL_INTERFACES

FAKE_URL = "postgresql://user:pw@localhost:5432/aicos"


@pytest.fixture(autouse=True)
def _isolated_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Isole les tests de l'environnement et d'un éventuel fichier ``.env`` local."""
    for name in os.environ:
        if name.startswith("AICOS_"):
            monkeypatch.delenv(name)
    monkeypatch.chdir(tmp_path)


def test_missing_secret_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValidationError) as exc_info:
        get_settings()

    assert any(err["loc"] == ("database_url",) for err in exc_info.value.errors())


def test_settings_read_from_prefixed_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AICOS_DATABASE_URL", FAKE_URL)
    monkeypatch.setenv("AICOS_ENV", "test")

    settings = get_settings()

    assert settings.env is Environment.TEST
    assert settings.database_url.get_secret_value() == FAKE_URL
    assert FAKE_URL not in repr(settings)


def test_env_defaults_to_dev(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AICOS_DATABASE_URL", FAKE_URL)

    assert get_settings().env is Environment.DEV


def test_invalid_env_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AICOS_DATABASE_URL", FAKE_URL)
    monkeypatch.setenv("AICOS_ENV", "staging")

    with pytest.raises(ValidationError):
        get_settings()


def test_no_secret_field_has_default() -> None:
    """CA2 : aucun champ secret (``SecretStr``) ne déclare de valeur par défaut."""
    secret_fields = [
        name for name, field in Settings.model_fields.items() if field.annotation is SecretStr
    ]

    assert secret_fields, "au moins un champ secret attendu"
    for name in secret_fields:
        assert Settings.model_fields[name].is_required(), f"{name} ne doit pas avoir de défaut"


def test_llm_provider_defaults_to_none(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AICOS_DATABASE_URL", FAKE_URL)

    assert get_settings().llm_provider is LLMProviderName.NONE


def test_fake_llm_allowed_in_test_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AICOS_DATABASE_URL", FAKE_URL)
    monkeypatch.setenv("AICOS_ENV", "test")
    monkeypatch.setenv("AICOS_LLM_PROVIDER", "fake")

    assert get_settings().llm_provider is LLMProviderName.FAKE


@pytest.mark.parametrize("env", [None, "dev", "prod"])
def test_fake_llm_refused_outside_test_env(
    monkeypatch: pytest.MonkeyPatch, env: str | None
) -> None:
    """TS-007 : le fournisseur factice fait échouer le démarrage hors ``AICOS_ENV=test``."""
    monkeypatch.setenv("AICOS_DATABASE_URL", FAKE_URL)
    monkeypatch.setenv("AICOS_LLM_PROVIDER", "fake")
    if env is not None:
        monkeypatch.setenv("AICOS_ENV", env)

    with pytest.raises(ValidationError, match="AICOS_ENV=test"):
        get_settings()


# Réglages réseau de l'API (TS-014).


@pytest.fixture
def api_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    monkeypatch.setenv("AICOS_DATABASE_URL", FAKE_URL)
    monkeypatch.setenv("AICOS_NETWORK_MODE", "local")
    return monkeypatch


def test_network_mode_is_required_for_the_api_only(api_env: pytest.MonkeyPatch) -> None:
    api_env.delenv("AICOS_NETWORK_MODE")

    get_settings()
    with pytest.raises(ValidationError, match="network_mode"):
        get_api_settings()


@pytest.mark.parametrize("mode", ["", "auto", "LOCAL", "docker"])
def test_invalid_network_mode_is_refused(api_env: pytest.MonkeyPatch, mode: str) -> None:
    api_env.setenv("AICOS_NETWORK_MODE", mode)

    with pytest.raises(ValidationError, match="network_mode"):
        get_api_settings()


@pytest.mark.parametrize("host", ["127.0.0.1", "127.0.0.2", "::1", "localhost"])
def test_local_mode_accepts_loopback(api_env: pytest.MonkeyPatch, host: str) -> None:
    api_env.setenv("AICOS_API_HOST", host)

    assert get_api_settings().api_host == host


@pytest.mark.parametrize("host", [ALL_INTERFACES, "::", "", "192.168.1.10", "ma-machine", "127.1"])
def test_local_mode_refuses_any_other_address(api_env: pytest.MonkeyPatch, host: str) -> None:
    api_env.setenv("AICOS_API_HOST", host)

    with pytest.raises(ValidationError, match="écoute locale"):
        get_api_settings()


def test_container_mode_may_listen_on_all_interfaces(api_env: pytest.MonkeyPatch) -> None:
    api_env.setenv("AICOS_NETWORK_MODE", "container")
    api_env.setenv("AICOS_API_HOST", ALL_INTERFACES)

    assert get_api_settings().network_mode is NetworkMode.CONTAINER


def test_allowed_lists_are_local_by_default_and_configurable(api_env: pytest.MonkeyPatch) -> None:
    default = get_api_settings()
    assert default.allowed_hosts == ("localhost", "127.0.0.1")
    assert default.allowed_origins == ("http://localhost:3000", "http://127.0.0.1:3000")

    api_env.setenv("AICOS_ALLOWED_HOSTS", " localhost, API ,[::1]")
    api_env.setenv("AICOS_ALLOWED_ORIGINS", "http://localhost:3100")
    custom = get_api_settings()
    assert custom.allowed_hosts == ("localhost", "api", "[::1]")
    assert custom.allowed_origins == ("http://localhost:3100",)


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("AICOS_ALLOWED_HOSTS", "*"),
        ("AICOS_ALLOWED_HOSTS", "*.example.com"),
        ("AICOS_ALLOWED_HOSTS", "localhost:8000"),
        ("AICOS_ALLOWED_HOSTS", "http://localhost"),
        ("AICOS_ALLOWED_ORIGINS", "*"),
        ("AICOS_ALLOWED_ORIGINS", "null"),
        ("AICOS_ALLOWED_ORIGINS", "localhost:3000"),
        ("AICOS_ALLOWED_ORIGINS", "http://localhost:3000/"),
    ],
)
def test_vague_allowed_values_are_refused(
    api_env: pytest.MonkeyPatch, name: str, value: str
) -> None:
    api_env.setenv(name, value)

    with pytest.raises(ValidationError, match="exact"):
        get_api_settings()


def test_validation_errors_do_not_reveal_the_database_url(api_env: pytest.MonkeyPatch) -> None:
    api_env.setenv("AICOS_API_HOST", ALL_INTERFACES)

    with pytest.raises(ValidationError) as exc_info:
        get_api_settings()

    assert FAKE_URL not in str(exc_info.value)


def test_worker_settings_have_the_adr_0020_defaults() -> None:
    settings = WorkerSettings(database_url=SecretStr(FAKE_URL))

    assert settings.worker_heartbeat_interval_seconds == 10
    assert settings.worker_offline_after_seconds == 30


@pytest.mark.parametrize(("interval", "offline_after"), [(10, 19.9), (0, 30), (-1, 30), (20, 30)])
def test_worker_refuses_a_threshold_under_two_heartbeats(
    interval: float, offline_after: float
) -> None:
    with pytest.raises(ValidationError):
        WorkerSettings(
            database_url=SecretStr(FAKE_URL),
            worker_heartbeat_interval_seconds=interval,
            worker_offline_after_seconds=offline_after,
        )
