"""Contrat des fournisseurs LLM (TS-031, ADR-0005, ADR-0021 §6).

Indépendant de tout fournisseur : E4 et E6 n'utilisent que ces types. Un appel passe par le routeur
et le Cost Guard (TS-032) avant d'atteindre un adaptateur. Rien n'est enregistré ici, et les textes
échangés n'apparaissent ni dans ``repr`` ni dans une erreur.
"""

from collections.abc import AsyncGenerator
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal, Protocol, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SerializeAsAny,
    field_validator,
    model_validator,
)

# Délai total d'un appel, réessais compris : il borne l'attente d'une annulation (ADR-0021 §4).
MAX_TIMEOUT_SECONDS = 60.0


class _Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


class ToolDefinition(_Contract):
    """Outil proposé au modèle. ``arguments`` fournit le schéma envoyé et valide le retour."""

    name: Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")]
    description: Annotated[str, Field(min_length=1)]
    arguments: type[BaseModel]

    @field_validator("arguments")
    @classmethod
    def _unknown_arguments_are_refused(cls, value: type[BaseModel]) -> type[BaseModel]:
        if value.model_config.get("extra") != "forbid":
            msg = "le modèle des arguments doit refuser les champs inconnus (extra='forbid')"
            raise ValueError(msg)
        return value


class ToolCall(_Contract):
    """Appel demandé par le modèle, déjà validé. L'autoriser et l'exécuter relèvent d'E6."""

    id: Annotated[str, Field(min_length=1)]
    name: str
    arguments: Annotated[SerializeAsAny[BaseModel], Field(repr=False)]


class SystemMessage(_Contract):
    role: Literal["system"] = "system"
    content: Annotated[str, Field(repr=False)]


class UserMessage(_Contract):
    role: Literal["user"] = "user"
    content: Annotated[str, Field(repr=False)]


class AssistantMessage(_Contract):
    """Tour précédent du modèle, à lui renvoyer avec le résultat de ses outils."""

    role: Literal["assistant"] = "assistant"
    content: Annotated[str | None, Field(repr=False)] = None
    tool_calls: tuple[ToolCall, ...] = ()


class ToolResultMessage(_Contract):
    role: Literal["tool"] = "tool"
    tool_call_id: str
    content: Annotated[str, Field(repr=False)]


Message = Annotated[
    SystemMessage | UserMessage | AssistantMessage | ToolResultMessage,
    Field(discriminator="role"),
]


class ChatRequest(_Contract):
    model: Annotated[str, Field(min_length=1)]
    messages: Annotated[tuple[Message, ...], Field(min_length=1)]
    tools: tuple[ToolDefinition, ...] = ()
    max_output_tokens: Annotated[int, Field(ge=1)]
    temperature: Annotated[float, Field(ge=0, le=2)] | None = None
    timeout_seconds: Annotated[float, Field(gt=0, le=MAX_TIMEOUT_SECONDS)] = MAX_TIMEOUT_SECONDS

    @model_validator(mode="after")
    def _tool_names_are_unique(self) -> Self:
        if len({tool.name for tool in self.tools}) != len(self.tools):
            msg = "deux outils portent le même nom"
            raise ValueError(msg)
        return self


class Usage(_Contract):
    input_tokens: Annotated[int, Field(ge=0)]
    output_tokens: Annotated[int, Field(ge=0)]


class FinishReason(StrEnum):
    COMPLETED = "completed"
    TOOL_CALLS = "tool_calls"
    # ``max_output_tokens`` atteint : le texte est incomplet.
    TRUNCATED = "truncated"
    FILTERED = "filtered"


class ChatResponse(_Contract):
    text: Annotated[str | None, Field(repr=False)]
    tool_calls: tuple[ToolCall, ...] = ()
    finish_reason: FinishReason
    # ``None`` si le fournisseur ne la donne pas : jamais estimée en silence.
    usage: Usage | None
    latency_ms: Annotated[int, Field(ge=0)]


class TextDelta(_Contract):
    """Morceau de texte d'un flux."""

    text: Annotated[str, Field(repr=False)]


# Un flux donne des ``TextDelta`` puis, toujours en dernier, la réponse complète.
StreamEvent = TextDelta | ChatResponse


class Capabilities(_Contract):
    streaming: bool
    tools: bool


class ErrorKind(StrEnum):
    AUTH = "auth"
    RATE_LIMITED = "rate_limited"
    QUOTA_EXHAUSTED = "quota_exhausted"
    TIMEOUT = "timeout"
    UNAVAILABLE = "unavailable"
    INVALID_REQUEST = "invalid_request"
    PROVIDER_ERROR = "provider_error"


_RETRYABLE = frozenset(
    {
        ErrorKind.RATE_LIMITED,
        ErrorKind.QUOTA_EXHAUSTED,
        ErrorKind.TIMEOUT,
        ErrorKind.UNAVAILABLE,
    }
)


class LLMError(Exception):
    """Échec normalisé. Ni texte du fournisseur, ni URL, ni clé : seulement des codes stables."""

    def __init__(
        self,
        kind: ErrorKind,
        code: str,
        *,
        retryable: bool | None = None,
        retry_at: datetime | None = None,
        usage: Usage | None = None,
    ) -> None:
        super().__init__(f"{kind.value} ({code})")
        self.kind = kind
        self.code = code
        # Utile à E4 : les réessais courts de l'adaptateur sont déjà épuisés.
        self.retryable = kind in _RETRYABLE if retryable is None else retryable
        self.retry_at = retry_at
        # Tokens consommés malgré l'échec, à compter dans les quotas ; ``None`` si inconnus.
        self.usage = usage


class LLMProvider(Protocol):
    """Fournisseur LLM. Toute erreur sort en ``LLMError``."""

    @property
    def capabilities(self) -> Capabilities: ...

    async def chat(self, request: ChatRequest) -> ChatResponse: ...

    def stream(self, request: ChatRequest) -> AsyncGenerator[StreamEvent]:
        """À fermer (``aclose``) si la lecture s'arrête avant la fin."""
        ...


def require_capabilities(
    capabilities: Capabilities, request: ChatRequest, *, streaming: bool = False
) -> None:
    """Refuse avant tout appel réseau ce que le fournisseur ne sait pas faire."""
    if request.tools and not capabilities.tools:
        raise LLMError(ErrorKind.INVALID_REQUEST, "tools_not_supported")
    if streaming and not capabilities.streaming:
        raise LLMError(ErrorKind.INVALID_REQUEST, "streaming_not_supported")
