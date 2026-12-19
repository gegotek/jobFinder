from app.application.ports import OfferStatus
from app.application.sync_offers import SyncOffers
from app.infrastructure.providers.import_file import MockProvider
from app.settings import ROOT_DIR
from tests.builders import make_offer, required
from tests.fakes import FakeProvider


def test_empty_database_returns_an_empty_page(api) -> None:
    response = api.client.get("/api/v1/offers")

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "page": 1, "page_size": 25}


def test_list_item_matches_the_contract_fields(api) -> None:
    _sync_one(
        api,
        make_offer(
            external_id="one",
            title="C++ Technical Lead",
            company="Example Robotics",
            url="https://example.com/jobs/one",
            skills=required("c++", "python"),
            locations=("warszawa",),
        ),
    )
    stored = api.repository.stored_offers()[0]
    score = api.client.get("/api/v1/offers").json()["items"][0]["score"]

    item = api.client.get("/api/v1/offers").json()["items"][0]

    assert item == {
        "id": stored.id,
        "title": "C++ Technical Lead",
        "company": "Example Robotics",
        "url": "https://example.com/jobs/one",
        "source": "sample",
        "seniority": "senior",
        "work_mode": "remote",
        "locations": ["warszawa"],
        "skills": [
            {"name": "c++", "level": "required"},
            {"name": "python", "level": "required"},
        ],
        "salaries": [],
        "published_at": None,
        "score": score,
        "status": None,
        "group_key": stored.group_key,
        "duplicate_count": 0,
        "live": True,
        "duplicates": None,
    }


def test_defaults_are_page_one_size_twenty_five_and_score_descending(api) -> None:
    _sync_sample(api)

    body = api.client.get("/api/v1/offers").json()
    scores = [item["score"] for item in body["items"]]

    assert body["page"] == 1
    assert body["page_size"] == 25
    assert body["total"] == 12
    assert scores == sorted(scores, reverse=True)


def test_each_query_parameter_reaches_the_search(api) -> None:
    _sync_sample(api)

    assert _ids(api, q="senior") >= {"sample-002"}
    skills = api.client.get("/api/v1/offers", params={"skills": "c++"}).json()
    skill_ids = {_external_for(api, item["id"]) for item in skills["items"]}
    assert "sample-001" in skill_ids or "other-7781" in skill_ids
    assert _ids(api, seniority="lead") >= {"sample-001"}
    assert _ids(api, work_mode="onsite") == {"sample-005"}
    assert "sample-004" in _ids(api, location="Warsaw")
    assert "sample-001" in _ids(api, salary_min=30000)
    assert _ids(api, source="sample_other") == {"other-7781", "other-7790"}
    high = api.client.get("/api/v1/offers").json()["items"][0]["score"]
    filtered = api.client.get(f"/api/v1/offers?min_score={high}").json()["items"]
    assert all(item["score"] >= high for item in filtered)
    inactive = api.client.get("/api/v1/offers?include_inactive=true").json()
    assert inactive["total"] == 13
    salary_sorted = api.client.get("/api/v1/offers?sort=salary").json()["items"]
    salary_ids = [_external_for(api, item["id"]) for item in salary_sorted]
    assert salary_ids[-1] in {"sample-005", "sample-010", "sample-012"}
    assert salary_ids.index("sample-009") < salary_ids.index("sample-001")
    employment = api.client.get(
        "/api/v1/offers", params={"salary_min": 30000, "contract": "employment"}
    ).json()
    employment_ids = {_external_for(api, item["id"]) for item in employment["items"]}
    assert "sample-001" not in employment_ids
    assert "sample-008" in employment_ids
    blank_contract = api.client.get("/api/v1/offers", params={"contract": ""})
    assert blank_contract.status_code == 200
    assert blank_contract.json()["total"] == 12
    paged = api.client.get("/api/v1/offers?page=2&page_size=5").json()
    assert paged["page"] == 2
    assert paged["page_size"] == 5
    assert len(paged["items"]) == 5


def test_status_saved_and_none_filters_the_group_state(api) -> None:
    _sync_sample(api)
    saved_id = _offer_id(api, "sample-003")
    with api.repository.transaction():
        api.repository.set_state(saved_id, OfferStatus.SAVED, None, api.clock.now())
        hidden_id = _offer_id(api, "sample-004")
        api.repository.set_state(hidden_id, OfferStatus.HIDDEN, None, api.clock.now())

    body = api.client.get("/api/v1/offers?status=saved,none").json()
    ids = {item["id"] for item in body["items"]}

    assert saved_id in ids
    assert _offer_id(api, "sample-004") not in ids
    assert all(item["status"] in {"saved", None} for item in body["items"])


