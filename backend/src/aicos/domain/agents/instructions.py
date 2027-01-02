"""Instructions d'un agent : versions immuables, comparaison, restauration, activation (TS-035).

Créer ou restaurer une version ne l'active jamais. Un run épinglera l'``id`` d'une version (TS-023,
TS-040) : son contenu ne doit donc plus jamais changer.
"""

from collections.abc import Sequence
from datetime import datetime
from difflib import SequenceMatcher
from hashlib import sha256
from typing import Annotated, Literal, cast
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from sqlalchemy import Table, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from aicos.domain.agents.errors import (
    AgentNotFoundError,
    InstructionIntegrityError,
    InstructionVersionNotFoundError,
)
from aicos.domain.agents.ids import uuid7
from aicos.domain.agents.model import (
    MAX_COMMENT_LENGTH,
    MAX_INSTRUCTIONS_LENGTH,
    Agent,
    AgentInstructionVersion,
)
from aicos.domain.agents.profile import bounded_text, reject_nul

DEFAULT_INSTRUCTION_PAGE_SIZE = 20
# Le calcul croît bien plus vite que le nombre de lignes : sans limite, deux contenus valides
# choisis pour cela occuperaient le serveur plus de 50 s ; à 1 000 lignes, moins de 0,1 s.
MAX_DIFF_LINES = 1000

_agents = cast(Table, Agent.__table__)
_versions = cast(Table, AgentInstructionVersion.__table__)

# Contenu conservé au caractère près, espaces de bord compris : c'est lui qui est haché.
InstructionContent = Annotated[
    str,
    Field(min_length=1, max_length=MAX_INSTRUCTIONS_LENGTH, pattern=r"\S"),
    AfterValidator(reject_nul),
]
InstructionComment = Annotated[str, *bounded_text(MAX_COMMENT_LENGTH)]


class InstructionDraft(BaseModel):
    """Ce que l'appelant fournit. Numéro, hash, auteur et date sont posés par le backend."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    content: InstructionContent
    comment: InstructionComment | None = None


class InstructionSummary(BaseModel):
    """Version sans son contenu, pour les listes."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: UUID
    agent_id: UUID
    number: int
    content_sha256: str
    author: str
    comment: str | None
    created_at: datetime


class InstructionVersion(InstructionSummary):
    """Version complète, dont le hash a été vérifié à la lecture."""

    content: str


