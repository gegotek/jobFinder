from app.application.ports import Clock, OfferRepository
from app.domain.scoring import score


class RescoreAll:
    def __init__(self, repository: OfferRepository, clock: Clock) -> None:
        self._repository = repository
        self._clock = clock

    def run(self) -> int:
        stored = self._repository.active_profile()
        if stored is None:
            return 0
        offers = self._repository.stored_offers()
        scored = [(item.id, score(item.offer, stored.profile)) for item in offers]
        with self._repository.transaction():
            self._repository.save_scores(stored.id, scored, self._clock.now())
        return len(scored)


class RekeyAll:
    def __init__(self, repository: OfferRepository) -> None:
        self._repository = repository

    def run(self) -> int:
        with self._repository.transaction():
            return self._repository.rekey()
