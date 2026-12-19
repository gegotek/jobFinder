from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.database.repository import SqlAlchemyOfferRepository
from app.main import create_app
from app.settings import ROOT_DIR, Settings
from tests.fakes import NOW, FixedClock


@dataclass
class Api:
    client: TestClient
    clock: FixedClock
    repository: SqlAlchemyOfferRepository
    import_dir: Path


@pytest.fixture
def api(tmp_path: Path) -> Iterator[Api]:
    clock = FixedClock(NOW)
    imports = tmp_path / "imports"
    imports.mkdir()
    settings = Settings(
        db_url="sqlite://",
        import_dir=imports,
        sample_file=ROOT_DIR / "data" / "sample_jobs.json",
    )
    app = create_app(settings, clock)
    with TestClient(app, base_url="http://localhost") as client:
        repository = app.state.services.open_repository()
        yield Api(client=client, clock=clock, repository=repository, import_dir=imports)
