from dataclasses import replace

import pytest

from app.application.maintenance import RekeyAll, RescoreAll
from app.application.sync_offers import SyncOffers
from app.domain.profile import DEFAULT_PROFILE, normalized_profile
from app.domain.scoring import SCORING_VERSION
from app.infrastructure.database.engine import create_db_engine
from app.infrastructure.database.migrate import upgrade_head
from app.infrastructure.database.repository import SqlAlchemyOfferRepository
from app.infrastructure.providers.import_file import MockProvider
from app.settings import ROOT_DIR
from tests.builders import make_offer
from tests.fakes import NOW, FakeProvider, FixedClock
from tests.rows import break_keys, stored_scores


@pytest.fixture
def repository():
    engine = create_db_engine("sqlite://")
    upgrade_head(engine)
    yield SqlAlchemyOfferRepository(engine)
    engine.dispose()


def test_sync_creates_the_default_profile_once_and_stores_scores(repository) -> None:
    sync = SyncOffers(
        MockProvider(ROOT_DIR / "data" / "sample_jobs.json"),
        repository,
        FixedClock(NOW),
        ttl_days=30,
    )

    sync.run()
    created = repository.active_profile()
    assert created is not None
    assert created.profile == normalized_profile(DEFAULT_PROFILE)
    totals = _totals(repository)
    criteria = ("technology", "role_seniority", "salary", "work_mode", "location")
    assert totals["sample-001"] == (100, SCORING_VERSION, criteria)
    assert totals["sample-006"][0] == 0

    sync.run()
    again = repository.active_profile()
    assert again is not None
    assert again.id == created.id
    assert again.profile == created.profile


def test_sync_does_not_replace_an_existing_profile(repository) -> None:
    custom = replace(normalized_profile(DEFAULT_PROFILE), min_salary_pln_month=10000)
    with repository.transaction():
        repository.save_profile(custom, NOW)

    sync = SyncOffers(
        FakeProvider((make_offer(raw={"id": "1"}),)),
        repository,
        FixedClock(NOW),
        ttl_days=30,
    )
    sync.run()

    stored = repository.active_profile()
    assert stored is not None
    assert stored.profile.min_salary_pln_month == 10000


def test_rescore_uses_the_changed_profile(repository) -> None:
    sync = SyncOffers(
        MockProvider(ROOT_DIR / "data" / "sample_jobs.json"),
        repository,
        FixedClock(NOW),
        ttl_days=30,
    )
    sync.run()
    assert _totals(repository)["sample-006"][0] == 0
    current = repository.active_profile()
    assert current is not None
    with repository.transaction():
        repository.save_profile(replace(current.profile, excluded_keywords=()), NOW)

    count = RescoreAll(repository, FixedClock(NOW)).run()

    assert count == 15
    assert _totals(repository)["sample-006"][0] != 0
    assert _totals(repository)["sample-001"][0] == 100


def test_rekey_repairs_broken_keys_and_groups(repository) -> None:
    offers = (
        make_offer(
            external_id="plain",
            title="C++ Developer",
            company="Acme",
            raw={"id": "plain"},
        ),
        make_offer(
            external_id="senior",
            title="Senior C++ Developer",
            company="Acme",
            raw={"id": "senior"},
        ),
    )
    SyncOffers(FakeProvider(offers), repository, FixedClock(NOW), ttl_days=30).run()
    before = {
        item.offer.external_id: (item.match_key, item.group_key)
        for item in repository.stored_offers()
    }
    for item in repository.stored_offers():
        break_keys(repository, item.id, "broken", "broken:unknown")

    assert RekeyAll(repository).run() == 2

    after = {
        item.offer.external_id: (item.match_key, item.group_key)
        for item in repository.stored_offers()
    }
    assert after == before
    assert after["plain"][1] == after["senior"][1]


def _totals(repository: SqlAlchemyOfferRepository) -> dict[str, tuple[int, str, tuple[str, ...]]]:
    names = {item.id: item.offer.external_id for item in repository.stored_offers()}
    return {names[offer_id]: value for offer_id, value in stored_scores(repository).items()}
