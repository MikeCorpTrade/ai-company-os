"""Journal d'audit chaîné : conservation, ajout, vérification et restauration (TS-072)."""

import asyncio
import io
import json
from collections.abc import Iterator
from hashlib import sha256
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, AsyncSession

from aicos import audit_verify
from aicos.db import create_engine
from aicos.governance.audit import (
    LOCAL_ACTOR,
    AuditEvent,
    AuditTarget,
    append,
    field_changes,
    stored_event,
)
from aicos.governance.audit_chain import GENESIS, Checkpoint, chained_hash, verify
from tests.api_client import running_api
from tests.postgres import disposable_database, migrate

pytestmark = pytest.mark.anyio

AGENT = UUID("01890000-0000-7000-8000-000000000001")
SENTINEL = "donnée-privée"


def event(level: str = "lead", reason: str | None = None, **after: object) -> AuditEvent:
    return AuditEvent(
        actor=LOCAL_ACTOR,
        action="agent.updated",
        target=AuditTarget(type="agent", id=AGENT),
        version=2,
        reason=reason,
        delta=field_changes({"level": "executive"}, {"level": level, **after}),
    )


async def fill(engine: AsyncEngine, count: int = 5) -> Checkpoint:
    end = Checkpoint()
    for index in range(count):
        async with AsyncSession(engine) as session, session.begin():
            end = await append(session, event(reason=f"Motif {index}, é"))
    return end


async def problem(
    engine: AsyncEngine, checkpoint: Checkpoint | None = None
) -> tuple[int | None, str | None]:
    async with engine.connect() as connection:
        result = await verify(connection, checkpoint)
    return result.problem_seq, result.problem


async def as_owner(engine: AsyncEngine, *statements: str) -> None:
    """Attaque d'un propriétaire de la base : lui seul peut retirer le trigger."""
    async with engine.begin() as connection:
        await connection.execute(text("ALTER TABLE audit_log DISABLE TRIGGER append_only"))
        for statement in statements:
            await connection.execute(text(statement))
        await connection.execute(text("ALTER TABLE audit_log ENABLE TRIGGER append_only"))


@pytest.fixture
def copy_url() -> Iterator[str]:
    """Seconde base, vide, pour y restaurer le journal."""
    with disposable_database() as url:
        migrate(url, "upgrade", "head")
        yield url


# --- Ce qui est conservé


async def test_only_allowed_values_are_stored() -> None:
    private = ("name", "job_title", "description", "responsibilities", "objectives", "avatar")
    stored = stored_event(
        event(
            reason="Voir password=s3cr3t-pw",
            department="sales",
            supervisor_id=AGENT,
            external_budget_cents=0,
            temperature=0.7,
            inconnu=SENTINEL,
            **dict.fromkeys(private, SENTINEL),
        )
    )
    assert stored["changes"] == {
        "level": {"before": "executive", "after": "lead"},
        "department": {"before": None, "after": "sales"},
        "supervisor_id": {"before": None, "after": str(AGENT)},
        "external_budget_cents": {"before": None, "after": 0},
        "temperature": {"before": None, "after": "0.7"},
    }
    # Un champ qui n'est dans aucune liste ne livre lui aussi que son nom.
    assert stored["changed_without_value"] == sorted([*private, "inconnu"])
    assert SENTINEL not in str(stored)
    assert "s3cr3t" not in str(stored)
    assert stored["reason"].startswith("Voir password=")


async def test_creation_omits_empty_optionals() -> None:
    assert set(field_changes(None, {"level": "lead", "avatar": None})) == {"level"}


async def test_unknown_type_is_refused() -> None:
    with pytest.raises(TypeError, match="non auditable"):
        stored_event(event(department=object()))


