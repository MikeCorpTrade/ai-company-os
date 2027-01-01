"""Contrat LLM, adaptateur et fournisseur factice (TS-031), sans aucun réseau externe."""

import asyncio
import json
import logging
import threading
import time
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any
from uuid import uuid4

import httpx
import pytest
from pydantic import BaseModel, ConfigDict, SecretStr, ValidationError

from aicos.config import Environment
from aicos.llm.contracts import (
    AssistantMessage,
    Capabilities,
    ChatRequest,
    ChatResponse,
    ErrorKind,
    FinishReason,
    LLMError,
    LLMProvider,
    StreamEvent,
    SystemMessage,
    TextDelta,
    ToolCall,
    ToolDefinition,
    ToolResultMessage,
    Usage,
    UserMessage,
)
from aicos.llm.fake import DEFAULT_REPLY, FakeProvider
from aicos.llm.openai_compatible import MAX_RESPONSE_BYTES, OpenAICompatibleProvider
from aicos.llm.secrets import read_environment_key
from aicos.logs import correlation_context
from tests.api_client import written_logs

pytestmark = pytest.mark.anyio

KEY = "s3cr3t-llm-key"
PROMPT = "s3cr3t-prompt"
ANSWER = "s3cr3t-answer"
LEAK = "s3cr3t"  # commun à tout ce qui ne doit jamais sortir
USAGE = {"prompt_tokens": 12, "completion_tokens": 3}


class SearchArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str
    limit: int = 5


SEARCH = ToolDefinition(name="search", description="Cherche.", arguments=SearchArguments)


class Server:
    """Fournisseur simulé : rend les réponses prévues et garde les requêtes et les attentes."""

    def __init__(self, *replies: httpx.Response | Exception) -> None:
        self.replies = list(replies)
        self.requests: list[httpx.Request] = []
        self.waits: list[float] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    async def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)

    def provider(self, **options: Any) -> OpenAICompatibleProvider:
        defaults: dict[str, Any] = {
            "code": "local",
            "base_url": "https://llm.example/v1/",
            "secret_ref": "local",
            "read_key": lambda _: SecretStr(KEY),
            "sleep": self.sleep,
            "transport": httpx.MockTransport(self),
        }
        return OpenAICompatibleProvider(**(defaults | options))

    async def chat(self, request: ChatRequest | None = None, **options: Any) -> ChatResponse:
        async with self.provider(**options) as provider:
            return await provider.chat(request or ask())

    async def failure(self, request: ChatRequest | None = None, **options: Any) -> LLMError:
        with pytest.raises(LLMError) as failed:
            await self.chat(request, **options)
        assert LEAK not in str(failed.value) + repr(failed.value)
        return failed.value

    async def stream(self, request: ChatRequest | None = None) -> list[StreamEvent]:
        async with self.provider() as provider:
            return [event async for event in provider.stream(request or ask())]


def ask(**changes: Any) -> ChatRequest:
    fields: dict[str, Any] = {
        "model": "org/small:free",
        "messages": (UserMessage(content=PROMPT),),
        "max_output_tokens": 100,
    }
    return ChatRequest(**(fields | changes))


def answer(
    content: str | None = ANSWER, finish: str | None = "stop", **message: Any
) -> httpx.Response:
    choice = {"message": {"role": "assistant", "content": content, **message}}
    body = {"choices": [choice | {"finish_reason": finish}], "usage": USAGE}
    return httpx.Response(200, json=body)


def wire_call(arguments: str = '{"query": "x"}', name: str = "search", id: str = "c1") -> Any:
    return {"id": id, "type": "function", "function": {"name": name, "arguments": arguments}}


def sse(*events: dict[str, Any], done: bool = True) -> httpx.Response:
    lines = [f"data: {json.dumps(event)}\n\n" for event in events]
    return httpx.Response(200, text=": ping\n\n" + "".join(lines) + "data: [DONE]\n\n" * done)


def delta(finish: str | None = None, **content: Any) -> dict[str, Any]:
    return {"choices": [{"delta": content, "finish_reason": finish}]}


# --- Génération -----------------------------------------------------------------------------------


