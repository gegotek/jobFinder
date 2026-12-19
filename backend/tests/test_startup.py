from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.sync_offers import SyncOffers
from app.infrastructure.database.engine import create_db_engine
from app.infrastructure.database.migrate import upgrade_head
from app.infrastructure.database.models import OfferScoreRow
from app.infrastructure.database.repository import SqlAlchemyOfferRepository
from app.infrastructure.providers.import_file import MockProvider
from app.main import create_app
from app.settings import ROOT_DIR, Settings
from tests.fakes import NOW, FixedClock


def test_startup_recomputes_outdated_and_missing_scores(tmp_path: Path) -> None:
    db_path = tmp_path / "jobs.db"
    settings = Settings(db_url=f"sqlite:///{db_path}")
    engine = create_db_engine(settings.db_url)
    upgrade_head(engine)
    repository = SqlAlchemyOfferRepository(engine)
    SyncOffers(
        MockProvider(ROOT_DIR / "data" / "sample_jobs.json"),
        repository,
        FixedClock(NOW),
        ttl_days=30,
    ).run()
    with Session(engine) as session, session.begin():
        rows = list(session.scalars(select(OfferScoreRow).order_by(OfferScoreRow.offer_id)))
        rows[0].scoring_version = "0"
        session.delete(rows[1])
    engine.dispose()

    app = create_app(settings, FixedClock(NOW))
    with TestClient(app, base_url="http://localhost"):
        pass

    engine = create_db_engine(settings.db_url)
    with Session(engine) as session:
        versions = {
            row.offer_id: row.scoring_version for row in session.scalars(select(OfferScoreRow))
        }
        computed = {row.offer_id: row.computed_at for row in session.scalars(select(OfferScoreRow))}
    engine.dispose()

    assert set(versions.values()) == {"1"}
    assert len(versions) == 15

    app = create_app(settings, FixedClock(NOW))
    with TestClient(app, base_url="http://localhost"):
        pass

    engine = create_db_engine(settings.db_url)
    with Session(engine) as session:
        again = {row.offer_id: row.computed_at for row in session.scalars(select(OfferScoreRow))}
    engine.dispose()
    assert again == computed


def test_openapi_does_not_create_the_database_file(tmp_path: Path) -> None:
    db_path = tmp_path / "missing.db"
    create_app(Settings(db_url=f"sqlite:///{db_path}")).openapi()

    assert not db_path.exists()
