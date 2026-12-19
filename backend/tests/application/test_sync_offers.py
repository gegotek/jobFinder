import json
from dataclasses import replace
from datetime import UTC, timedelta
from decimal import Decimal

import pytest

from app.application.ports import ImportFileError, RawOffer
from app.application.sync_offers import SyncOffers
from app.domain.lifecycle import is_live
from app.domain.offer import Seniority
from app.infrastructure.database.engine import create_db_engine
from app.infrastructure.database.migrate import upgrade_head
from app.infrastructure.database.repository import SqlAlchemyOfferRepository
from app.infrastructure.providers.import_file import JsonProvider, MockProvider
from app.settings import ROOT_DIR
from tests.builders import make_offer, make_salary, required
from tests.fakes import NOW, FakeProvider, FixedClock
from tests.rows import latest_run


@pytest.fixture
def repository():
    engine = create_db_engine("sqlite://")
    upgrade_head(engine)
    yield SqlAlchemyOfferRepository(engine)
    engine.dispose()


def test_importing_the_same_offers_twice_creates_them_once(repository) -> None:
    originals = (
        make_offer(
            external_id="rich",
            url="https://example.com/jobs/rich?utm=1",
            company="Acme",
            skills=required("c++"),
            salaries=(make_salary(original_currency="EUR", rate_to_pln=Decimal("4.30")),),
            published_at=NOW,
            source_expires_at=NOW,
            locations=("warszawa",),
            description="Fictional",
            raw={"external_id": "rich"},
        ),
        make_offer(
            external_id="plain",
            source="sample_other",
            company="Other",
            raw={"external_id": "plain"},
        ),
    )
    sync = SyncOffers(FakeProvider(originals), repository, FixedClock(NOW), ttl_days=30)

    first = sync.run()
    second = sync.run()

    assert first.status == "succeeded"
    assert first.created == 2
    assert first.fetched == 2
    assert first.sources == ("sample", "sample_other")
    assert second.created == 0
    assert second.unchanged == 2
    assert second.updated == 0
    assert second.deactivated == 0
    assert {item.offer.external_id: item.offer for item in repository.stored_offers()} == {
        offer.external_id: offer for offer in originals
    }


def test_a_changed_query_string_stays_unchanged_and_a_new_expiry_is_an_update(repository) -> None:
    offer = make_offer(url="https://example.com/jobs/1?utm=1", raw={"id": "1"})
    provider = FakeProvider((offer,))
    sync = SyncOffers(provider, repository, FixedClock(NOW), ttl_days=30)
    sync.run()

    provider.offers = (replace(offer, url="https://example.com/jobs/1?utm=2"),)
    query_change = sync.run()
    provider.offers = (replace(provider.offers[0], source_expires_at=datetime_later()),)
    expiry_change = sync.run()

    stored = repository.stored_offers()[0].offer
    assert query_change.unchanged == 1
    assert query_change.updated == 0
    assert stored.url == "https://example.com/jobs/1?utm=2"
    assert expiry_change.updated == 1
    assert stored.source_expires_at == datetime_later()


def test_a_title_change_regroups_the_key_that_was_left_behind(repository) -> None:
    plain = make_offer(
        external_id="plain",
        title="C++ Developer",
        seniority=Seniority.UNKNOWN,
        company="Acme",
        raw={"id": "plain"},
    )
    senior = make_offer(
        external_id="senior",
        title="Senior C++ Developer",
        seniority=Seniority.SENIOR,
        company="Acme",
        raw={"id": "senior"},
    )
    provider = FakeProvider((plain, senior), snapshot=False)
    sync = SyncOffers(provider, repository, FixedClock(NOW), ttl_days=30)
    sync.run()
    before = _groups(repository)
    assert before["plain"] == before["senior"]

    provider.offers = (replace(senior, title="Senior Java Developer"),)
    sync.run()
    after = _groups(repository)

    assert after["plain"].endswith(":unknown")
    assert after["plain"] != after["senior"]


