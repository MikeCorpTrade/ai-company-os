"""Contrôle de ``Host`` et ``Origin`` (TS-014, CA2), sans base de données."""

import pytest
from fastapi.testclient import TestClient
from starlette.types import Message, Receive, Scope, Send
from starlette.websockets import WebSocketDisconnect

from aicos.api import create_app
from aicos.api.host_guard import HostGuardMiddleware
from tests.api_client import api_settings, payload

BASE_URL = "http://127.0.0.1:8000"


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(api_settings()), base_url=BASE_URL)


@pytest.mark.parametrize("host", ["localhost", "localhost:8000", "127.0.0.1:18000", "LocalHost"])
def test_local_hosts_are_accepted(client: TestClient, host: str) -> None:
    assert client.get("/healthz", headers={"host": host}).status_code == 200


@pytest.mark.parametrize(
    "host",
    [
        "evil.example",
        "evil.example:8000",
        "localhost.evil.example",
        "evil-localhost",
        "localhost.",
        "localhost:8000@evil.example",
        "localhost:",
        "localhost, evil.example",
        "192.168.1.10:8000",
        "0.0.0.0:8000",
        "[::1]:8000",
        "api:8000",
        "",
    ],
)
@pytest.mark.parametrize("path", ["/healthz", "/agents", "/openapi.json", "/absent"])
def test_other_hosts_are_refused_on_every_path(client: TestClient, host: str, path: str) -> None:
    response = client.get(path, headers={"host": host})

    assert response.status_code == 403
    assert response.json()["code"] == "host_not_allowed"


@pytest.mark.parametrize(
    "origin", ["http://localhost:3000", "http://127.0.0.1:3000", BASE_URL, "HTTP://LOCALHOST:3000"]
)
def test_dashboard_and_same_origin_are_accepted(client: TestClient, origin: str) -> None:
    assert client.get("/healthz", headers={"origin": origin}).status_code == 200


@pytest.mark.parametrize(
    "origin",
    [
        "null",
        "",
        "https://evil.example",
        "http://localhost:4000",
        "https://localhost:3000",
        "http://localhost:3000.evil.example",
        "http://localhost:8000",
    ],
)
def test_other_origins_are_refused(client: TestClient, origin: str) -> None:
    """Même en lecture, et avant tout contrôle du corps (415 ou 422)."""
    read = client.get("/healthz", headers={"origin": origin})
    write = client.post("/agents", content=b"x", headers={"origin": origin})

    for response in (read, write):
        assert response.status_code == 403
        assert response.json()["code"] == "origin_not_allowed"


def test_dns_rebinding_cannot_write(client: TestClient) -> None:
    """La page hostile est « de même origine » pour le navigateur : Host et Origin concordent."""
    headers = {"host": "evil.example:8000", "origin": "http://evil.example:8000"}

    response = client.post("/agents", json=payload(), headers=headers)

    assert response.status_code == 403
    assert response.json()["code"] == "host_not_allowed"


def test_refused_websocket_is_closed(client: TestClient) -> None:
    with (
        pytest.raises(WebSocketDisconnect) as closed,
        client.websocket_connect("/flux", headers={"host": "evil.example"}),
    ):
        pass

    assert closed.value.code == 1008


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ([], "host_not_allowed"),
        ([(b"host", b"localhost"), (b"host", b"evil.example")], "host_not_allowed"),
        (
            [
                (b"host", b"localhost"),
                (b"origin", b"http://localhost:3000"),
                (b"origin", b"https://evil.example"),
            ],
            "origin_not_allowed",
        ),
    ],
)
async def test_missing_or_repeated_headers_are_refused(
    headers: list[tuple[bytes, bytes]], expected: str
) -> None:
    async def never(_scope: Scope, _receive: Receive, _send: Send) -> None:
        pytest.fail("la requête refusée a atteint l'application")

    async def receive() -> Message:
        return {"type": "http.request", "body": b"", "more_body": False}

    sent: list[Message] = []

    async def send(message: Message) -> None:
        sent.append(message)

    guard = HostGuardMiddleware(never, ["localhost"], ["http://localhost:3000"])
    scope: Scope = {"type": "http", "method": "GET", "scheme": "http", "path": "/"}
    await guard({**scope, "headers": headers}, receive, send)

    assert sent[0]["status"] == 403
    assert expected.encode() in sent[1]["body"]
