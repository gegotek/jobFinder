import json
from pathlib import Path

from app.main import create_app

OPENAPI_PATH = Path(__file__).resolve().parents[1] / "openapi.json"

CONTRACT = {
    ("get", "/api/v1/health"),
    ("get", "/api/v1/offers"),
    ("get", "/api/v1/offers/{id}"),
    ("put", "/api/v1/offers/{id}/state"),
    ("delete", "/api/v1/offers/{id}/state"),
    ("get", "/api/v1/profile"),
    ("put", "/api/v1/profile"),
    ("get", "/api/v1/providers"),
    ("post", "/api/v1/sync"),
    ("get", "/api/v1/sync-runs"),
    ("get", "/api/v1/sync-runs/{id}"),
}


def test_openapi_matches_committed_schema() -> None:
    generated = create_app().openapi()
    committed = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))

    assert generated == committed


def test_openapi_paths_match_the_contract_and_omit_http_validation_error() -> None:
    generated = create_app().openapi()
    paths = {
        (method, path)
        for path, operations in generated["paths"].items()
        for method in operations
        if method in {"get", "put", "post", "delete", "patch"}
    }

    assert paths == CONTRACT
    assert "HTTPValidationError" not in generated.get("components", {}).get("schemas", {})
