"""Adaptateur des API compatibles OpenAI : Cloudflare, Groq, Ollama… (TS-031, ADR-0005).

Sans SDK : deux formes de réponse à lire, et la maîtrise des délais, des réessais et de ce qui sort
dans les logs. Tout ce que renvoie le fournisseur est une donnée non fiable : taille bornée, forme
validée, texte d'erreur jamais repris.
"""

import asyncio
import json
import logging
import time
from collections.abc import AsyncGenerator, AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from http import HTTPStatus
from ipaddress import ip_address
from types import TracebackType
from typing import Any, Self

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from aicos.llm.contracts import (
    AssistantMessage,
    Capabilities,
    ChatRequest,
    ChatResponse,
    ErrorKind,
    FinishReason,
    LLMError,
    Message,
    StreamEvent,
    TextDelta,
    ToolCall,
    ToolDefinition,
    Usage,
    require_capabilities,
)
from aicos.llm.secrets import SecretReader, check_reference, read_environment_key

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
FIRST_BACKOFF_SECONDS = 0.5
# Au-delà, attendre bloquerait le worker : E4 replanifie à ``retry_at``.
MAX_WAIT_SECONDS = 5.0
MAX_RESPONSE_BYTES = 4 * 1024 * 1024
_MAX_ERROR_BYTES = 64 * 1024

_FINISH_REASONS = {
    "stop": FinishReason.COMPLETED,
    "tool_calls": FinishReason.TOOL_CALLS,
    "length": FinishReason.TRUNCATED,
    "content_filter": FinishReason.FILTERED,
}


# --- Forme des réponses --------------------------------------------------------------------------


class _Wire(BaseModel):
    """Champs lus dans la réponse ; les autres sont ignorés."""

    model_config = ConfigDict(extra="ignore", hide_input_in_errors=True)


class _Function(_Wire):
    name: str | None = None
    arguments: str | None = None


class _WireToolCall(_Wire):
    index: int = 0
    id: str | None = None
    function: _Function = Field(default_factory=_Function)


class _WireMessage(_Wire):
    content: str | None = None
    tool_calls: list[_WireToolCall] | None = None


class _Choice(_Wire):
    message: _WireMessage = Field(default_factory=_WireMessage)
    delta: _WireMessage = Field(default_factory=_WireMessage)
    finish_reason: str | None = None


class _WireUsage(_Wire):
    prompt_tokens: int = Field(ge=0)
    completion_tokens: int = Field(ge=0)


class _Body(_Wire):
    choices: list[_Choice] = Field(default_factory=list)
    usage: _WireUsage | None = None
    # Certains fournisseurs signalent une panne dans un flux déjà commencé.
    error: object = None


# --- Adaptateur ----------------------------------------------------------------------------------


