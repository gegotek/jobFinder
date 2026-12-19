from app.application.sync_offers import SyncOffers
from app.infrastructure.providers.import_file import MockProvider
from app.settings import ROOT_DIR
from tests.rows import stored_scores


def test_detail_of_sample_001_has_breakdown_and_one_duplicate(api) -> None:
    _sync_sample(api)
    offer_id = _offer_id(api, "sample-001")

    response = api.client.get(f"/api/v1/offers/{offer_id}")
    body = response.json()

    assert response.status_code == 200
    assert body["id"] == offer_id
    assert body["score"]["version"] == "1"
    assert len(body["score"]["breakdown"]) == 5
    assert body["duplicates"] == [
        {
            "id": _offer_id(api, "other-7781"),
            "source": "sample_other",
            "url": "https://example.com/other-board/7781",
        }
    ]
    assert "description" in body
    assert "first_seen_at" in body
    assert "last_seen_at" in body
    assert "note" in body


def test_requesting_the_duplicate_returns_its_own_score(api) -> None:
    _sync_sample(api)
    first_id = _offer_id(api, "sample-001")
    other_id = _offer_id(api, "other-7781")
    first = api.client.get(f"/api/v1/offers/{first_id}").json()
    other = api.client.get(f"/api/v1/offers/{other_id}").json()
    scores = stored_scores(api.repository)

    assert other["id"] == other_id
    assert other["duplicates"][0]["id"] == first_id
    assert other["score"]["total"] == scores[other_id][0]
    assert first["score"]["total"] == scores[first_id][0]
    assert other["status"] == first["status"]
    assert other["live"] == first["live"]
    assert other["duplicate_count"] == first["duplicate_count"] == 1


def test_excluded_offer_has_zero_and_one_exclusion_entry(api) -> None:
    _sync_sample(api)

    body = api.client.get(f"/api/v1/offers/{_offer_id(api, 'sample-006')}").json()

    assert body["score"]["total"] == 0
    assert len(body["score"]["breakdown"]) == 1
    assert body["score"]["breakdown"][0]["criterion"] == "exclusion"
    assert body["score"]["breakdown"][0]["reason"].startswith("excluded")


def test_inactive_offer_is_still_readable(api) -> None:
    _sync_sample(api)

    response = api.client.get(f"/api/v1/offers/{_offer_id(api, 'sample-013')}")

    assert response.status_code == 200
    assert response.json()["live"] is False


def test_put_state_is_idempotent_and_clears_note_when_omitted(api) -> None:
    _sync_sample(api)
    offer_id = _offer_id(api, "sample-003")

    first = api.client.put(
        f"/api/v1/offers/{offer_id}/state",
        json={"status": "saved", "note": "call Monday"},
    )
    second = api.client.put(
        f"/api/v1/offers/{offer_id}/state",
        json={"status": "saved", "note": "call Monday"},
    )
    cleared = api.client.put(f"/api/v1/offers/{offer_id}/state", json={"status": "saved"})

    assert first.status_code == 200
    assert first.json() == {"status": "saved", "note": "call Monday"}
    assert second.json() == first.json()
    assert cleared.json() == {"status": "saved", "note": None}
    detail = api.client.get(f"/api/v1/offers/{offer_id}").json()
    assert detail["status"] == "saved"
    assert detail["note"] is None


def test_state_set_on_one_row_shows_on_the_other_and_delete_clears_the_group(api) -> None:
    _sync_sample(api)
    first = _offer_id(api, "sample-001")
    other = _offer_id(api, "other-7781")

    api.client.put(f"/api/v1/offers/{first}/state", json={"status": "saved", "note": "a"})
    shown = api.client.get(f"/api/v1/offers/{other}").json()
    assert shown["status"] == "saved"
    assert shown["note"] == "a"

    api.client.put(f"/api/v1/offers/{other}/state", json={"status": "applied"})
    deleted = api.client.delete(f"/api/v1/offers/{other}/state")
    again = api.client.delete(f"/api/v1/offers/{other}/state")
    detail = api.client.get(f"/api/v1/offers/{first}").json()

    assert deleted.status_code == 204
    assert again.status_code == 204
    assert detail["status"] is None
    assert detail["note"] is None


def test_hidden_group_leaves_the_default_list(api) -> None:
    _sync_sample(api)
    offer_id = _offer_id(api, "sample-003")
    api.client.put(f"/api/v1/offers/{offer_id}/state", json={"status": "hidden"})

    default_ids = {item["id"] for item in api.client.get("/api/v1/offers").json()["items"]}
    hidden = api.client.get("/api/v1/offers?status=hidden").json()["items"]

    assert offer_id not in default_ids
    assert {item["id"] for item in hidden} == {offer_id}


def test_unknown_id_is_404_for_get_put_and_delete(api) -> None:
    for method, path in (
        ("get", "/api/v1/offers/99"),
        ("put", "/api/v1/offers/99/state"),
        ("delete", "/api/v1/offers/99/state"),
    ):
        response = getattr(api.client, method)(
            path, **({"json": {"status": "saved"}} if method == "put" else {})
        )
        assert response.status_code == 404
        assert response.headers["content-type"].startswith("application/problem+json")


def test_lone_surrogate_note_is_422(api) -> None:
    _sync_sample(api)
    offer_id = _offer_id(api, "sample-003")

    response = api.client.put(
        f"/api/v1/offers/{offer_id}/state",
        content=b'{"status":"saved","note":"\\ud800"}',
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")
    response.content.decode("utf-8")


def test_invalid_state_and_oversized_id_are_422(api) -> None:
    _sync_sample(api)
    offer_id = _offer_id(api, "sample-003")

    none_status = api.client.put(f"/api/v1/offers/{offer_id}/state", json={"status": "none"})
    unknown = api.client.put(f"/api/v1/offers/{offer_id}/state", json={"status": "later"})
    extra = api.client.put(
        f"/api/v1/offers/{offer_id}/state",
        json={"status": "saved", "extra": True},
    )
    huge = api.client.get(f"/api/v1/offers/{2**63}")

    for response in (none_status, unknown, extra, huge):
        assert response.status_code == 422
        assert response.headers["content-type"].startswith("application/problem+json")


def _sync_sample(api) -> None:
    SyncOffers(
        MockProvider(ROOT_DIR / "data" / "sample_jobs.json"),
        api.repository,
        api.clock,
        ttl_days=30,
    ).run()


def _offer_id(api, external_id: str) -> int:
    for item in api.repository.stored_offers():
        if item.offer.external_id == external_id:
            return item.id
    raise AssertionError(external_id)
