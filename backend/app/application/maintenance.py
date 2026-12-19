from datetime import datetime

from app.application.ports import Clock, OfferRepository, StoredProfile
from app.domain.scoring import SCORING_VERSION, score


def rescore(repository: OfferRepository, profile: StoredProfile, now: datetime) -> int:
    offers = repository.stored_offers()
    scored = [(item.id, score(item.offer, profile.profile)) for item in offers]
    repository.save_scores(profile.id, scored, now)
    return len(scored)


def refresh_outdated_scores(repository: OfferRepository, clock: Clock) -> int:
    stored = repository.active_profile()
    if stored is None:
        return 0
    if not repository.has_outdated_scores(stored.id, SCORING_VERSION):
        return 0
    with repository.transaction():
        return rescore(repository, stored, clock.now())


class RescoreAll:
    def __init__(self, repository: OfferRepository, clock: Clock) -> None:
        self._repository = repository
        self._clock = clock

    def run(self) -> int:
        stored = self._repository.active_profile()
        if stored is None:
            return 0
        with self._repository.transaction():
            return rescore(self._repository, stored, self._clock.now())


class RekeyAll:
    def __init__(self, repository: OfferRepository) -> None:
        self._repository = repository

    def run(self) -> int:
        with self._repository.transaction():
            return self._repository.rekey()
