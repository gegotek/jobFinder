from datetime import UTC, datetime, timedelta, timezone

import pytest
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import insert, inspect
from sqlalchemy.exc import IntegrityError

from app.infrastructure.database.engine import create_db_engine
from app.infrastructure.database.migrate import upgrade_head
from app.infrastructure.database.models import Base, OfferRow, ProfileRow

WARSAW = timezone(timedelta(hours=1))
STORED_AT = datetime(2026, 12, 18, 15, 4, 5, 250000, tzinfo=WARSAW)


@pytest.fixture
def memory_engine():
    engine = create_db_engine("sqlite://")
    yield engine
    engine.dispose()


def test_upgrade_head_creates_the_m2_tables(memory_engine) -> None:
    upgrade_head(memory_engine)

    names = set(inspect(memory_engine).get_table_names())

    assert names - {"alembic_version"} == {
        "offers",
        "profiles",
        "offer_scores",
        "user_offer_state",
        "sync_runs",
    }


def test_migrated_schema_matches_the_models(memory_engine) -> None:
    upgrade_head(memory_engine)

    with memory_engine.connect() as connection:
        context = MigrationContext.configure(connection)
        diff = compare_metadata(context, Base.metadata)

    assert diff == []


def test_source_and_external_id_are_unique(memory_engine) -> None:
    upgrade_head(memory_engine)
    with memory_engine.begin() as connection:
        connection.execute(insert(OfferRow).values(_offer()))

    with pytest.raises(IntegrityError):
        with memory_engine.begin() as connection:
            connection.execute(insert(OfferRow).values(_offer(external_id="1")))


def test_at_most_one_profile_is_active(memory_engine) -> None:
    upgrade_head(memory_engine)
    now = datetime(2026, 12, 18, tzinfo=UTC)
    with memory_engine.begin() as connection:
        connection.execute(
            insert(ProfileRow).values(name="old", is_active=False, criteria={}, updated_at=now)
        )
        connection.execute(
            insert(ProfileRow).values(name="older", is_active=False, criteria={}, updated_at=now)
        )
        connection.execute(
            insert(ProfileRow).values(name="default", is_active=True, criteria={}, updated_at=now)
        )

    with pytest.raises(IntegrityError):
        with memory_engine.begin() as connection:
            connection.execute(
                insert(ProfileRow).values(name="other", is_active=True, criteria={}, updated_at=now)
            )


def test_datetimes_roundtrip_as_utc_with_microseconds(memory_engine) -> None:
    upgrade_head(memory_engine)
    with memory_engine.begin() as connection:
        connection.execute(insert(OfferRow).values(_offer(published_at=STORED_AT)))

    with memory_engine.connect() as connection:
        stored = connection.execute(OfferRow.__table__.select()).one()

    assert stored.published_at == datetime(2026, 12, 18, 14, 4, 5, 250000, tzinfo=UTC)


def _offer(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "source": "sample",
        "external_id": "1",
        "title": "C++ Developer",
        "company": "Acme",
        "company_norm": "acme",
        "title_norm": "c++ developer",
        "search_text": "c++ developer acme",
        "seniority": "senior",
        "work_mode": "remote",
        "locations": [],
        "skills": [],
        "salaries": [],
        "raw": {"external_id": "1"},
        "match_key": "abc",
        "group_key": "abc:senior",
        "is_active": True,
        "first_seen_at": datetime(2026, 12, 18, tzinfo=UTC),
        "last_seen_at": datetime(2026, 12, 18, tzinfo=UTC),
    }
    row.update(overrides)
    return row
