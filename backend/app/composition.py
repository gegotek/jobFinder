from app.application.maintenance import RekeyAll, RescoreAll
from app.application.ports import JobProvider, SyncRun
from app.application.sync_offers import SyncOffers
from app.infrastructure.clock import SystemClock
from app.infrastructure.database.engine import create_db_engine
from app.infrastructure.database.migrate import upgrade_head
from app.infrastructure.database.repository import SqlAlchemyOfferRepository
from app.infrastructure.providers.import_file import JsonProvider, MockProvider, resolve_import_file
from app.settings import Settings


def migrate(settings: Settings) -> SqlAlchemyOfferRepository:
    engine = create_db_engine(settings.db_url)
    upgrade_head(engine)
    return SqlAlchemyOfferRepository(engine)


def run_sync(settings: Settings, provider_name: str, file_name: str | None) -> SyncRun:
    rates = settings.rates_to_pln
    provider: JobProvider
    if provider_name == "mock":
        provider = MockProvider(settings.sample_file, rates)
    elif provider_name == "json":
        if file_name is None:
            raise ValueError("json provider requires a file")
        provider = JsonProvider(resolve_import_file(settings.import_dir, file_name), rates)
    else:
        raise ValueError(f"unknown provider {provider_name}")
    repository = migrate(settings)
    return SyncOffers(provider, repository, SystemClock(), settings.offer_ttl_days).run()


def run_rescore(settings: Settings) -> int:
    repository = migrate(settings)
    return RescoreAll(repository, SystemClock()).run()


def run_rekey(settings: Settings) -> int:
    repository = migrate(settings)
    return RekeyAll(repository).run()
