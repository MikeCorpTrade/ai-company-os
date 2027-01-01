"""Fournisseur factice et déterministe (TS-007, TS-031 CA4) : aucun réseau, tests seulement."""

from collections.abc import AsyncGenerator, Iterable

from aicos.config import Environment
from aicos.llm.contracts import (
    Capabilities,
    ChatRequest,
    ChatResponse,
    FinishReason,
    LLMError,
    StreamEvent,
    TextDelta,
    Usage,
    require_capabilities,
)

DEFAULT_REPLY = ChatResponse(
    text="Réponse factice.",
    finish_reason=FinishReason.COMPLETED,
    usage=Usage(input_tokens=1, output_tokens=1),
    latency_ms=0,
)


class FakeProvider:
    """Rend les réponses ou erreurs prévues, dans l'ordre, puis toujours ``DEFAULT_REPLY``."""

    def __init__(
        self,
        environment: Environment,
        replies: Iterable[ChatResponse | LLMError] = (),
        *,
        capabilities: Capabilities | None = None,
    ) -> None:
        if environment is not Environment.TEST:
            msg = "le fournisseur LLM factice n'est autorisé qu'avec AICOS_ENV=test"
            raise ValueError(msg)
        self._replies = list(replies)
        self._capabilities = capabilities or Capabilities(streaming=True, tools=True)
        self.requests: list[ChatRequest] = []

    @property
    def capabilities(self) -> Capabilities:
        return self._capabilities

    async def chat(self, request: ChatRequest) -> ChatResponse:
        return self._next(request, streaming=False)

    async def stream(self, request: ChatRequest) -> AsyncGenerator[StreamEvent]:
        reply = self._next(request, streaming=True)
        if reply.text:
            # Deux morceaux dont la somme redonne le texte exact.
            middle = len(reply.text) // 2
            for part in (reply.text[:middle], reply.text[middle:]):
                if part:
                    yield TextDelta(text=part)
        yield reply

    def _next(self, request: ChatRequest, *, streaming: bool) -> ChatResponse:
        require_capabilities(self._capabilities, request, streaming=streaming)
        self.requests.append(request)
        reply = self._replies.pop(0) if self._replies else DEFAULT_REPLY
        if isinstance(reply, LLMError):
            raise reply
        return reply