class OpenAICompatibleProvider:
    """À fermer après usage : ``async with OpenAICompatibleProvider(…) as provider``."""

    def __init__(
        self,
        *,
        code: str,
        base_url: str,
        secret_ref: str | None,
        capabilities: Capabilities | None = None,
        read_key: SecretReader = read_environment_key,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        """``secret_ref=None`` : fournisseur sans clé, comme un modèle local."""
        self._code = code
        self._url = f"{_checked_base_url(base_url)}/chat/completions"
        self._secret_ref = None if secret_ref is None else check_reference(secret_ref)
        self._capabilities = capabilities or Capabilities(streaming=True, tools=True)
        self._read_key = read_key
        self._sleep = sleep
        # ``trust_env=False`` : ni proxy ni ``.netrc`` de la machine ne reçoit ou ne change la clé.
        # Le délai est géré ici pour tout l'appel, pas par opération réseau.
        self._client = httpx.AsyncClient(
            timeout=None,  # noqa: S113
            trust_env=False,
            follow_redirects=False,
            transport=transport,
        )

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        kind: type[BaseException] | None,
        exc: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        await self._client.aclose()

    @property
    def capabilities(self) -> Capabilities:
        return self._capabilities

    async def chat(self, request: ChatRequest) -> ChatResponse:
        require_capabilities(self._capabilities, request)
        call = _Call(self._code, request)
        with call.logged():
            async with self._open(call, _payload(request)) as response:
                raw = b"".join([part async for part in _chunks(response, call)])
            body = _parse(_Body, raw)
            call.record(body.usage)
            if not body.choices:
                raise LLMError(ErrorKind.PROVIDER_ERROR, "invalid_response", retryable=True)
            choice = body.choices[0]
            return call.finish(
                choice.message.content,
                choice.message.tool_calls or [],
                choice.finish_reason,
            )

    async def stream(self, request: ChatRequest) -> AsyncGenerator[StreamEvent]:
        require_capabilities(self._capabilities, request, streaming=True)
        call = _Call(self._code, request)
        payload = _payload(request) | {"stream": True, "stream_options": {"include_usage": True}}
        text: list[str] = []
        calls: dict[int, _WireToolCall] = {}
        finish_reason: str | None = None
        with call.logged():
            async with self._open(call, payload) as response:
                async for data in _events(response, call):
                    body = _parse(_Body, data)
                    call.record(body.usage)
                    if body.error is not None:
                        raise LLMError(ErrorKind.UNAVAILABLE, "stream_error")
                    for choice in body.choices[:1]:
                        finish_reason = choice.finish_reason or finish_reason
                        _merge(calls, choice.delta.tool_calls or [])
                        if choice.delta.content:
                            text.append(choice.delta.content)
                            yield TextDelta(text=choice.delta.content)
            if finish_reason is None:
                raise LLMError(ErrorKind.UNAVAILABLE, "stream_interrupted")
            yield call.finish(
                "".join(text), [calls[index] for index in sorted(calls)], finish_reason
            )

    @asynccontextmanager
    async def _open(self, call: "_Call", payload: dict[str, Any]) -> AsyncIterator[httpx.Response]:
        """Réponse 200 dont le corps reste à lire. Les réessais s'arrêtent ici : jamais après."""
        while True:
            call.attempts += 1
            try:
                response = await call.within(self._send(payload))
            except LLMError as error:
                delay = self._retry_delay(error, call)
                if delay is None:
                    raise
                await self._sleep(delay)
                continue
            try:
                yield response
            finally:
                await response.aclose()
            return

    async def _send(self, payload: dict[str, Any]) -> httpx.Response:
        request = self._client.build_request(
            "POST",
            self._url,
            json=payload,
            # Sans compression : la taille maximale porte sur ce qui est vraiment reçu.
            headers={"Accept-Encoding": "identity", **self._authorization()},
        )
        try:
            response = await self._client.send(request, stream=True)
        except httpx.HTTPError:
            raise LLMError(ErrorKind.UNAVAILABLE, "connection_failed") from None
        if response.status_code == HTTPStatus.OK:
            return response
        try:
            raise await _http_error(response)
        finally:
            await response.aclose()

    def _authorization(self) -> dict[str, str]:
        if self._secret_ref is None:
            return {}
        key = self._read_key(self._secret_ref)
        if key is None:
            raise LLMError(ErrorKind.AUTH, "missing_key")
        value = key.get_secret_value()
        # httpx recopierait une valeur impossible à envoyer dans le message de son erreur.
        if not value.isascii() or not value.isprintable() or " " in value:
            raise LLMError(ErrorKind.AUTH, "malformed_key")
        return {"Authorization": f"Bearer {value}"}

    @staticmethod
    def _retry_delay(error: LLMError, call: "_Call") -> float | None:
        """Attente avant un nouvel essai, ou ``None`` s'il faut rendre l'erreur."""
        if error.kind not in {ErrorKind.RATE_LIMITED, ErrorKind.UNAVAILABLE}:
            return None
        if call.attempts >= MAX_ATTEMPTS:
            return None
        delay: float = FIRST_BACKOFF_SECONDS * 2 ** (call.attempts - 1)
        if error.retry_at is not None:
            delay = max(delay, (error.retry_at - datetime.now(UTC)).total_seconds())
        return delay if delay <= MAX_WAIT_SECONDS and delay < call.remaining() else None


class _Call:
    """Un appel : délai total, nombre d'essais, résultat et log."""

    def __init__(self, provider: str, request: ChatRequest) -> None:
        self._provider = provider
        self._request = request
        self._started = time.monotonic()
        self.usage: Usage | None = None
        self.attempts = 0

    def remaining(self) -> float:
        return self._request.timeout_seconds - (time.monotonic() - self._started)

    async def within[T](self, operation: Awaitable[T]) -> T:
        """Attend ``operation`` dans la limite du délai total."""
        try:
            async with asyncio.timeout(max(self.remaining(), 0)):
                return await operation
        except TimeoutError:
            raise LLMError(ErrorKind.TIMEOUT, "deadline_exceeded") from None

    def record(self, usage: _WireUsage | None) -> None:
        """Dès sa réception : la consommation compte même si la suite échoue."""
        if usage is not None:
            self.usage = Usage(
                input_tokens=usage.prompt_tokens, output_tokens=usage.completion_tokens
            )

    def finish(
        self,
        text: str | None,
        tool_calls: list[_WireToolCall],
        finish_reason: str | None,
    ) -> ChatResponse:
        reason = _FINISH_REASONS.get(finish_reason or "")
        if reason is None:
            raise self._invalid("invalid_response")
        if tool_calls and reason in {FinishReason.TRUNCATED, FinishReason.FILTERED}:
            # Liste peut-être incomplète : n'en exécuter aucun.
            raise self._invalid("incomplete_tool_calls")
        calls = self._validated(tool_calls)
        if calls:
            # Certains fournisseurs annoncent ``stop`` malgré des appels d'outils.
            reason = FinishReason.TOOL_CALLS
        elif reason is FinishReason.TOOL_CALLS or (
            reason is FinishReason.COMPLETED and not (text or "").strip()
        ):
            raise self._invalid("empty_response")
        return ChatResponse(
            text=text or None,
            tool_calls=calls,
            finish_reason=reason,
            usage=self.usage,
            latency_ms=self._elapsed_ms(),
        )

    def _validated(self, wire: list[_WireToolCall]) -> tuple[ToolCall, ...]:
        tools = {tool.name: tool for tool in self._request.tools}
        found: dict[str, ToolCall] = {}
        for item in wire:
            tool = tools.get(item.function.name or "")
            if tool is None or not item.id or item.id in found:
                raise self._invalid("invalid_tool_call")
            try:
                arguments = tool.arguments.model_validate_json(
                    item.function.arguments or "{}", strict=True
                )
            except ValidationError:
                raise self._invalid("invalid_tool_call") from None
            found[item.id] = ToolCall(id=item.id, name=tool.name, arguments=arguments)
        return tuple(found.values())

    def _invalid(self, code: str) -> LLMError:
        return LLMError(ErrorKind.PROVIDER_ERROR, code, retryable=True)

    def _elapsed_ms(self) -> int:
        return round((time.monotonic() - self._started) * 1000)

    def logged(self) -> "_CallLog":
        return _CallLog(self)

    def log_fields(self) -> dict[str, object]:
        return {
            "provider": self._provider,
            "model": self._request.model,
            "attempts": self.attempts,
            "duration_ms": self._elapsed_ms(),
            "input_tokens": self.usage.input_tokens if self.usage else None,
            "output_tokens": self.usage.output_tokens if self.usage else None,
        }


class _CallLog:
    """Ajoute l'usage connu à l'erreur et écrit une ligne par appel, corrélation comprise."""

    def __init__(self, call: _Call) -> None:
        self._call = call

    def __enter__(self) -> None:
        return None

    def __exit__(
        self,
        kind: type[BaseException] | None,
        exc: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        fields = self._call.log_fields()
        if exc is None:
            logger.info("llm.call", extra=fields)
        elif isinstance(exc, LLMError):
            exc.usage = self._call.usage
            fields |= {"error_kind": exc.kind.value, "error_code": exc.code}
            logger.warning("llm.call_failed", extra=fields)
        else:
            # Appel annulé ou flux abandonné par l'appelant.
            logger.info("llm.call_aborted", extra=fields)


# --- Requête -------------------------------------------------------------------------------------


def _payload(request: ChatRequest) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": request.model,
        "messages": [_message(message) for message in request.messages],
        "max_tokens": request.max_output_tokens,
    }
    if request.temperature is not None:
        payload["temperature"] = request.temperature
    if request.tools:
        payload["tools"] = [_tool(tool) for tool in request.tools]
    return payload


def _message(message: Message) -> dict[str, Any]:
    if not isinstance(message, AssistantMessage):
        return message.model_dump()
    result: dict[str, Any] = {"role": message.role, "content": message.content}
    if message.tool_calls:
        result["tool_calls"] = [
            {
                "id": call.id,
                "type": "function",
                "function": {"name": call.name, "arguments": call.arguments.model_dump_json()},
            }
            for call in message.tool_calls
        ]
    return result


def _tool(tool: ToolDefinition) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.arguments.model_json_schema(),
        },
    }


