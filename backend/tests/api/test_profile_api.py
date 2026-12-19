from app.application.sync_offers import SyncOffers
from app.infrastructure.providers.import_file import MockProvider
from app.settings import ROOT_DIR
from tests.rows import stored_scores

PROFILE = {
    "required_skills": ["c++", "python"],
    "nice_skills": ["cmake", "linux", "docker"],
    "avoid_skills": ["php"],
    "target_roles": ["tech lead", "technical lead", "architect", "software engineer"],
    "seniority": ["senior", "lead", "principal"],
    "min_salary_pln_month": 25000,
    "preferred_contract": "b2b",
    "remote_ok": True,
    "locations": ["warszawa"],
    "excluded_companies": [],
    "excluded_keywords": ["embedded automotive"],
    "weights": {
        "technology": 35,
        "role_seniority": 25,
        "salary": 20,
        "work_mode": 15,
        "location": 5,
    },
}


def test_get_profile_on_empty_database_returns_default_and_stores_none(api) -> None:
    response = api.client.get("/api/v1/profile")

    assert response.status_code == 200
    assert response.json()["required_skills"] == ["c++", "python"]
    assert response.json()["preferred_contract"] == "b2b"
    assert api.repository.active_profile() is None


def test_put_before_the_first_sync_is_kept(api) -> None:
    body = {**PROFILE, "min_salary_pln_month": 10000}
    put = api.client.put("/api/v1/profile", json=body)
    SyncOffers(
        MockProvider(ROOT_DIR / "data" / "sample_jobs.json"),
        api.repository,
        api.clock,
        ttl_days=30,
    ).run()

    stored = api.repository.active_profile()
    assert put.status_code == 200
    assert stored is not None
    assert stored.profile.min_salary_pln_month == 10000


def test_put_rescores_and_returns_rescored_count(api) -> None:
    SyncOffers(
        MockProvider(ROOT_DIR / "data" / "sample_jobs.json"),
        api.repository,
        api.clock,
        ttl_days=30,
    ).run()
    before = stored_scores(api.repository)[_offer_id(api, "sample-006")][0]
    body = {**PROFILE, "excluded_keywords": []}

    response = api.client.put("/api/v1/profile", json=body)

    assert response.status_code == 200
    assert response.json()["rescored"] == 15
    assert response.json()["profile"]["excluded_keywords"] == []
    assert stored_scores(api.repository)[_offer_id(api, "sample-006")][0] != before


def test_put_normalizes_skill_aliases(api) -> None:
    body = {**PROFILE, "required_skills": ["cpp", "C++"]}

    response = api.client.put("/api/v1/profile", json=body)

    assert response.json()["profile"]["required_skills"] == ["c++"]


def test_search_contract_follows_the_new_preferred_contract(api) -> None:
    SyncOffers(
        MockProvider(ROOT_DIR / "data" / "sample_jobs.json"),
        api.repository,
        api.clock,
        ttl_days=30,
    ).run()
    api.client.put("/api/v1/profile", json={**PROFILE, "preferred_contract": "employment"})

    employment = api.client.get("/api/v1/offers?salary_min=30000").json()
    ids = {_external(api, item["id"]) for item in employment["items"]}

    assert "sample-001" not in ids
    assert "sample-008" in ids


def test_lone_surrogate_profile_skill_is_422(api) -> None:
    response = api.client.put(
        "/api/v1/profile",
        content=(
            b'{"required_skills":["\\ud800"],"nice_skills":[],"avoid_skills":[],'
            b'"target_roles":[],"seniority":["senior"],"min_salary_pln_month":25000,'
            b'"preferred_contract":"b2b","remote_ok":true,"locations":[],'
            b'"excluded_companies":[],"excluded_keywords":[],'
            b'"weights":{"technology":35,"role_seniority":25,"salary":20,'
            b'"work_mode":15,"location":5}}'
        ),
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 422
    response.content.decode("utf-8")
    assert api.repository.active_profile() is None


def test_invalid_profile_bodies_are_422_and_store_nothing(api) -> None:
    cases = [
        {**PROFILE, "weights": {**PROFILE["weights"], "location": 4}},
        {**PROFILE, "weights": {**PROFILE["weights"], "technology": -1, "location": 41}},
        {**PROFILE, "preferred_contract": "mandate"},
        {key: value for key, value in PROFILE.items() if key != "remote_ok"},
        {**PROFILE, "extra": True},
    ]
    for body in cases:
        response = api.client.put("/api/v1/profile", json=body)
        assert response.status_code == 422, body
        assert response.headers["content-type"].startswith("application/problem+json")
        assert api.repository.active_profile() is None


def _offer_id(api, external_id: str) -> int:
    for item in api.repository.stored_offers():
        if item.offer.external_id == external_id:
            return item.id
    raise AssertionError(external_id)


def _external(api, offer_id: int) -> str:
    for item in api.repository.stored_offers():
        if item.id == offer_id:
            return item.offer.external_id
    raise AssertionError(offer_id)
