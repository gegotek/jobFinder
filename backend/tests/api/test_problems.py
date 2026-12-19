from fastapi.testclient import TestClient

from app.main import create_app
from app.settings import Settings
from tests.fakes import NOW, FixedClock


def test_unknown_route_is_problem_json(api) -> None:
    response = api.client.get("/api/v1/missing")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["status"] == 404
    assert body["type"] == "about:blank"
    assert "title" in body
    assert "detail" in body


def test_wrong_method_is_problem_json(api) -> None:
    response = api.client.post("/api/v1/health")

    assert response.status_code == 405
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["status"] == 405
    assert "GET" in response.headers.get("allow", "")


def test_unhandled_error_is_problem_json_without_the_exception_text() -> None:
    app = create_app(Settings(db_url="sqlite://"), FixedClock(NOW))

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("secret failure")

    with TestClient(app, base_url="http://localhost", raise_server_exceptions=False) as client:
        response = client.get("/boom")

    assert response.status_code == 500
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["detail"] == "Internal server error"
    assert "secret failure" not in response.text
