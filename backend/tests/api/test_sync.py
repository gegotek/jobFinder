import json
from pathlib import Path
from threading import Barrier, Thread

from fastapi.testclient import TestClient

from app.main import create_app
from app.settings import ROOT_DIR, Settings
from tests.fakes import NOW, FixedClock

PROVIDERS = [
    {"name": "mock", "snapshot": True, "options": []},
    {"name": "json", "snapshot": False, "options": ["file"]},
]


def test_providers_match_the_contract(api) -> None:
    response = api.client.get("/api/v1/providers")

    assert response.status_code == 200
    assert response.json() == PROVIDERS


def test_mock_sync_twice_creates_then_leaves_offers_unchanged(api) -> None:
    first = api.client.post("/api/v1/sync", json={"provider": "mock"})
    second = api.client.post("/api/v1/sync", json={"provider": "mock"})

    assert first.status_code == 200
    assert first.json()["created"] == 15
    assert first.json()["status"] == "succeeded"
    assert second.json()["created"] == 0
    assert second.json()["unchanged"] == 15


def test_valid_json_file_succeeds(api) -> None:
    (api.import_dir / "jobs.json").write_text(
        json.dumps(
            {
                "schema_version": "1",
                "source": "jjit_mcp",
                "offers": [{"external_id": "a", "title": "Dev", "company": "Acme"}],
            }
        ),
        encoding="utf-8",
    )

    response = api.client.post(
        "/api/v1/sync", json={"provider": "json", "options": {"file": "jobs.json"}}
    )

    assert response.status_code == 200
    assert response.json()["status"] == "succeeded"
    assert response.json()["created"] == 1


def test_one_bad_record_fails_the_run_and_leaves_offers_unchanged(api) -> None:
    api.client.post("/api/v1/sync", json={"provider": "mock"})
    (api.import_dir / "bad.json").write_text(
        json.dumps(
            {
                "schema_version": "1",
                "source": "sample",
                "offers": [
                    {"external_id": "ok", "title": "Dev", "company": "Acme"},
                    {"external_id": "bad", "title": "Dev", "company": ""},
                ],
            }
        ),
        encoding="utf-8",
    )

    response = api.client.post(
        "/api/v1/sync", json={"provider": "json", "options": {"file": "bad.json"}}
    )

    assert response.status_code == 200
    assert response.json()["status"] == "failed"
    assert response.json()["errors"]
    assert len(api.repository.stored_offers()) == 15


def test_invalid_json_file_fails_the_run(api) -> None:
    (api.import_dir / "bad.json").write_text("{", encoding="utf-8")

    response = api.client.post(
        "/api/v1/sync", json={"provider": "json", "options": {"file": "bad.json"}}
    )

    assert response.status_code == 200
    assert response.json()["status"] == "failed"
    assert api.repository.stored_offers() == ()


def test_too_long_file_name_fails_the_run_without_the_server_path(api) -> None:
    response = api.client.post(
        "/api/v1/sync",
        json={"provider": "json", "options": {"file": "a" * 300}},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "failed"
    assert str(api.import_dir) not in str(body["errors"])


def test_empty_file_name_is_400_with_no_run(api) -> None:
    response = api.client.post("/api/v1/sync", json={"provider": "json", "options": {"file": ""}})

    assert response.status_code == 400
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["detail"]
    assert api.client.get("/api/v1/sync-runs").json()["total"] == 0


def test_missing_file_fails_the_run(api) -> None:
    response = api.client.post(
        "/api/v1/sync", json={"provider": "json", "options": {"file": "missing.json"}}
    )

    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "failed"
    assert body["errors"] == [
        {
            "source": None,
            "external_id": None,
            "error": "import file not found in the import directory: missing.json",
        }
    ]
    assert str(api.import_dir) not in response.text


def test_escaping_paths_are_400_and_store_no_run(api, tmp_path: Path) -> None:
    outside = tmp_path / "secret.json"
    outside.write_text("{}", encoding="utf-8")
    (api.import_dir / "link.json").symlink_to(outside)

    for name in ("../x.json", str(outside), "link.json", "a\u0000b"):
        response = api.client.post(
            "/api/v1/sync", json={"provider": "json", "options": {"file": name}}
        )
        assert response.status_code == 400, name
        assert response.headers["content-type"].startswith("application/problem+json")
        if name != str(outside):
            assert str(outside) not in response.text
        assert name in response.json()["detail"]
    assert api.client.get("/api/v1/sync-runs").json()["total"] == 0


def test_unknown_provider_and_bad_options_are_400_with_no_run(api) -> None:
    cases = [
        {"provider": "nope"},
        {"provider": "json"},
        {"provider": "mock", "options": {"file": "jobs.json"}},
        {"provider": "mock", "options": {"other": "x"}},
    ]
    for body in cases:
        response = api.client.post("/api/v1/sync", json=body)
        assert response.status_code == 400, body
        assert api.client.get("/api/v1/sync-runs").json()["total"] == 0


def test_non_string_file_and_missing_content_type_are_422(api) -> None:
    typed = api.client.post("/api/v1/sync", json={"provider": "json", "options": {"file": 1}})
    raw = api.client.post("/api/v1/sync", content=b'{"provider":"mock"}')

    assert typed.status_code == 422
    assert raw.status_code == 422
    assert api.client.get("/api/v1/sync-runs").json()["total"] == 0


def test_history_is_newest_first_and_paged(api) -> None:
    api.client.post("/api/v1/sync", json={"provider": "mock"})
    api.client.post("/api/v1/sync", json={"provider": "mock"})

    page = api.client.get("/api/v1/sync-runs?page=1&page_size=1").json()
    empty = api.client.get("/api/v1/sync-runs?page=3&page_size=1").json()
    one = api.client.get(f"/api/v1/sync-runs/{page['items'][0]['id']}")
    missing = api.client.get("/api/v1/sync-runs/99")
    huge = api.client.get(f"/api/v1/sync-runs/{2**63}")

    assert page["total"] == 2
    assert page["items"][0]["id"] > 1
    assert empty["items"] == []
    assert empty["total"] == 2
    assert one.status_code == 200
    assert missing.status_code == 404
    assert huge.status_code == 422


def test_empty_history_is_200(api) -> None:
    response = api.client.get("/api/v1/sync-runs")

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "page": 1, "page_size": 25}


def test_parallel_mock_syncs_both_succeed(tmp_path: Path) -> None:
    settings = Settings(
        db_url=f"sqlite:///{tmp_path / 'jobs.db'}",
        sample_file=ROOT_DIR / "data" / "sample_jobs.json",
    )
    app = create_app(settings, FixedClock(NOW))
    barrier = Barrier(2)
    results: list[tuple[int, dict]] = []

    with TestClient(app, base_url="http://localhost") as client:

        def run() -> None:
            barrier.wait()
            response = client.post("/api/v1/sync", json={"provider": "mock"})
            results.append((response.status_code, response.json()))

        threads = [Thread(target=run), Thread(target=run)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert [status for status, _ in results] == [200, 200]
        assert {body["status"] for _, body in results} == {"succeeded"}
        assert sorted(body["created"] for _, body in results) == [0, 15]
        assert client.get("/api/v1/offers?include_inactive=true").json()["total"] == 13