def test_skills_c_plus_plus_works_when_passed_as_a_query_param(api) -> None:
    _sync_sample(api)

    response = api.client.get("/api/v1/offers", params={"skills": "c++"})

    assert response.status_code == 200
    items = response.json()["items"]
    assert items
    assert all(any(skill["name"] == "c++" for skill in item["skills"]) for item in items)


def test_duplicates_are_null_unless_requested_and_count_stays(api) -> None:
    _sync_sample(api)
    default = _item_by_external(api, "/api/v1/offers", "sample-001")
    included = _item_by_external(api, "/api/v1/offers?include_duplicates=true", "sample-001")

    assert default["duplicates"] is None
    assert default["duplicate_count"] == 1
    assert included["duplicate_count"] == 1
    assert included["duplicates"] == [
        {
            "id": _offer_id(api, "other-7781"),
            "source": "sample_other",
            "url": "https://example.com/other-board/7781",
        }
    ]


def test_blank_status_keeps_hidden_groups_off_the_default_list(api) -> None:
    _sync_sample(api)
    hidden_id = _offer_id(api, "sample-004")
    with api.repository.transaction():
        api.repository.set_state(hidden_id, OfferStatus.HIDDEN, None, api.clock.now())

    default = api.client.get("/api/v1/offers").json()
    blank = api.client.get("/api/v1/offers?status=").json()
    commas = api.client.get("/api/v1/offers?status=,").json()

    assert default["total"] == 11
    assert hidden_id not in {item["id"] for item in default["items"]}
    assert blank["total"] == 11
    assert commas["total"] == 11
    assert hidden_id not in {item["id"] for item in blank["items"]}
    assert hidden_id not in {item["id"] for item in commas["items"]}


def test_published_at_json_ends_with_z(api) -> None:
    _sync_sample(api)
    item = _item_by_external(api, "/api/v1/offers", "sample-001")
    detail = api.client.get(f"/api/v1/offers/{item['id']}").json()

    assert item["published_at"].endswith("Z")
    assert detail["published_at"].endswith("Z")
    assert detail["first_seen_at"].endswith("Z")
    assert detail["last_seen_at"].endswith("Z")


def test_ids_below_sqlite_range_are_422(api) -> None:
    too_small = -(2**63) - 1
    offer = api.client.get(f"/api/v1/offers/{too_small}")
    run = api.client.get(f"/api/v1/sync-runs/{too_small}")
    missing = api.client.get("/api/v1/offers/0")
    negative = api.client.get("/api/v1/offers/-1")

    assert offer.status_code == 422
    assert run.status_code == 422
    assert missing.status_code == 404
    assert negative.status_code == 404


def test_invalid_query_values_are_problem_json_422(api) -> None:
    for query in (
        "seniority=boss",
        "contract=mandate",
        "sort=title",
        "page=0",
        "page_size=101",
        "min_score=101",
        f"salary_min={10**30}",
    ):
        response = api.client.get(f"/api/v1/offers?{query}")
        assert response.status_code == 422, query
        assert response.headers["content-type"].startswith("application/problem+json")
        assert response.json()["status"] == 422


def _sync_sample(api) -> None:
    SyncOffers(
        MockProvider(ROOT_DIR / "data" / "sample_jobs.json"),
        api.repository,
        api.clock,
        ttl_days=30,
    ).run()


def _sync_one(api, offer) -> None:
    SyncOffers(FakeProvider((offer,)), api.repository, api.clock, ttl_days=30).run()


def _ids(api, **params: str) -> set[str]:
    query = "&".join(f"{key}={value}" for key, value in params.items())
    body = api.client.get(f"/api/v1/offers?{query}").json()
    return {item["title"] and _external_for(api, item["id"]) for item in body["items"]}


def _external_for(api, offer_id: int) -> str:
    for item in api.repository.stored_offers():
        if item.id == offer_id:
            return item.offer.external_id
    raise AssertionError(offer_id)


def _offer_id(api, external_id: str) -> int:
    for item in api.repository.stored_offers():
        if item.offer.external_id == external_id:
            return item.id
    raise AssertionError(external_id)


def _item_by_external(api, path: str, external_id: str) -> dict:
    offer_id = _offer_id(api, external_id)
    for item in api.client.get(path).json()["items"]:
        if item["id"] == offer_id:
            return item
    raise AssertionError(external_id)