async def test_chat_sends_the_request_and_normalizes_the_response() -> None:
    server = Server(answer())
    call = ToolCall(id="c0", name="search", arguments=SearchArguments(query="avant"))
    request = ask(
        messages=(
            SystemMessage(content="Règles."),
            UserMessage(content="Question ?"),
            AssistantMessage(tool_calls=(call,)),
            ToolResultMessage(tool_call_id="c0", content="Trois résultats."),
        ),
        tools=(SEARCH,),
        temperature=0.2,
    )

    response = await server.chat(request)

    assert response.text == ANSWER
    assert response.finish_reason is FinishReason.COMPLETED
    assert response.usage == Usage(input_tokens=12, output_tokens=3)
    [sent] = server.requests
    assert str(sent.url) == "https://llm.example/v1/chat/completions"
    assert sent.headers["authorization"] == f"Bearer {KEY}"
    assert json.loads(sent.content) == {
        "model": "org/small:free",
        "max_tokens": 100,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": "Règles."},
            {"role": "user", "content": "Question ?"},
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [wire_call('{"query":"avant","limit":5}', id="c0")],
            },
            {"role": "tool", "tool_call_id": "c0", "content": "Trois résultats."},
        ],
        "tools": [
            {
                "type": "function",
                "function": {
                    "name": "search",
                    "description": "Cherche.",
                    "parameters": SearchArguments.model_json_schema(),
                },
            }
        ],
    }


@pytest.mark.parametrize(
    ("finish", "expected"),
    [("length", FinishReason.TRUNCATED), ("content_filter", FinishReason.FILTERED)],
)
async def test_incomplete_answers_are_not_presented_as_complete(
    finish: str, expected: FinishReason
) -> None:
    response = await Server(answer(None, finish)).chat()
    assert (response.text, response.finish_reason) == (None, expected)


async def test_missing_usage_is_not_invented() -> None:
    body = {"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}]}
    assert (await Server(httpx.Response(200, json=body)).chat()).usage is None


@pytest.mark.parametrize(
    "reply",
    [
        httpx.Response(200, text="<html>"),
        httpx.Response(200, json=[]),
        httpx.Response(200, json={"choices": []}),
        answer(finish=None),
        answer(finish="inconnu"),
        answer(""),
        answer(None, "tool_calls"),
    ],
)
async def test_invalid_response_is_a_provider_error(reply: httpx.Response) -> None:
    server = Server(reply)
    error = await server.failure()
    assert (error.kind, error.retryable) == (ErrorKind.PROVIDER_ERROR, True)
    assert len(server.requests) == 1  # un second essai coûterait du quota : E4 décide


async def test_oversized_response_is_refused() -> None:
    error = await Server(httpx.Response(200, content=b"x" * (MAX_RESPONSE_BYTES + 1))).failure()
    assert error.code == "response_too_large"


# --- Outils ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("finish", ["tool_calls", "stop"])
async def test_tool_calls_are_typed(finish: str) -> None:
    calls = [wire_call('{"query": "x", "limit": 2}'), wire_call(id="c2")]
    response = await Server(answer(None, finish, tool_calls=calls)).chat(ask(tools=(SEARCH,)))

    assert response.finish_reason is FinishReason.TOOL_CALLS
    assert [call.arguments for call in response.tool_calls] == [
        SearchArguments(query="x", limit=2),
        SearchArguments(query="x"),
    ]


@pytest.mark.parametrize(
    ("calls", "finish"),
    [
        ([wire_call(name="delete_all")], "tool_calls"),
        ([wire_call("{pas du json")], "tool_calls"),
        ([wire_call("{}")], "tool_calls"),
        ([wire_call('{"query": 3}')], "tool_calls"),
        ([wire_call('{"query": "x", "limit": "2"}')], "tool_calls"),
        ([wire_call('{"query": "x", "admin": true}')], "tool_calls"),
        ([wire_call(id="")], "tool_calls"),
        ([wire_call(), wire_call()], "tool_calls"),
        ([wire_call()], "length"),
    ],
    ids=[
        "outil inconnu",
        "json invalide",
        "champ absent",
        "mauvais type",
        "type converti",
        "champ inconnu",
        "sans identifiant",
        "identifiant en double",
        "réponse tronquée",
    ],
)
async def test_invalid_tool_calls_never_reach_the_caller(calls: list[Any], finish: str) -> None:
    error = await Server(answer(None, finish, tool_calls=calls)).failure(ask(tools=(SEARCH,)))

    assert error.kind is ErrorKind.PROVIDER_ERROR
    assert error.usage == Usage(input_tokens=12, output_tokens=3)  # tokens consommés malgré tout


async def test_tool_not_offered_is_refused() -> None:
    error = await Server(answer(None, "tool_calls", tool_calls=[wire_call()])).failure()
    assert error.code == "invalid_tool_call"


def test_tool_definitions_are_strict() -> None:
    class Loose(BaseModel):
        query: str

    with pytest.raises(ValidationError, match="extra='forbid'"):
        ToolDefinition(name="search", description="Cherche.", arguments=Loose)
    with pytest.raises(ValidationError, match="même nom"):
        ask(tools=(SEARCH, SEARCH))


# --- Erreurs et réessais --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "kind", "retryable"),
    [
        (400, ErrorKind.INVALID_REQUEST, False),
        (401, ErrorKind.AUTH, False),
        (403, ErrorKind.AUTH, False),
        (404, ErrorKind.INVALID_REQUEST, False),
        (402, ErrorKind.QUOTA_EXHAUSTED, True),
        (302, ErrorKind.PROVIDER_ERROR, False),
    ],
)
async def test_final_errors_are_not_retried(status: int, kind: ErrorKind, retryable: bool) -> None:
    headers = {"location": "https://evil.example/"}
    server = Server(httpx.Response(status, headers=headers, json={"error": {"message": LEAK}}))

    error = await server.failure()

    assert (error.kind, error.code, error.retryable) == (kind, f"http_{status}", retryable)
    assert len(server.requests) == 1


