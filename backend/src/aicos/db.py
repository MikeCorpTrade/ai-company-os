"""Accès PostgreSQL (ADR-0002) : URL de connexion, moteur SQLAlchemy et métadonnées.

Driver : ``asyncpg`` (Apache-2.0). ``psycopg`` et ``psycopg2`` sont sous LGPL, licence refusée
par défaut (docs/licenses.md). ``AICOS_DATABASE_URL`` reste une URL PostgreSQL standard
(``postgresql://…``) : le driver est choisi ici, pas dans la configuration.
"""

from enum import StrEnum

from sqlalchemy import Enum, MetaData
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

ASYNC_DRIVERNAME = "postgresql+asyncpg"
_ACCEPTED_DRIVERNAMES = frozenset({"postgres", "postgresql", ASYNC_DRIVERNAME})

# Conventions de nommage des contraintes : noms stables, donc migrations Alembic reproductibles.
metadata = MetaData(
    naming_convention={
        "ix": "ix_%(column_0_label)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    }
)


class Base(DeclarativeBase):
    """Base des modèles ORM : partage ``metadata`` et sa convention de nommage."""

    metadata = metadata


def varchar_enum(enum: type[StrEnum], length: int) -> Enum:
    """Enum Python stockée en ``varchar`` ; le ``CHECK`` est déclaré avec la table."""
    return Enum(
        enum,
        native_enum=False,
        create_constraint=False,
        length=length,
        values_callable=lambda members: [member.value for member in members],
    )


def in_enum(column: str, enum: type[StrEnum]) -> str:
    return f"{column} IN ({', '.join(f"'{member.value}'" for member in enum)})"


def async_database_url(raw_url: str) -> URL:
    """Convertit une URL PostgreSQL en URL SQLAlchemy pour le driver ``asyncpg``.

    Lève ``ValueError`` pour tout autre schéma (SQLite, driver LGPL…), sans jamais inclure
    l'URL (qui contient le mot de passe) dans le message.
    """
    try:
        url = make_url(raw_url)
    except ArgumentError:
        # Le message de SQLAlchemy recopie la chaîne reçue : on ne le propage pas.
        raise ValueError("AICOS_DATABASE_URL n'est pas une URL valide") from None
    if url.drivername not in _ACCEPTED_DRIVERNAMES:
        raise ValueError(
            "AICOS_DATABASE_URL doit être une URL PostgreSQL (postgresql://…), "
            f"schéma reçu : {url.drivername!r}"
        )
    return url.set(drivername=ASYNC_DRIVERNAME)


def create_engine(raw_url: str, *, pooled: bool = True) -> AsyncEngine:
    """Crée le moteur asynchrone. ``pooled=False`` pour les usages ponctuels (migrations)."""
    url = async_database_url(raw_url)
    if pooled:
        return create_async_engine(url, pool_pre_ping=True)
    return create_async_engine(url, poolclass=NullPool)