def test_a_second_known_seniority_splits_unknown_offers_out(repository) -> None:
    plain = make_offer(
        external_id="plain",
        title="C++ Developer",
        seniority=Seniority.UNKNOWN,
        company="Acme",
        raw={"id": "plain"},
    )
    senior = make_offer(
        external_id="senior",
        title="Senior C++ Developer",
        seniority=Seniority.SENIOR,
        company="Acme",
        raw={"id": "senior"},
    )
    provider = FakeProvider((plain, senior))
    sync = SyncOffers(provider, repository, FixedClock(NOW), ttl_days=30)
    sync.run()
    assert _groups(repository)["plain"] == _groups(repository)["senior"]

    junior = make_offer(
        external_id="junior",
        title="C++ Developer",
        seniority=Seniority.JUNIOR,
        company="Acme",
        raw={"id": "junior"},
    )
    provider.offers = (plain, senior, junior)
    sync.run()
    groups = _groups(repository)

    assert groups["plain"].endswith(":unknown")
    assert groups["senior"].endswith(":senior")
    assert groups["junior"].endswith(":junior")


def test_sample_cross_source_pairs_share_a_group(repository) -> None:
    sync = SyncOffers(
        MockProvider(ROOT_DIR / "data" / "sample_jobs.json"),
        repository,
        FixedClock(NOW),
        ttl_days=30,
    )
    sync.run()
    groups = _groups(repository)

    assert groups["sample-001"] == groups["other-7781"]
    assert groups["sample-002"] == groups["other-7790"]
    assert groups["sample-001"] != groups["sample-002"]


def test_snapshot_deactivates_only_missing_offers_of_sources_in_the_run(repository) -> None:
    sample = make_offer(external_id="sample-a", source="sample", raw={"id": "sample-a"})
    other = make_offer(external_id="other-a", source="sample_other", raw={"id": "other-a"})
    provider = FakeProvider((sample, other), snapshot=True)
    sync = SyncOffers(provider, repository, FixedClock(NOW), ttl_days=30)
    sync.run()

    replacement = make_offer(external_id="sample-b", source="sample", raw={"id": "sample-b"})
    provider.offers = (replacement,)
    second = sync.run()
    active = {item.offer.external_id: item.is_active for item in repository.stored_offers()}

    assert second.deactivated == 1
    assert active == {"sample-a": False, "sample-b": True, "other-a": True}

    provider.offers = (sample,)
    sync.run()
    restored = {item.offer.external_id: item.is_active for item in repository.stored_offers()}
    assert restored["sample-a"] is True
    assert restored["sample-b"] is False


def test_partial_import_keeps_missing_offers_and_expires_them_by_ttl(repository) -> None:
    clock = FixedClock(NOW)
    offer = make_offer(external_id="a", raw={"id": "a"})
    provider = FakeProvider((offer,), snapshot=False)
    sync = SyncOffers(provider, repository, clock, ttl_days=30)
    sync.run()
    provider.offers = ()
    second = sync.run()
    stored = repository.stored_offers()[0]

    assert second.deactivated == 0
    assert stored.is_active is True
    assert stored.expires_at == NOW + timedelta(days=30)
    clock.advance(timedelta(days=30))
    assert is_live(stored.is_active, stored.expires_at, clock.now()) is False


def test_an_earlier_source_expiry_beats_the_ttl(repository) -> None:
    sooner = NOW + timedelta(days=5)
    later = NOW + timedelta(days=90)
    soon = make_offer(external_id="soon", source_expires_at=sooner, raw={"id": "soon"})
    far = make_offer(external_id="far", source_expires_at=later, raw={"id": "far"})
    sync = SyncOffers(
        FakeProvider((soon, far), snapshot=False),
        repository,
        FixedClock(NOW),
        ttl_days=30,
    )

    sync.run()
    expires = {item.offer.external_id: item.expires_at for item in repository.stored_offers()}

    assert expires["soon"] == sooner
    assert expires["far"] == NOW + timedelta(days=30)


def test_an_unreadable_record_deactivates_nothing_and_a_duplicate_is_an_error(repository) -> None:
    kept = make_offer(external_id="kept", title="First", raw={"id": "kept"})
    provider = FakeProvider((kept,), snapshot=True)
    sync = SyncOffers(provider, repository, FixedClock(NOW), ttl_days=30)
    sync.run()

    provider.prefix = (RawOffer(None, None, "not-an-offer"),)
    provider.offers = ()
    blocked = sync.run()
    assert blocked.deactivated == 0
    assert repository.stored_offers()[0].is_active is True

    provider.prefix = ()
    duplicate = replace(kept, title="Second", raw={"id": "second"})
    provider.offers = (kept, duplicate)
    repeated = sync.run()
    stored = repository.stored_offers()[0]

    assert repeated.created == 0
    assert repeated.errors[0].external_id == "kept"
    assert stored.offer.title == "First"
    assert stored.is_active is True


