"""Journal ``audit_log`` : table, encodage canonique, chaînage et vérification (TS-072).

Format 1 (ADR-0021 §8) : ``hash = SHA-256(hash précédent ‖ JSON canonique)``, où le JSON contient
``format``, ``seq`` et ``event``. Canonique : UTF-8, clés triées, sans espace ni nombre flottant.
Le hash précédent de la première ligne vaut 32 octets nuls (``GENESIS``).
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from typing import Any, cast

from sqlalchemy import BigInteger, CheckConstraint, SmallInteger, String, Table, select, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from aicos.db import Base

FORMAT = 1
GENESIS = "0" * 64

# Un seul ajout à la fois, jusqu'à la fin de sa transaction. Dernier verrou pris (ADR-0021 §9).
_LOCK = text("SELECT pg_advisory_xact_lock(hashtextextended('aicos.audit_log', 0))")


class AuditEntry(Base):
    """Ajout seul, garanti par un trigger (migration 0011). Toutes les colonnes sont hachées."""

    __tablename__ = "audit_log"

    # Attribué sous le verrou, et non par une séquence : un rollback ne laisse aucun trou.
    seq: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    format: Mapped[int] = mapped_column(SmallInteger)
    event: Mapped[dict[str, Any]] = mapped_column(JSONB)
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64))

    __table_args__ = (
        CheckConstraint("seq >= 1", name="seq_positive"),
        CheckConstraint("prev_hash ~ '^[0-9a-f]{64}$'", name="prev_hash_format"),
        CheckConstraint("hash ~ '^[0-9a-f]{64}$'", name="hash_format"),
        CheckConstraint("(seq = 1) = (prev_hash = repeat('0', 64))", name="genesis"),
    )


_log = cast(Table, AuditEntry.__table__)


@dataclass(frozen=True)
class Checkpoint:
    """Fin de chaîne : numéro et hash de la dernière ligne, à conserver hors de la base."""

    seq: int = 0
    hash: str = GENESIS

    def __str__(self) -> str:
        return f"{self.seq}:{self.hash}"


@dataclass(frozen=True)
class Verification:
    """``end`` : dernière ligne valide. ``problem`` : premier écart, à la ligne ``problem_seq``."""

    end: Checkpoint
    problem: str | None = None
    problem_seq: int | None = None


def _refuse_floats(value: object) -> None:
    if isinstance(value, float):
        raise ValueError("nombre flottant interdit dans l'audit")
    if isinstance(value, Mapping):
        for item in value.values():
            _refuse_floats(item)
    elif isinstance(value, list):
        for item in value:
            _refuse_floats(item)


def chained_hash(prev_hash: str, seq: int, event: Mapping[str, Any], version: int = FORMAT) -> str:
    _refuse_floats(event)
    canonical = json.dumps(
        {"format": version, "seq": seq, "event": event},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return sha256(bytes.fromhex(prev_hash) + canonical.encode()).hexdigest()


async def append_entry(session: AsyncSession, event: dict[str, Any]) -> Checkpoint:
    """Ajoute une ligne dans la transaction de l'appelant."""
    await session.execute(_LOCK)
    # Requête distincte du verrou : elle voit ainsi la ligne que le détenteur précédent a validée.
    last = (
        await session.execute(select(_log.c.seq, _log.c.hash).order_by(_log.c.seq.desc()).limit(1))
    ).one_or_none()
    seq, prev_hash = (last.seq + 1, last.hash) if last else (1, GENESIS)
    entry = Checkpoint(seq, chained_hash(prev_hash, seq, event))
    await session.execute(
        _log.insert().values(
            seq=seq, format=FORMAT, event=event, prev_hash=prev_hash, hash=entry.hash
        )
    )
    return entry


async def verify(connection: AsyncConnection, checkpoint: Checkpoint | None = None) -> Verification:
    """Relit toute la chaîne sans rien modifier et s'arrête au premier écart.

    Sans ``checkpoint``, la suppression des dernières lignes ou la réécriture de toute la chaîne
    restent invisibles.
    """
    await connection.execute(text("SET TRANSACTION READ ONLY"))
    end = Checkpoint()
    async with connection.stream(select(_log).order_by(_log.c.seq)) as rows:
        async for row in rows:
            expected = end.seq + 1
            if row.seq != expected:
                return Verification(end, "ligne supprimée", expected)
            if row.prev_hash != end.hash:
                return Verification(end, "chaînage rompu avec la ligne précédente", row.seq)
            if not _intact(row.seq, row.format, row.event, row.prev_hash, row.hash):
                return Verification(end, "contenu altéré", row.seq)
            end = Checkpoint(row.seq, row.hash)
            if checkpoint and checkpoint.seq == end.seq and checkpoint != end:
                return Verification(end, "ligne réécrite depuis le checkpoint", end.seq)
    if checkpoint and checkpoint.seq > end.seq:
        return Verification(end, "fin de chaîne supprimée depuis le checkpoint", end.seq + 1)
    return Verification(end)


def _intact(seq: int, version: int, event: object, prev_hash: str, stored: str) -> bool:
    if version != FORMAT or not isinstance(event, dict):
        return False
    try:
        return chained_hash(prev_hash, seq, event, version) == stored
    except ValueError:
        return False
