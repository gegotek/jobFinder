from dataclasses import replace

import pytest

from app.application.profile import GetProfile, UpdateProfile
from app.application.sync_offers import SyncOffers
from app.domain.profile import DEFAULT_PROFILE, normalized_profile
from app.infrastructure.database.engine import create_db_engine
from app.infrastructure.database.migrate import upgrade_head
from app.infrastructure.database.repository import SqlAlchemyOfferRepository
from tests.builders import make_offer, required
from tests.fakes import NOW, FakeProvider, FixedClock
from tests.rows import stored_scores


@pytest.fixture
def repository():
    engine = create_db_engine("sqlite://")
    upgrade_head(engine)
    yield SqlAlchemyOfferRepository(engine)
    engine.dispose()


def test_get_profile_on_an_empty_database_returns_the_default_and_stores_none(repository) -> None:
    profile = GetProfile(repository).run()

    assert profile == normalized_profile(DEFAULT_PROFILE)
    assert repository.active_profile() is None


def test_update_profile_saves_normalizes_and_rescores(repository) -> None:
    SyncOffers(
        FakeProvider((make_offer(skills=required("c++"), raw={"id": "1"}),)),
        repository,
        FixedClock(NOW),
        ttl_days=30,
    ).run()
    before = stored_scores(repository)[1][0]
    changed = replace(
        normalized_profile(DEFAULT_PROFILE),
        required_skills=("cpp", "C++"),
        avoid_skills=("c++",),
    )

    result = UpdateProfile(repository, FixedClock(NOW)).run(changed)

    stored = repository.active_profile()
    assert stored is not None
    assert result.profile.required_skills == ("c++",)
    assert stored.profile.required_skills == ("c++",)
    assert result.rescored == 1
    after = stored_scores(repository)[1][0]
    assert after != before
    assert after < before


def test_failed_score_save_keeps_the_old_profile_and_scores(repository) -> None:
    SyncOffers(
        FakeProvider((make_offer(raw={"id": "1"}),)),
        repository,
        FixedClock(NOW),
        ttl_days=30,
    ).run()
    original = repository.active_profile()
    scores = stored_scores(repository)

    class Failing(SqlAlchemyOfferRepository):
        def save_scores(self, profile_id, scored, computed_at):  # type: ignore[no-untyped-def]
            raise RuntimeError("disk failed")

    failing = Failing(repository._engine)
    changed = replace(normalized_profile(DEFAULT_PROFILE), min_salary_pln_month=10000)

    with pytest.raises(RuntimeError, match="disk failed"):
        UpdateProfile(failing, FixedClock(NOW)).run(changed)

    assert repository.active_profile() == original
    assert stored_scores(repository) == scores
