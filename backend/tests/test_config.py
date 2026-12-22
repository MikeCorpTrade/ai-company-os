from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from aicos.config import Environment, Settings, get_settings

FAKE_URL = "postgresql://user:pw@localhost:5432/aicos"


@pytest.fixture(autouse=True)
def _isolated_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Isole les tests de l'environnement et d'un éventuel fichier ``.env`` local."""
    for name in ("AICOS_ENV", "AICOS_DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)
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
