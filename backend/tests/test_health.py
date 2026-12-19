import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.settings import Settings


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1"])
def test_health_returns_ok(host: str) -> None:
    client = TestClient(create_app(Settings(db_url="sqlite://")), base_url=f"http://{host}")

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_unknown_host_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JOBFINDER_ALLOWED_HOSTS", "localhost,127.0.0.1")
    client = TestClient(
        create_app(Settings(db_url="sqlite://")),
        base_url="http://evil.example",
    )

    response = client.get("/api/v1/health")

    assert response.status_code == 400