def _checked_base_url(base_url: str) -> str:
    """HTTPS obligatoire, sauf vers la machine elle-même : la clé ne circule jamais en clair."""
    try:
        url = httpx.URL(base_url)
    except httpx.InvalidURL:
        url = httpx.URL("")
    secure = url.scheme == "https" or (url.scheme == "http" and _is_loopback(url.host))
    if not secure or not url.host or url.userinfo or url.query or url.fragment:
        msg = "adresse de fournisseur invalide : https://… sans identifiant ni paramètre"
        raise ValueError(msg)
    return str(url).rstrip("/")


def _is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ip_address(host).is_loopback
    except ValueError:
        return False


# --- Lecture -------------------------------------------------------------------------------------


async def _chunks(response: httpx.Response, call: _Call) -> AsyncIterator[bytes]:
    """Corps de la réponse, borné en taille et par le délai total."""
    size = 0
    parts = response.aiter_bytes()
    while True:
        try:
            part = await call.within(anext(parts, None))
        except httpx.HTTPError:
            raise LLMError(ErrorKind.UNAVAILABLE, "connection_lost") from None
        if part is None:
            return
        size += len(part)
        if size > MAX_RESPONSE_BYTES:
            raise LLMError(ErrorKind.PROVIDER_ERROR, "response_too_large")
        yield part


