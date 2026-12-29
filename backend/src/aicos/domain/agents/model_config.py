"""Modèle LLM choisi pour un agent : configurations immuables, dont une active (TS-037).

Tout changement crée une configuration. Un run épinglera son ``id`` (TS-040) et garde donc la
sienne. Aucun modèle de remplacement n'est jamais choisi à la place de celui qui est refusé.
"""

from collections.abc import Sequence
from datetime import datetime
from typing import Annotated, cast
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Select, Table, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from aicos.domain.agents.errors import AgentNotFoundError, InvalidAgentError, ModelRefusedError
from aicos.domain.agents.ids import uuid7
from aicos.domain.agents.model import MAX_TEMPERATURE, Agent, AgentModelConfig
from aicos.domain.llm_catalog import ModelState, find_model, models, providers

DEFAULT_CONFIG_PAGE_SIZE = 20

_agents = cast(Table, Agent.__table__)
_configs = cast(Table, AgentModelConfig.__table__)


class ModelChoice(BaseModel):
    """Modèle et paramètres choisis par le CEO. ``null`` : valeur par défaut du fournisseur."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    model_id: UUID
    temperature: Annotated[float, Field(strict=True, ge=0, le=MAX_TEMPERATURE)] | None = None
    max_output_tokens: Annotated[int, Field(strict=True, ge=1, le=2**31 - 1)] | None = Field(
        None, description="Borné aussi par la limite du modèle."
    )


class ModelConfigRecord(ModelChoice):
    """Configuration enregistrée, immuable."""

    id: UUID
    agent_id: UUID
    number: int
    provider: str
    model: str
    author: str
    created_at: datetime


class AgentModel(BaseModel):
    """Configuration active, ou aucune, et possibilité de l'utiliser maintenant."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    config: ModelConfigRecord | None
    state: ModelState


def _select() -> Select[tuple[object, ...]]:
    return (
        select(*_configs.c, providers.c.code.label("provider"), models.c.code.label("model"))
        .join(models, models.c.id == _configs.c.model_id)
        .join(providers, providers.c.id == models.c.provider_id)
    )


async def get_agent_model(session: AsyncSession, agent_id: UUID) -> AgentModel:
    """L'état est recalculé à chaque lecture : un modèle déjà choisi peut être refusé ensuite."""
    config = await _active(session, agent_id)
    if config is None:
        return AgentModel(config=None, state=ModelState.NOT_CONFIGURED)
    return AgentModel(config=config, state=await _state(session, config.model_id))


async def usable_model(session: AsyncSession, agent_id: UUID) -> ModelConfigRecord:
    """Pour le runtime, avant chaque run : la configuration active, ou ``ModelRefusedError``."""
    current = await get_agent_model(session, agent_id)
    if current.config is None or current.state is not ModelState.AVAILABLE:
        raise ModelRefusedError(current.state)
    return current.config


async def choose_model(
    session: AsyncSession, agent_id: UUID, choice: ModelChoice, *, author: str
) -> tuple[ModelConfigRecord | None, ModelConfigRecord]:
    """Crée et active une configuration ; renvoie la précédente et l'actuelle.

    Un choix identique à l'actuel n'écrit rien.
    """
    previous = await _active(session, agent_id, lock=True)
    model = await find_model(session, choice.model_id)
    if model is None:
        raise ModelRefusedError(ModelState.UNKNOWN_MODEL)
    if model.state is not ModelState.AVAILABLE:
        raise ModelRefusedError(model.state)
    if (choice.max_output_tokens or 0) > model.max_output_tokens:
        raise InvalidAgentError(
            {"max_output_tokens": f"{model.max_output_tokens} au maximum pour ce modèle"}
        )
    if previous is not None and choice == ModelChoice(
        **previous.model_dump(include=set(ModelChoice.model_fields))
    ):
        return previous, previous

    config_id = uuid7()
    last = await session.scalar(
        select(func.max(_configs.c.number)).where(_configs.c.agent_id == agent_id)
    )
    await session.execute(
        insert(_configs).values(
            id=config_id,
            agent_id=agent_id,
            number=(last or 0) + 1,
            author=author,
            **choice.model_dump(),
        )
    )
    # Ni version ni updated_at de l'agent : ils décrivent le profil.
    await session.execute(
        update(_agents).where(_agents.c.id == agent_id).values(model_config_id=config_id)
    )
    return previous, await _read(session, config_id)


async def list_model_configs(
    session: AsyncSession, agent_id: UUID, *, limit: int, before_number: int | None = None
) -> Sequence[ModelConfigRecord]:
    """Configurations de l'agent, de la plus récente à la plus ancienne."""
    await _active_id(session, agent_id)
    statement = (
        _select()
        .where(_configs.c.agent_id == agent_id)
        .order_by(_configs.c.number.desc())
        .limit(limit)
    )
    if before_number is not None:
        statement = statement.where(_configs.c.number < before_number)
    rows = (await session.execute(statement)).mappings()
    return [ModelConfigRecord.model_validate(dict(row)) for row in rows]


async def _state(session: AsyncSession, model_id: UUID) -> ModelState:
    model = await find_model(session, model_id)
    return ModelState.UNKNOWN_MODEL if model is None else model.state


async def _active(
    session: AsyncSession, agent_id: UUID, *, lock: bool = False
) -> ModelConfigRecord | None:
    config_id = await _active_id(session, agent_id, lock=lock)
    return None if config_id is None else await _read(session, config_id)


async def _active_id(session: AsyncSession, agent_id: UUID, *, lock: bool = False) -> UUID | None:
    statement = select(_agents.c.model_config_id).where(
        _agents.c.id == agent_id, _agents.c.deleted_at.is_(None)
    )
    if lock:
        statement = statement.with_for_update(key_share=True)
    row = (await session.execute(statement)).one_or_none()
    if row is None:
        raise AgentNotFoundError(agent_id)
    return cast(UUID | None, row[0])


async def _read(session: AsyncSession, config_id: UUID) -> ModelConfigRecord:
    row = (await session.execute(_select().where(_configs.c.id == config_id))).mappings().one()
    return ModelConfigRecord.model_validate(dict(row))
