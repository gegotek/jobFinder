from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request

from app.application.ports import Clock, OfferRepository, ProviderInfo, SyncRun
from app.application.profile import ProfileUpdate
from app.domain.profile import Profile


@dataclass(frozen=True)
class Services:
    open_repository: Callable[[], OfferRepository]
    clock: Clock
    update_profile: Callable[[Profile], ProfileUpdate]
    providers: tuple[ProviderInfo, ...]
    sync: Callable[[str, Mapping[str, str]], SyncRun]


def get_services(request: Request) -> Services:
    services = request.app.state.services
    if not isinstance(services, Services):
        raise RuntimeError("services are not open")
    return services


def get_repository(services: Annotated[Services, Depends(get_services)]) -> OfferRepository:
    return services.open_repository()
