from app.application.check_import import ImportCheck, check_import
from app.application.ports import ImportFileError, RecordFailure
from app.application.sync_offers import SyncOffers
from app.infrastructure.database.engine import create_db_engine
from app.infrastructure.database.migrate import upgrade_head
from app.infrastructure.database.repository import SqlAlchemyOfferRepository
from tests.builders import make_offer
from tests.fakes import NOW, FakeProvider, FixedClock


def test_clean_batch_reports_all_records_and_sorted_sources() -> None:
    provider = FakeProvider(
        (
            make_offer(source="sample", external_id="a"),
            make_offer(source="jjit_mcp", external_id="a"),
            make_offer(source="sample", external_id="b"),
        ),
        snapshot=True,
    )

    assert check_import(provider) == ImportCheck(
        fetched=3, valid=3, snapshot=True, sources=("jjit_mcp", "sample"), errors=()
    )


def test_bad_record_and_duplicate_match_sync_errors_without_losing_valid_count() -> None:
    good = make_offer(source="jjit_mcp", external_id="good")
    bad = make_offer(source="jjit_mcp", external_id="bad")
    other = make_offer(source="jjit_mcp", external_id="other")
    provider = FakeProvider((good, bad, good, other), snapshot=False)
    provider.failures = {("jjit_mcp", "bad"): "broken salary"}
    engine = create_db_engine("sqlite://")
    try:
        upgrade_head(engine)
        sync = SyncOffers(provider, SqlAlchemyOfferRepository(engine), FixedClock(NOW), ttl_days=30)
        run = sync.run()
    finally:
        engine.dispose()

    check = check_import(provider)

    assert (check.fetched, check.valid, check.snapshot) == (4, 2, False)
    assert run.status == "failed"
    expected_errors = (
        RecordFailure("jjit_mcp", "bad", "broken salary"),
        RecordFailure("jjit_mcp", "good", "duplicate offer"),
    )
    assert check.errors == expected_errors
    assert check.errors == run.errors


def test_unreadable_file_reports_a_file_error_and_no_fetched_records() -> None:
    provider = FakeProvider(())
    provider.fetch_error = ImportFileError("import file is not valid JSON")

    assert check_import(provider) == ImportCheck(
        fetched=0,
        valid=0,
        snapshot=False,
        sources=(),
        errors=(RecordFailure(None, None, "import file is not valid JSON"),),
    )