@pytest.mark.parametrize(
    ("reply", "kind"),
    [
        (httpx.Response(429), ErrorKind.RATE_LIMITED),
        (httpx.Response(500), ErrorKind.UNAVAILABLE),
        (httpx.Response(503), ErrorKind.UNAVAILABLE),
        (httpx.ConnectError(LEAK), ErrorKind.UNAVAILABLE),
    ],
)
async def test_retries_are_short_and_bounded(
    reply: httpx.Response | Exception, kind: ErrorKind
) -> None:
    server = Server(reply, reply, reply, answer())
    error = await server.failure()
    assert (error.kind, error.retryable) == (kind, True)
    assert server.waits == [0.5, 1.0]

    recovered = Server(reply, answer())
    assert (await recovered.chat()).text == ANSWER
    assert recovered.waits == [0.5]


async def test_retry_after_is_respected_or_handed_over() -> None:
    short = Server(httpx.Response(429, headers={"retry-after": "3"}), answer())
    await short.chat()
    assert short.waits == [pytest.approx(3, abs=0.2)]

    later = datetime.now(UTC).replace(microsecond=0) + timedelta(hours=2)
    for value in (format_datetime(later, usegmt=True), "7200"):
        long = Server(httpx.Response(429, headers={"retry-after": value}))
        error = await long.failure()
        assert error.retry_at is not None
        assert abs(error.retry_at - later) < timedelta(seconds=5)
        assert long.waits == []

    absurd = Server(*[httpx.Response(429, headers={"retry-after": "9" * 400})] * 3)
    assert (await absurd.failure()).retry_at is None


async def test_exhausted_quota_is_not_a_rate_limit() -> None:
    body = {"error": {"code": "insufficient_quota", "message": LEAK}}
    server = Server(httpx.Response(429, json=body, headers={"retry-after": "1"}))
    error = await server.failure()
    assert error.kind is ErrorKind.QUOTA_EXHAUSTED
    assert error.retry_at is not None
    assert server.waits == []


async def test_deadline_covers_the_whole_call() -> None:
    async def slow(_: httpx.Request) -> httpx.Response:
        await asyncio.sleep(30)
        return answer()

    started = time.monotonic()
    error = await Server().failure(ask(timeout_seconds=0.1), transport=httpx.MockTransport(slow))
    assert error.kind is ErrorKind.TIMEOUT
    assert time.monotonic() - started < 5

    # Une attente plus longue que le temps restant n'est pas commencée.
    short = Server(httpx.Response(503))
    assert (await short.failure(ask(timeout_seconds=0.3))).kind is ErrorKind.UNAVAILABLE
    assert short.waits == []


# --- Flux -----------------------------------------------------------------------------------------


async def test_stream_gives_text_then_the_full_response() -> None:
    server = Server(
        sse(delta(content="Bon"), delta(content="jour"), delta("stop"), {"usage": USAGE})
    )
    *texts, last = await server.stream()

    assert texts == [TextDelta(text="Bon"), TextDelta(text="jour")]
    assert isinstance(last, ChatResponse)
    assert (last.text, last.finish_reason) == ("Bonjour", FinishReason.COMPLETED)
    assert last.usage == Usage(input_tokens=12, output_tokens=3)
    assert json.loads(server.requests[0].content)["stream"] is True