class DiffBlock(BaseModel):
    """Lignes consécutives inchangées, ajoutées ou retirées."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    type: Literal["equal", "added", "removed"]
    lines: list[str]


_summary_columns = [_versions.c[name] for name in InstructionSummary.model_fields]
_version_columns = [_versions.c[name] for name in InstructionVersion.model_fields]


def content_hash(content: str) -> str:
    return sha256(content.encode()).hexdigest()


def compare_contents(before: str, after: str) -> list[DiffBlock]:
    """Différences ligne à ligne, dans l'ordre : ``equal`` et ``removed`` redonnent ``before``.

    Un passage modifié de plus de ``MAX_DIFF_LINES`` lignes est rendu d'un bloc, retiré puis ajouté.
    """
    old, new = before.split("\n"), after.split("\n")
    # Début et fin communs écartés : la limite ne porte que sur le passage réellement modifié.
    start = _common_prefix(old, new)
    end = _common_prefix(old[start:][::-1], new[start:][::-1])
    head, tail = old[:start], old[len(old) - end :]
    old, new = old[start : len(old) - end], new[start : len(new) - end]

    blocks: list[DiffBlock] = []

    def add(kind: Literal["equal", "added", "removed"], lines: list[str]) -> None:
        if lines:
            blocks.append(DiffBlock(type=kind, lines=lines))

    add("equal", head)
    if max(len(old), len(new)) > MAX_DIFF_LINES:
        add("removed", old)
        add("added", new)
    else:
        for tag, i1, i2, j1, j2 in SequenceMatcher(None, old, new).get_opcodes():
            if tag == "equal":
                add("equal", old[i1:i2])
            else:
                add("removed", old[i1:i2])
                add("added", new[j1:j2])
    add("equal", tail)
    return blocks


def _common_prefix(old: list[str], new: list[str]) -> int:
    pairs = zip(old, new, strict=False)
    return next((i for i, (a, b) in enumerate(pairs) if a != b), min(len(old), len(new)))


class InstructionRepository:
    """Comme ``AgentRepository`` : l'appelant fournit la session et possède la transaction.

    Toutes les opérations refusent un agent absent ou supprimé (``AgentNotFoundError``).
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self, agent_id: UUID, draft: InstructionDraft, *, author: str
    ) -> InstructionVersion:
        """Ajoute la version suivante, sans l'activer."""
        # Le verrou de l'agent sérialise les créations : numéros consécutifs, aucune version perdue.
        await self._active_version_id(agent_id, lock=True)
        last = await self._session.scalar(
            select(func.max(_versions.c.number)).where(_versions.c.agent_id == agent_id)
        )
        row = await self._session.execute(
            insert(_versions)
            .values(
                id=uuid7(),
                agent_id=agent_id,
                number=(last or 0) + 1,
                content=draft.content,
                content_sha256=content_hash(draft.content),
                author=author,
                comment=draft.comment,
            )
            .returning(*_version_columns)
        )
        return InstructionVersion.model_validate(dict(row.mappings().one()))

    async def get(self, agent_id: UUID, version_id: UUID) -> InstructionVersion:
        """Lit une version de cet agent ; lève ``InstructionIntegrityError`` si elle est altérée."""
        await self._active_version_id(agent_id)
        return await self._read(agent_id, version_id)

    async def get_active(self, agent_id: UUID) -> InstructionVersion | None:
        """Version active, à épingler dans un run (TS-023), ou ``None`` si l'agent n'en a pas."""
        version_id = await self._active_version_id(agent_id)
        return None if version_id is None else await self._read(agent_id, version_id)

    async def list(
        self, agent_id: UUID, *, limit: int, before_number: int | None = None
    ) -> Sequence[InstructionSummary]:
        """Versions sans contenu, de la plus récente à la plus ancienne."""
        await self._active_version_id(agent_id)
        statement = (
            select(*_summary_columns)
            .where(_versions.c.agent_id == agent_id)
            .order_by(_versions.c.number.desc())
            .limit(limit)
        )
        if before_number is not None:
            statement = statement.where(_versions.c.number < before_number)
        rows = (await self._session.execute(statement)).mappings()
        return [InstructionSummary.model_validate(dict(row)) for row in rows]

    async def restore(
        self, agent_id: UUID, version_id: UUID, *, author: str, comment: str | None = None
    ) -> InstructionVersion:
        """Crée une version inactive qui reprend le contenu de ``version_id``, laissée intacte."""
        source = await self.get(agent_id, version_id)
        draft = InstructionDraft(
            content=source.content,
            comment=comment or f"Restauration de la version {source.number}",
        )
        return await self.create(agent_id, draft, author=author)

    async def activate(self, agent_id: UUID, version_id: UUID) -> UUID | None:
        """Désigne la version active et renvoie la précédente (la même si rien ne change).

        Ni la version du profil ni ``updated_at`` ne bougent : ils décrivent le profil.
        """
        previous = await self._active_version_id(agent_id, lock=True)
        # Relue même si elle est déjà active : une version altérée n'est jamais confirmée.
        await self._read(agent_id, version_id)
        if previous != version_id:
            await self._session.execute(
                update(_agents)
                .where(_agents.c.id == agent_id)
                .values(active_instruction_version_id=version_id)
            )
        return previous

    async def _active_version_id(self, agent_id: UUID, *, lock: bool = False) -> UUID | None:
        statement = select(_agents.c.active_instruction_version_id).where(
            _agents.c.id == agent_id, _agents.c.deleted_at.is_(None)
        )
        if lock:
            statement = statement.with_for_update(key_share=True)
        row = (await self._session.execute(statement)).one_or_none()
        if row is None:
            raise AgentNotFoundError(agent_id)
        return cast(UUID | None, row[0])

    async def _read(self, agent_id: UUID, version_id: UUID) -> InstructionVersion:
        statement = select(*_version_columns).where(
            _versions.c.id == version_id, _versions.c.agent_id == agent_id
        )
        row = (await self._session.execute(statement)).mappings().one_or_none()
        if row is None:
            raise InstructionVersionNotFoundError(version_id)
        version = InstructionVersion.model_validate(dict(row))
        if content_hash(version.content) != version.content_sha256:
            raise InstructionIntegrityError(version_id)
        return version