async def test_api_writes_no_private_text(committing_engine: AsyncEngine, app_url: str) -> None:
    async with running_api(app_url) as api:
        agent = await api.create(SENTINEL, description=SENTINEL, objectives=[SENTINEL])
        await api.patch(agent["id"], 1, description=f"{SENTINEL} 2", level="lead")
        url = f"/agents/{agent['id']}/instructions"
        body = {"content": SENTINEL, "comment": SENTINEL}
        assert (await api.client.post(url, json=body)).status_code == 201
    async with committing_engine.connect() as connection:
        rows = list(await connection.scalars(text("SELECT event FROM audit_log ORDER BY seq")))
    assert SENTINEL not in json.dumps(rows, ensure_ascii=False)
    created, updated, instructions = rows
    assert "description" in created["changed_without_value"]
    assert updated["changes"] == {"level": {"before": "executive", "after": "lead"}}
    assert updated["changed_without_value"] == ["description"]
    assert instructions["context"] == {"agent_id": agent["id"]}
    assert set(instructions["changes"]) == {"content_sha256"}
    assert await problem(committing_engine) == (None, None)


# --- Encodage et ajout


async def test_hash_follows_the_documented_format() -> None:
    canonical = '{"event":{"a":null,"b":"é"},"format":1,"seq":1}'
    expected = sha256(bytes(32) + canonical.encode()).hexdigest()
    assert chained_hash(GENESIS, 1, {"b": "é", "a": None}) == expected
    with pytest.raises(ValueError, match="flottant"):
        chained_hash(GENESIS, 1, {"a": [{"b": 0.1}]})


async def test_rollback_leaves_no_gap(committing_engine: AsyncEngine) -> None:
    first = await fill(committing_engine, 1)
    async with AsyncSession(committing_engine) as session:
        assert (await append(session, event())).seq == 2
        await session.rollback()
    second = await fill(committing_engine, 1)
    assert (first.seq, second.seq) == (1, 2)
    assert await problem(committing_engine, second) == (None, None)


async def test_concurrent_appends_keep_one_chain(
    committing_engine: AsyncEngine, app_url: str
) -> None:
    engine = create_engine(app_url, pooled=False)

    async def write() -> int:
        async with AsyncSession(engine) as session, session.begin():
            entry = await append(session, event())
            await asyncio.sleep(0.01)
            return entry.seq

    written = await asyncio.gather(*(write() for _ in range(15)))
    async with engine.connect() as connection:
        result = await verify(connection)
    await engine.dispose()
    assert sorted(written) == list(range(1, 16))
    assert (result.end.seq, result.problem) == (15, None)


@pytest.mark.parametrize("statement", ["UPDATE audit_log SET seq = 9", "DELETE FROM audit_log"])
async def test_even_the_owner_cannot_rewrite(session: AsyncSession, statement: str) -> None:
    await append(session, event())
    with pytest.raises(DBAPIError, match="ajout seul"):
        await session.execute(text(statement))


async def test_second_genesis_is_refused(session: AsyncSession) -> None:
    await append(session, event())
    with pytest.raises(IntegrityError, match="genesis"):
        await session.execute(
            text("INSERT INTO audit_log SELECT 2, format, event, prev_hash, hash FROM audit_log")
        )


# --- Vérification

CONTENT = "contenu altéré"


@pytest.mark.parametrize(
    ("attack", "found"),
    [
        (
            "UPDATE audit_log SET event = jsonb_set(event, '{actor}', '\"x\"') WHERE seq = 3",
            (3, CONTENT),
        ),
        ("UPDATE audit_log SET event = jsonb_set(event, '{v}', '0.5') WHERE seq = 3", (3, CONTENT)),
        ("UPDATE audit_log SET event = '[]' WHERE seq = 3", (3, CONTENT)),
        ("UPDATE audit_log SET format = 2 WHERE seq = 3", (3, CONTENT)),
        ("UPDATE audit_log SET hash = repeat('a', 64) WHERE seq = 3", (3, CONTENT)),
        (
            "UPDATE audit_log SET prev_hash = repeat('a', 64) WHERE seq = 3",
            (3, "chaînage rompu avec la ligne précédente"),
        ),
        ("DELETE FROM audit_log WHERE seq = 3", (3, "ligne supprimée")),
        ("DELETE FROM audit_log WHERE seq = 1", (1, "ligne supprimée")),
    ],
)
async def test_first_discrepancy_is_located(
    committing_engine: AsyncEngine, attack: str, found: tuple[int, str]
) -> None:
    await fill(committing_engine)
    # Un second dégât, plus loin : seul le premier est annoncé.
    await as_owner(committing_engine, "DELETE FROM audit_log WHERE seq = 4", attack)
    assert await problem(committing_engine) == found