async def test_stream_rebuilds_split_tool_calls() -> None:
    def part(index: int, arguments: str, **head: Any) -> dict[str, Any]:
        function = {"arguments": arguments, **({"name": "search"} if head else {})}
        return delta(tool_calls=[{"index": index, "function": function, **head}])

    server = Server(
        sse(
            part(0, '{"que', id="a"),
            part(1, '{"query": "deux"}', id="b"),
            part(0, 'ry": "un"}'),
            delta("tool_calls"),
        )
    )
    [last] = await server.stream(ask(tools=(SEARCH,)))

    assert isinstance(last, ChatResponse)
    assert [(call.id, call.arguments) for call in last.tool_calls] == [
        ("a", SearchArguments(query="un")),
        ("b", SearchArguments(query="deux")),
    ]


@pytest.mark.parametrize(
    ("events", "code"),
    [
        ([delta(content="Bon") | {"usage": USAGE}], "stream_interrupted"),
        ([delta(content="Bon") | {"usage": USAGE}, {"error": {"message": LEAK}}], "stream_error"),
        ([delta(content="Bon") | {"usage": USAGE}, {"choices": "x"}], "invalid_response"),
    ],
)
async def test_broken_stream_ends_with_an_error(events: list[Any], code: str) -> None:
    server = Server(sse(*events, done=False), sse())
    received: list[StreamEvent] = []
    async with server.provider() as provider:
        with pytest.raises(LLMError) as failed:
            async for event in provider.stream(ask()):
                received.append(event)

    assert received == [TextDelta(text="Bon")]
    assert failed.value.code == code
    assert failed.value.usage == Usage(input_tokens=12, output_tokens=3)
    assert len(server.requests) == 1  # un réessai répéterait le texte déjà reçu