def test_one_bad_record_fails_the_run_and_stores_nothing(repository) -> None:
    good = make_offer(external_id="good", source="jjit_mcp", raw={"id": "good"})
    bad = make_offer(external_id="bad", source="sample", raw={"id": "bad"})
    also = make_offer(external_id="also", source="sample", raw={"id": "also"})
    provider = FakeProvider((good, bad, also))
    provider.failures = {("sample", "bad"): "broken salary", ("sample", "also"): "bad title"}
    sync = SyncOffers(provider, repository, FixedClock(NOW), ttl_days=30)

    result = sync.run()

    assert result.status == "failed"
    assert result.fetched == 3
    assert result.created == 0
    assert {(error.source, error.external_id) for error in result.errors} == {
        ("sample", "bad"),
        ("sample", "also"),
    }
    assert repository.stored_offers() == ()

    provider.failures = {}
    repaired = sync.run()
    assert repaired.status == "succeeded"
    assert repaired.created == 3


def test_a_bad_record_leaves_stored_offers_unchanged(repository) -> None:
    kept = make_offer(external_id="kept", raw={"id": "kept"})
    gone = make_offer(external_id="gone", raw={"id": "gone"})
    provider = FakeProvider((kept, gone), snapshot=True)
    sync = SyncOffers(provider, repository, FixedClock(NOW), ttl_days=30)
    sync.run()

    provider.offers = (kept,)
    provider.failures = {("sample", "kept"): "broken salary"}
    result = sync.run()
    active = {item.offer.external_id: item.is_active for item in repository.stored_offers()}

    assert result.status == "failed"
    assert active == {"kept": True, "gone": True}


def test_one_file_stores_each_source_and_lists_both(repository) -> None:
    offers = (
        make_offer(source="jjit_mcp", external_id="1", company="Acme", raw={"id": "1"}),
        make_offer(source="sample", external_id="1", company="Other", raw={"id": "2"}),
    )

    result = SyncOffers(FakeProvider(offers), repository, FixedClock(NOW), ttl_days=30).run()

    assert result.sources == ("jjit_mcp", "sample")
    assert {item.offer.source for item in repository.stored_offers()} == {"jjit_mcp", "sample"}


def test_a_record_without_an_id_names_its_position_and_reason(repository, tmp_path) -> None:
    path = tmp_path / "jobs.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": "1",
                "source": "sample",
                "offers": [
                    {"external_id": "a", "title": "Dev", "company": "Acme"},
                    "not-an-object",
                ],
            }
        ),
        encoding="utf-8",
    )

    run = SyncOffers(JsonProvider(path), repository, FixedClock(NOW), ttl_days=30).run()

    assert run.status == "failed"
    assert run.errors[0].error == "record 2: offer must be an object"


def test_a_bad_file_fails_the_run_and_stores_nothing(repository) -> None:
    provider = FakeProvider((make_offer(raw={"id": "a"}),))
    provider.fetch_error = ImportFileError("import file is not valid JSON")
    sync = SyncOffers(provider, repository, FixedClock(NOW), ttl_days=30)

    result = sync.run()

    assert result.status == "failed"
    assert repository.stored_offers() == ()
    assert latest_run(repository).status == "failed"


def test_an_unexpected_error_rolls_the_offers_back(repository) -> None:
    class FailingRepository(SqlAlchemyOfferRepository):
        def upsert(self, offer, seen_at, expires_at):  # type: ignore[no-untyped-def]
            if offer.external_id == "second":
                raise RuntimeError("disk failed")
            return super().upsert(offer, seen_at, expires_at)

    failing = FailingRepository(repository._engine)
    provider = FakeProvider(
        (
            make_offer(external_id="first", raw={"id": "first"}),
            make_offer(external_id="second", raw={"id": "second"}),
        )
    )
    sync = SyncOffers(provider, failing, FixedClock(NOW), ttl_days=30)

    with pytest.raises(RuntimeError, match="disk failed"):
        sync.run()

    assert failing.stored_offers() == ()
    assert latest_run(failing).status == "failed"
    assert "disk failed" in str(latest_run(failing).errors[0]["error"])


def _groups(repository: SqlAlchemyOfferRepository) -> dict[str, str]:
    return {item.offer.external_id: item.group_key for item in repository.stored_offers()}


def datetime_later():
    return NOW.replace(year=NOW.year + 1, tzinfo=UTC)