async def _events(response: httpx.Response, call: _Call) -> AsyncIterator[bytes]:
    """Données des événements SSE, jusqu'à ``[DONE]`` ou la fin du corps."""
    buffer = b""
    async for part in _chunks(response, call):
        *lines, buffer = (buffer + part).split(b"\n")
        for line in lines:
            if line.startswith(b"data:"):
                data = line.removeprefix(b"data:").strip()
                if data == b"[DONE]":
                    return
                yield data
    # Dernière ligne sans saut de ligne final.
    data = buffer.removeprefix(b"data:").strip()
    if buffer.startswith(b"data:") and data != b"[DONE]":
        yield data


def _merge(calls: dict[int, _WireToolCall], deltas: list[_WireToolCall]) -> None:
    """Un flux découpe chaque appel d'outil : identifiant et nom d'abord, arguments ensuite."""
    for delta in deltas:
        known = calls.setdefault(delta.index, _WireToolCall(index=delta.index))
        known.id = known.id or delta.id
        known.function.name = known.function.name or delta.function.name
        known.function.arguments = (known.function.arguments or "") + (
            delta.function.arguments or ""
        )


def _parse[T: BaseModel](model: type[T], raw: bytes) -> T:
    try:
        return model.model_validate_json(raw)
    except ValidationError:
        raise LLMError(ErrorKind.PROVIDER_ERROR, "invalid_response", retryable=True) from None


# --- Erreurs -------------------------------------------------------------------------------------


async def _http_error(response: httpx.Response) -> LLMError:
    status = response.status_code
    code = f"http_{status}"
    if status in {HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN}:
        return LLMError(ErrorKind.AUTH, code)
    if status == HTTPStatus.PAYMENT_REQUIRED:
        return LLMError(ErrorKind.QUOTA_EXHAUSTED, code, retry_at=_retry_at(response))
    if status == HTTPStatus.TOO_MANY_REQUESTS:
        quota = await _mentions_quota(response)
        kind = ErrorKind.QUOTA_EXHAUSTED if quota else ErrorKind.RATE_LIMITED
        return LLMError(kind, code, retry_at=_retry_at(response))
    if status == HTTPStatus.REQUEST_TIMEOUT or status >= HTTPStatus.INTERNAL_SERVER_ERROR:
        return LLMError(ErrorKind.UNAVAILABLE, code, retry_at=_retry_at(response))
    if status >= HTTPStatus.BAD_REQUEST:
        return LLMError(ErrorKind.INVALID_REQUEST, code)
    # Redirection ou succès inattendu : jamais suivi, la clé partirait ailleurs.
    return LLMError(ErrorKind.PROVIDER_ERROR, code)


async def _mentions_quota(response: httpx.Response) -> bool:
    """Quota épuisé plutôt que débit dépassé, selon le ``code`` ou le ``type`` de l'erreur."""
    raw = b""
    try:
        async for part in response.aiter_bytes():
            raw += part
            if len(raw) > _MAX_ERROR_BYTES:
                return False
        error = json.loads(raw)["error"]
        return any("quota" in str(error.get(key, "")) for key in ("code", "type"))
    except (httpx.HTTPError, ValueError, LookupError, TypeError, AttributeError):
        return False


def _retry_at(response: httpx.Response) -> datetime | None:
    """``Retry-After``, en secondes ou en date ; une valeur absurde est ignorée."""
    value = response.headers.get("retry-after", "").strip()
    now = datetime.now(UTC)
    try:
        if value.replace(".", "", 1).isdecimal():
            return now + timedelta(seconds=float(value))
        parsed = parsedate_to_datetime(value)
        return parsed.astimezone(UTC) if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    except (ValueError, OverflowError, TypeError):
        return None
