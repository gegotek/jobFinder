import threading
from collections.abc import Iterator, Mapping
from contextlib import contextmanager

from app.api.dependencies import Services
from app.application.check_import import ImportCheck, check_import
from app.application.maintenance import RekeyAll, RescoreAll, refresh_outdated_scores
from app.application.ports import Clock, JobProvider, ProviderInfo, ProviderOptionsError, SyncRun
from app.application.profile import ProfileUpdate, UpdateProfile
from app.application.sync_offers import SyncOffers
from app.domain.profile import Profile
from app.infrastructure.clock import SystemClock
from app.infrastructure.database.engine import create_db_engine
from app.infrastructure.database.migrate import upgrade_head
from app.infrastructure.database.repository import SqlAlchemyOfferRepository
from app.infrastructure.providers.import_file import JsonProvider, MockProvider, resolve_import_file
from app.settings import Settings

PROVIDERS: tuple[ProviderInfo, ...] = (
    ProviderInfo(name="mock", snapshot=True, options=()),
    ProviderInfo(name="json", snapshot=False, options=("file",)),
)


@contextmanager
def open_services(settings: Settings, clock: Clock) -> Iterator[Services]:
    engine = create_db_engine(settings.db_url)
    upgrade_head(engine)
    repository = SqlAlchemyOfferRepository(engine)
    refresh_outdated_scores(repository, clock)
    write_lock = threading.Lock()

    def update_profile(profile: Profile) -> ProfileUpdate:
        with write_lock:
            return UpdateProfile(SqlAlchemyOfferRepository(engine), clock).run(profile)

    def sync(name: str, options: Mapping[str, str]) -> SyncRun:
        with write_lock:
            provider = build_provider(settings, name, options)
            return SyncOffers(
                provider,
                SqlAlchemyOfferRepository(engine),
                clock,
                settings.offer_ttl_days,
            ).run()

    try:
        yield Services(
            open_repository=lambda: SqlAlchemyOfferRepository(engine),
            clock=clock,
            update_profile=update_profile,
            providers=PROVIDERS,
            sync=sync,
        )
    finally:
        engine.dispose()


def migrate(settings: Settings) -> SqlAlchemyOfferRepository:
    engine = create_db_engine(settings.db_url)
    upgrade_head(engine)
    return SqlAlchemyOfferRepository(engine)


def build_provider(settings: Settings, name: str, options: Mapping[str, str]) -> JobProvider:
    info = next((item for item in PROVIDERS if item.name == name), None)
    if info is None:
        raise ProviderOptionsError(f"unknown provider {name}")
    unknown = set(options) - set(info.options)
    if unknown:
        raise ProviderOptionsError(f"unknown option {sorted(unknown)[0]}")
    missing = set(info.options) - set(options)
    if missing:
        raise ProviderOptionsError(f"missing option {sorted(missing)[0]}")
    if name == "mock":
        return MockProvider(settings.sample_file, settings.rates_to_pln)
    return JsonProvider(
        resolve_import_file(settings.import_dir, options["file"]),
        settings.rates_to_pln,
        file_name=options["file"],
    )


def run_sync(settings: Settings, provider_name: str, file_name: str | None) -> SyncRun:
    options = {} if file_name is None else {"file": file_name}
    provider = build_provider(settings, provider_name, options)
    repository = migrate(settings)
    return SyncOffers(provider, repository, SystemClock(), settings.offer_ttl_days).run()


def run_validate(settings: Settings, file_name: str) -> ImportCheck:
    return check_import(build_provider(settings, "json", {"file": file_name}))


def run_rescore(settings: Settings) -> int:
    repository = migrate(settings)
    return RescoreAll(repository, SystemClock()).run()


def run_rekey(settings: Settings) -> int:
    repository = migrate(settings)
    return RekeyAll(repository).run()
