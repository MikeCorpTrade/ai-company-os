import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from aicos.db import ASYNC_DRIVERNAME, async_database_url, create_engine, metadata

SECRET = "s3cr3t-pw"  # noqa: S105 (valeur de test, pas un secret)


@pytest.mark.parametrize(
    "raw",
    [
        f"postgresql://aicos:{SECRET}@db:5432/aicos",
        f"postgres://aicos:{SECRET}@db:5432/aicos",
        f"postgresql+asyncpg://aicos:{SECRET}@db:5432/aicos",
    ],
)
def test_postgres_urls_use_asyncpg(raw: str) -> None:
    url = async_database_url(raw)

    assert url.drivername == ASYNC_DRIVERNAME
    assert (url.host, url.port, url.database, url.username) == ("db", 5432, "aicos", "aicos")
    assert url.password == SECRET
    assert SECRET not in str(url)  # rendu par défaut : mot de passe masqué


@pytest.mark.parametrize(
    "raw",
    [
        f"sqlite:///{SECRET}.db",
        f"postgresql+psycopg2://aicos:{SECRET}@db/aicos",
        f"mysql://aicos:{SECRET}@db/aicos",
    ],
)
def test_other_schemes_rejected_without_leaking_url(raw: str) -> None:
    with pytest.raises(ValueError) as exc_info:
        async_database_url(raw)

    assert SECRET not in str(exc_info.value)


def test_unparsable_url_rejected_without_leaking_it() -> None:
    with pytest.raises(ValueError) as exc_info:
        async_database_url(f"not a url {SECRET}")

    assert SECRET not in str(exc_info.value)


@pytest.mark.parametrize("pooled", [True, False])
def test_create_engine_uses_asyncpg(pooled: bool) -> None:
    engine = create_engine(f"postgresql://aicos:{SECRET}@db/aicos", pooled=pooled)

    assert isinstance(engine, AsyncEngine)
    assert engine.url.drivername == ASYNC_DRIVERNAME


def test_metadata_has_naming_convention() -> None:
    assert metadata.naming_convention["pk"] == "pk_%(table_name)s"
