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
    sort = next(
        param
        for param in generated["paths"]["/api/v1/offers"]["get"]["parameters"]
        if param["name"] == "sort"
    )
    sort_schema = sort["schema"]
    if "$ref" in sort_schema:
        sort_schema = generated["components"]["schemas"][sort_schema["$ref"].rsplit("/", 1)[-1]]
    assert set(sort_schema["enum"]) == {
        "score",
        "-score",
        "published_at",
        "-published_at",
        "salary",
        "-salary",
    }
    status = generated["components"]["schemas"]["OfferItem"]["properties"]["status"]
    status_schema = status["anyOf"][0] if "anyOf" in status else status
    if "$ref" in status_schema:
        status_schema = generated["components"]["schemas"][status_schema["$ref"].rsplit("/", 1)[-1]]
    assert set(status_schema["enum"]) == {"saved", "applied", "rejected", "hidden"}
    published = generated["components"]["schemas"]["OfferItem"]["properties"]["published_at"]
    published_schema = published["anyOf"][0] if "anyOf" in published else published
    assert published_schema.get("format") == "date-time"
