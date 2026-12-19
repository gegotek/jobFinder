from dataclasses import dataclass

from app.application.maintenance import rescore
from app.application.ports import Clock, OfferRepository
from app.domain.profile import DEFAULT_PROFILE, Profile, normalized_profile


@dataclass(frozen=True)
class ProfileUpdate:
    profile: Profile
    rescored: int


class GetProfile:
    def __init__(self, repository: OfferRepository) -> None:
        self._repository = repository

    def run(self) -> Profile:
        stored = self._repository.active_profile()
        if stored is None:
            return normalized_profile(DEFAULT_PROFILE)
        return stored.profile


class UpdateProfile:
    def __init__(self, repository: OfferRepository, clock: Clock) -> None:
        self._repository = repository
        self._clock = clock

    def run(self, profile: Profile) -> ProfileUpdate:
        normalized = normalized_profile(profile)
        now = self._clock.now()
        with self._repository.transaction():
            stored = self._repository.save_profile(normalized, now)
            rescored = rescore(self._repository, stored, now)
        return ProfileUpdate(profile=stored.profile, rescored=rescored)
