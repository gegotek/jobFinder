from app.application.ports import (
    DEFAULT_STATUSES,
    Clock,
    GroupView,
    OfferQuery,
    OfferRepository,
    Page,
    SearchCriteria,
)
from app.domain.normalization import fold_text, normalize_city, normalize_skill_name


class SearchOffers:
    def __init__(self, repository: OfferRepository, clock: Clock) -> None:
        self._repository = repository
        self._clock = clock

    def run(self, query: OfferQuery) -> Page[GroupView]:
        stored = self._repository.active_profile()
        if stored is None:
            return Page(items=(), total=0, page=query.page, page_size=query.page_size)
        criteria = SearchCriteria(
            words=_words(query.q),
            skills=_skills(query.skills),
            seniority=query.seniority,
            work_mode=query.work_mode,
            location=_location(query.location),
            contract=query.contract or stored.profile.preferred_contract,
            salary_min=query.salary_min,
            sources=tuple(source for source in query.sources if source.strip()),
            min_score=query.min_score,
            statuses=(
                DEFAULT_STATUSES
                if query.statuses is None or query.statuses == ()
                else frozenset(query.statuses)
            ),
            include_inactive=query.include_inactive,
            sort=query.sort,
            page=query.page,
            page_size=query.page_size,
        )
        return self._repository.search(criteria, stored.id, self._clock.now())


def _words(q: str | None) -> tuple[str, ...]:
    if q is None:
        return ()
    return tuple(fold_text(q).split())


def _skills(skills: tuple[str, ...]) -> tuple[str, ...]:
    names: list[str] = []
    for skill in skills:
        name = normalize_skill_name(skill)
        if name:
            names.append(name)
    return tuple(names)


def _location(location: str | None) -> str | None:
    if location is None:
        return None
    name = normalize_city(location)
    return name or None