async def test_renumbering_after_a_deletion_is_detected(committing_engine: AsyncEngine) -> None:
    await fill(committing_engine)
    await as_owner(
        committing_engine,
        "DELETE FROM audit_log WHERE seq = 3",
        "UPDATE audit_log SET seq = 3 WHERE seq = 4",
        "UPDATE audit_log SET seq = 4 WHERE seq = 5",
    )
    assert await problem(committing_engine) == (3, "chaînage rompu avec la ligne précédente")


async def test_checkpoint_reveals_truncation_and_rewriting(committing_engine: AsyncEngine) -> None:
    middle = await fill(committing_engine, 3)
    end = await fill(committing_engine, 2)
    for checkpoint in (None, middle, end):
        assert await problem(committing_engine, checkpoint) == (None, None)

    await as_owner(committing_engine, "DELETE FROM audit_log WHERE seq > 3")
    assert await problem(committing_engine) == (None, None)  # invisible sans checkpoint
    assert await problem(committing_engine, middle) == (None, None)
    truncated = "fin de chaîne supprimée depuis le checkpoint"
    assert await problem(committing_engine, end) == (4, truncated)

    # Chaîne entièrement refaite, cohérente en elle-même.
    await as_owner(committing_engine, "TRUNCATE audit_log")
    await fill(committing_engine, 5)
    assert await problem(committing_engine) == (None, None)
    rewritten = "ligne réécrite depuis le checkpoint"
    assert await problem(committing_engine, end) == (5, rewritten)
    await as_owner(committing_engine, "TRUNCATE audit_log")
    assert await problem(committing_engine, end) == (1, truncated)


async def test_verification_cannot_write(committing_engine: AsyncEngine) -> None:
    await fill(committing_engine, 1)
    async with committing_engine.connect() as connection:
        await verify(connection)
        with pytest.raises(DBAPIError, match="read-only"):
            await connection.execute(text("CREATE TABLE intrus (id integer)"))


async def test_restored_copy_is_still_valid(committing_engine: AsyncEngine, copy_url: str) -> None:
    """``COPY`` est le format de ``pg_dump`` ; la CI vérifie aussi un vrai dump."""
    end = await fill(committing_engine)

    async def copy(connection: AsyncConnection, method: str, **options: Any) -> None:
        raw = await connection.get_raw_connection()
        driver: Any = raw.driver_connection
        await getattr(driver, method)("audit_log", **options)

    dump = io.BytesIO()
    async with committing_engine.connect() as connection:
        await copy(connection, "copy_from_table", output=dump)
    dump.seek(0)
    restored = create_engine(copy_url, pooled=False)
    async with restored.connect() as connection:
        await copy(connection, "copy_to_table", source=dump)
    assert await problem(restored, end) == (None, None)
    assert (await fill(restored, 1)).seq == 6
    assert await problem(restored, end) == (None, None)
    await restored.dispose()


# --- Commande


async def test_command(
    committing_engine: AsyncEngine,
    app_url: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    async def command(*arguments: str) -> tuple[int, str]:
        code = await asyncio.to_thread(audit_verify.main, list(arguments))
        captured = capsys.readouterr()
        return code, captured.out + captured.err

    monkeypatch.setenv("AICOS_DATABASE_URL", app_url)
    code, output = await command()
    assert (code, f"À conserver hors de la base : 0:{GENESIS}" in output) == (0, True)
    end = await fill(committing_engine, 2)
    code, output = await command("--checkpoint", str(end))
    assert (code, str(end) in output, "Sans --checkpoint" in output) == (0, True, False)
    await as_owner(committing_engine, "DELETE FROM audit_log WHERE seq = 2")
    code, output = await command("--checkpoint", str(end))
    assert (code, "Écart à la ligne 2 : fin de chaîne" in output) == (1, True)
    with pytest.raises(SystemExit) as refused:
        audit_verify.main(["--checkpoint", "2:abc"])
    assert refused.value.code == 2

    monkeypatch.setenv("AICOS_DATABASE_URL", "postgresql://u:s3cr3t-pw@127.0.0.1:1/x")
    code, output = await command()
    assert (code, "Contrôle impossible" in output, "s3cr3t" in output) == (2, True, False)
