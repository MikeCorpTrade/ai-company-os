from fastapi.testclient import TestClient

from aicos.api import create_app
from tests.api_client import api_settings


def test_healthz_returns_ok() -> None:
    client = TestClient(create_app(api_settings()), base_url="http://127.0.0.1:8000")

    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