async def test_abandoned_stream_is_logged_and_closed(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    server = Server(sse(delta(content="Bon"), delta(content="jour"), delta("stop")))
    async with server.provider() as provider:
        events = provider.stream(ask())
        assert await anext(events) == TextDelta(text="Bon")
        await events.aclose()
    assert "llm.call_aborted" in written_logs(caplog)


async def test_usage_of_an_empty_response_is_kept() -> None:
    error = await Server(httpx.Response(200, json={"choices": [], "usage": USAGE})).failure()
    assert error.usage == Usage(input_tokens=12, output_tokens=3)


async def test_last_event_without_newline_is_read() -> None:
    body = sse(delta(content="ok"), delta("stop"), done=False).text.rstrip()
    *_, last = await Server(httpx.Response(200, text=body)).stream()
    assert isinstance(last, ChatResponse)
    assert last.text == "ok"


async def test_stream_is_retried_before_its_first_event() -> None:
    server = Server(httpx.Response(503), sse(delta(content="ok"), delta("stop")))
    assert len(await server.stream()) == 2


@pytest.mark.parametrize("provider_kind", ["openai", "fake"])
async def test_missing_capability_is_refused_before_the_network(provider_kind: str) -> None:
    server = Server()
    limited = Capabilities(streaming=False, tools=False)
    provider: LLMProvider = (
        server.provider(capabilities=limited)
        if provider_kind == "openai"
        else FakeProvider(Environment.TEST, capabilities=limited)
    )
    with pytest.raises(LLMError, match="tools_not_supported"):
        await provider.chat(ask(tools=(SEARCH,)))
    with pytest.raises(LLMError, match="streaming_not_supported"):
        await anext(provider.stream(ask()))
    assert server.requests == []


# --- Secrets, adresse et logs ---------------------------------------------------------------------


async def test_key_is_read_by_reference_at_each_call(monkeypatch: pytest.MonkeyPatch) -> None:
    server = Server(answer(), answer())
    async with server.provider(read_key=read_environment_key, secret_ref="my-llm") as provider:  # noqa: S106
        with pytest.raises(LLMError, match="missing_key"):
            await provider.chat(ask())
        for key in ("first", "second"):
            monkeypatch.setenv("AICOS_LLM_KEY_MY_LLM", key)
            await provider.chat(ask())
    sent = [request.headers["authorization"] for request in server.requests]
    assert sent == ["Bearer first", "Bearer second"]


@pytest.mark.parametrize("key", [f"{LEAK}\nX-Evil: 1", f"{LEAK} x", f"{LEAK}é"])
async def test_malformed_key_is_not_sent_nor_shown(key: str) -> None:
    server = Server()
    error = await server.failure(read_key=lambda _: SecretStr(key))
    assert (error.kind, error.code) == (ErrorKind.AUTH, "malformed_key")


async def test_provider_without_key_sends_none() -> None:
    server = Server(answer())
    await server.chat(secret_ref=None, base_url="http://127.0.0.1:11434/v1")
    assert "authorization" not in server.requests[0].headers


@pytest.mark.parametrize("reference", ["", "DATABASE_URL", "../x", "a b", "a_b", "a\n"])
def test_reference_cannot_name_another_secret(reference: str) -> None:
    with pytest.raises(ValueError, match="référence"):
        Server().provider(secret_ref=reference)


@pytest.mark.parametrize(
    "url",
    [
        "",
        "llm.example/v1",
        "http://llm.example/v1",
        "http://localhost.evil.example/v1",
        "ftp://llm.example",
        f"https://user:{LEAK}@llm.example/v1",
        f"https://llm.example/v1?key={LEAK}",
    ],
)
def test_unsafe_address_is_refused_without_being_shown(url: str) -> None:
    with pytest.raises(ValueError, match="adresse de fournisseur invalide") as refused:
        Server().provider(base_url=url)
    assert LEAK not in str(refused.value)


async def test_logs_carry_correlation_and_usage_but_no_content(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    correlation_id, run_id = uuid4(), uuid4()
    server = Server(httpx.Response(503, text=LEAK), answer(), httpx.Response(401, text=LEAK))
    with correlation_context(correlation_id, run_id=run_id):
        await server.chat()
        await server.failure()
        logs = written_logs(caplog)

    assert LEAK not in logs
    entries = [json.loads(line) for line in logs.splitlines()]
    done, failed = [entry for entry in entries if entry["event"].startswith("llm.")]
    for entry in (done, failed):
        assert entry["correlation_id"] == str(correlation_id)
        assert entry["run_id"] == str(run_id)
        assert (entry["provider"], entry["model"]) == ("local", "org/small:free")
    assert (done["event"], done["attempts"]) == ("llm.call", 2)
    assert (done["input_tokens"], done["output_tokens"]) == (12, 3)
    assert (failed["event"], failed["error_kind"]) == ("llm.call_failed", "auth")


def test_contents_are_hidden_from_repr() -> None:
    call = ToolCall(id="c", name="search", arguments=SearchArguments(query=LEAK))
    response = ChatResponse(
        text=LEAK,
        tool_calls=(call,),
        finish_reason=FinishReason.TOOL_CALLS,
        usage=None,
        latency_ms=0,
    )
    messages = (
        SystemMessage(content=LEAK),
        AssistantMessage(content=LEAK, tool_calls=(call,)),
        ToolResultMessage(tool_call_id="c", content=LEAK),
    )
    assert LEAK not in repr((response, TextDelta(text=LEAK), ask(messages=messages)))


# --- Vrai serveur HTTP, sur la boucle locale ------------------------------------------------------


@pytest.fixture
def local_url() -> Iterator[str]:
    """Envoie les en-têtes et un premier morceau, puis ne répond plus."""
    release = threading.Event()

    class Stalled(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            self.rfile.read(int(self.headers["content-length"]))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(f"data: {json.dumps(delta(content='Bon'))}\n\n".encode())
            self.wfile.flush()
            release.wait(10)

        def log_message(self, format: str, *args: Any) -> None: ...

    server = HTTPServer(("127.0.0.1", 0), Stalled)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}/v1"
    release.set()
    server.shutdown()
    server.server_close()


async def test_stalled_stream_stops_at_the_deadline(local_url: str) -> None:
    received: list[StreamEvent] = []

    async def read(events: AsyncIterator[StreamEvent]) -> None:
        async for event in events:
            received.append(event)

    async with OpenAICompatibleProvider(
        code="local", base_url=local_url, secret_ref=None
    ) as provider:
        with pytest.raises(LLMError) as failed:
            await read(provider.stream(ask(timeout_seconds=0.5)))

    assert received == [TextDelta(text="Bon")]
    assert failed.value.kind is ErrorKind.TIMEOUT


# --- Fournisseur factice --------------------------------------------------------------------------


@pytest.mark.parametrize("environment", [item for item in Environment if item != "test"])
def test_fake_provider_is_refused_outside_tests(environment: Environment) -> None:
    with pytest.raises(ValueError, match="AICOS_ENV=test"):
        FakeProvider(environment)


async def test_fake_provider_is_deterministic() -> None:
    planned = ChatResponse(
        text="Prévu", finish_reason=FinishReason.COMPLETED, usage=None, latency_ms=0
    )
    fake = FakeProvider(Environment.TEST, [planned, LLMError(ErrorKind.TIMEOUT, "test")])

    *texts, last = [event async for event in fake.stream(ask())]
    assert "".join(part.text for part in texts if isinstance(part, TextDelta)) == "Prévu"
    assert last == planned
    with pytest.raises(LLMError, match="timeout"):
        await fake.chat(ask())
    assert await fake.chat(ask()) == DEFAULT_REPLY
    assert len(fake.requests) == 3
