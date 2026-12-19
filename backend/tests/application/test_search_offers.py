from dataclasses import replace
from datetime import timedelta

import pytest

from app.application.offers import SearchOffers
from app.application.ports import OfferQuery, OfferSort, OfferStatus
from app.application.sync_offers import SyncOffers
from app.domain.offer import ContractType, Seniority, WorkMode
from app.infrastructure.database.engine import create_db_engine
from app.infrastructure.database.migrate import upgrade_head
from app.infrastructure.database.repository import SqlAlchemyOfferRepository
from app.infrastructure.providers.import_file import MockProvider
from app.settings import ROOT_DIR
from tests.builders import make_offer, make_salary, required
from tests.fakes import NOW, FakeProvider, FixedClock
from tests.rows import stored_scores


@pytest.fixture
def repository():
    engine = create_db_engine("sqlite://")
    upgrade_head(engine)
    yield SqlAlchemyOfferRepository(engine)
    engine.dispose()


def test_sample_file_lists_live_groups_and_inactive_when_asked(repository) -> None:
    _sync_sample(repository)

    live = _search(repository)
    inactive = _search(repository, include_inactive=True)

    assert live.total == 12
    assert len(live.items) == 12
    assert inactive.total == 13
    assert {item.offer.external_id for item in inactive.items} >= {"sample-013"}
    assert all(item.live for item in live.items)


def test_a_live_row_represents_the_group_even_when_a_dead_row_scores_higher(repository) -> None:
    live, dead = _pair(
        live_changes={"skills": required("java"), "salaries": ()},
        dead_changes={"skills": required("c++", "python"), "salaries": (make_salary(),)},
    )
    _sync(repository, live, dead)
    _deactivate(repository, live)
    scores = _scores_by_external_id(repository)

    page = _search(repository)

    assert scores[_id(repository, "dead")][0] > scores[_id(repository, "live")][0]
    assert page.total == 1
    assert page.items[0].offer.external_id == "live"
    assert page.items[0].score == scores[_id(repository, "live")][0]
    assert page.items[0].live is True
    assert [dup.id for dup in page.items[0].duplicates] == [_id(repository, "dead")]


def test_only_dead_rows_use_the_highest_score_when_inactive_groups_are_included(
    repository,
) -> None:
    low, high = _pair(
        live_changes={"external_id": "low", "skills": required("java"), "salaries": ()},
        dead_changes={
            "external_id": "high",
            "skills": required("c++", "python"),
            "salaries": (make_salary(),),
        },
    )
    keeper = make_offer(external_id="keeper", title="Keeper Role", company="Keep Co")
    _sync(repository, low, high)
    SyncOffers(FakeProvider((keeper,)), repository, FixedClock(NOW), ttl_days=30).run()
    scores = _scores_by_external_id(repository)

    hidden = _search(repository)
    shown = _search(repository, include_inactive=True, q="engineer")

    assert {item.offer.external_id for item in hidden.items} == {"keeper"}
    assert shown.total == 1
    assert shown.items[0].offer.external_id == "high"
    assert shown.items[0].score == scores[_id(repository, "high")][0]
    assert shown.items[0].live is False


def test_group_stays_listed_when_the_representative_goes_inactive(repository) -> None:
    first, second = _pair(
        live_changes={"external_id": "first", "skills": required("c++", "python")},
        dead_changes={"external_id": "second", "skills": required("c++")},
    )
    _sync(repository, first, second)
    before = _search(repository)
    assert before.items[0].offer.external_id == "first"

    _deactivate(repository, second)

    after = _search(repository)
    assert after.total == 1
    assert after.items[0].offer.external_id == "second"
    assert after.items[0].live is True


def test_source_filter_represents_the_group_with_that_source_row(repository) -> None:
    _sync_sample(repository)

    page = _search(repository, sources=("sample_other",))

    assert page.total == 2
    by_source = {item.offer.external_id: item for item in page.items}
    assert set(by_source) == {"other-7781", "other-7790"}
    duplicate_ids = {dup.id for item in page.items for dup in item.duplicates}
    assert _id(repository, "sample-001") in duplicate_ids
    assert _id(repository, "sample-002") in duplicate_ids


def test_equal_score_prefers_latest_seen_then_lowest_id(repository) -> None:
    older = make_offer(external_id="older", title="C++ Engineer", company="Acme")
    newer = make_offer(external_id="newer", title="Engineer C++", company="Acme")
    clock = FixedClock(NOW)
    SyncOffers(FakeProvider((older, newer), snapshot=False), repository, clock, 30).run()
    clock.advance(timedelta(hours=1))
    SyncOffers(FakeProvider((newer,), snapshot=False), repository, clock, 30).run()

    latest = _search(repository)
    assert latest.items[0].offer.external_id == "newer"

    same_time_a = make_offer(external_id="a", title="Python Engineer", company="Beta")
    same_time_b = make_offer(external_id="b", title="Engineer Python", company="Beta")
    SyncOffers(FakeProvider((same_time_a, same_time_b)), repository, FixedClock(NOW), 30).run()
    tied = _search(repository, q="python engineer")
    ids = [_id(repository, "a"), _id(repository, "b")]
    assert tied.items[0].id == min(ids)


def test_status_filter_uses_state_set_on_a_non_representative_row(repository) -> None:
    first, second = _pair(
        live_changes={"external_id": "first", "skills": required("c++", "python")},
        dead_changes={"external_id": "second", "skills": required("c++")},
    )
    _sync(repository, first, second)
    with repository.transaction():
        assert repository.set_state(_id(repository, "second"), OfferStatus.SAVED, None, NOW)

    page = _search(repository, statuses=(OfferStatus.SAVED,))

    assert page.total == 1
    assert page.items[0].status is OfferStatus.SAVED
    assert page.items[0].offer.external_id == "first"


def test_the_most_recent_state_wins_and_equal_time_prefers_the_higher_id(repository) -> None:
    first, second = _pair(
        live_changes={"external_id": "first"},
        dead_changes={"external_id": "second"},
    )
    _sync(repository, first, second)
    first_id = _id(repository, "first")
    second_id = _id(repository, "second")
    with repository.transaction():
        repository.set_state(first_id, OfferStatus.SAVED, None, NOW)
        repository.set_state(second_id, OfferStatus.APPLIED, None, NOW + timedelta(minutes=1))

    recent = _search(repository)
    assert recent.items[0].status is OfferStatus.APPLIED

    with repository.transaction():
        repository.set_state(first_id, OfferStatus.REJECTED, None, NOW + timedelta(minutes=2))
        repository.set_state(second_id, OfferStatus.SAVED, None, NOW + timedelta(minutes=2))

    tied = _search(repository)
    expected = OfferStatus.SAVED if second_id > first_id else OfferStatus.REJECTED
    assert tied.items[0].status is expected


def test_empty_statuses_keep_the_default_and_hide_hidden_groups(repository) -> None:
    visible = make_offer(external_id="visible", title="Visible Role", company="One")
    hidden = make_offer(external_id="hidden", title="Hidden Role", company="Two")
    _sync(repository, visible, hidden)
    with repository.transaction():
        repository.set_state(_id(repository, "hidden"), OfferStatus.HIDDEN, None, NOW)

    page = _search(repository, statuses=())

    assert {item.offer.external_id for item in page.items} == {"visible"}


def test_hidden_groups_are_absent_by_default_and_none_means_no_state(repository) -> None:
    visible = make_offer(external_id="visible", title="Visible Role", company="One")
    hidden = make_offer(external_id="hidden", title="Hidden Role", company="Two")
    bare = make_offer(external_id="bare", title="Bare Role", company="Three")
    _sync(repository, visible, hidden, bare)
    with repository.transaction():
        repository.set_state(_id(repository, "visible"), OfferStatus.SAVED, None, NOW)
        repository.set_state(_id(repository, "hidden"), OfferStatus.HIDDEN, None, NOW)

    default = _search(repository)
    only_hidden = _search(repository, statuses=(OfferStatus.HIDDEN,))
    only_none = _search(repository, statuses=(None,))

    assert {item.offer.external_id for item in default.items} == {"visible", "bare"}
    assert {item.offer.external_id for item in only_hidden.items} == {"hidden"}
    assert {item.offer.external_id for item in only_none.items} == {"bare"}


def test_free_text_matches_folded_literal_words(repository) -> None:
    senior = make_offer(
        external_id="senior",
        title="Senior C++ Software Engineer",
        company="Contoso",
        skills=required("c++"),
    )
    zolw = make_offer(external_id="zolw", title="Żółw Keeper", company="Pond")
    lead = make_offer(external_id="lead", title="C++ Technical Lead", company="Northwind")
    percent = make_offer(external_id="percent", title="Hit 100% Target", company="Pct")
    underscore = make_offer(external_id="under", title="Use c_flag", company="Flag")
    decoy = make_offer(external_id="decoy", title="Hit 1000 Target", company="Plain")
    flag = make_offer(external_id="flag", title="Use cxxflag", company="Flag")
    _sync(repository, senior, zolw, lead, percent, underscore, decoy, flag)

    assert _ids(repository, q="senior") == {"senior"}
    assert _ids(repository, q="zolw") == {"zolw"}
    assert _ids(repository, q="lead c++") == {"lead"}
    assert _ids(repository, q="100%") == {"percent"}
    assert _ids(repository, q="c_") == {"under"}


def test_skills_and_location_are_normalized_and_blank_values_are_ignored(repository) -> None:
    both = make_offer(
        external_id="both",
        title="Both Skills",
        company="Acme",
        skills=required("c++", "python"),
        locations=("warszawa",),
        work_mode=WorkMode.HYBRID,
    )
    only_cpp = make_offer(
        external_id="cpp",
        title="Only Cpp",
        company="Beta",
        skills=required("c++"),
        locations=("krakow",),
        work_mode=WorkMode.HYBRID,
    )
    _sync(repository, both, only_cpp)

    matched = _search(repository, skills=("cpp", "Python"), location="Warsaw")
    blank = _search(repository, skills=("", "  "), location="  ")

    assert {item.offer.external_id for item in matched.items} == {"both"}
    assert blank.total == 2


def test_salary_min_uses_the_contract_rules(repository) -> None:
    b2b_only = make_offer(
        external_id="b2b",
        title="B2B Role",
        company="B2B Co",
        salaries=(make_salary(max_pln_month=35000),),
    )
    employment_30k = make_offer(
        external_id="emp",
        title="Employment Role",
        company="Emp Co",
        salaries=(
            make_salary(
                contract=ContractType.EMPLOYMENT,
                min_pln_month=28000,
                max_pln_month=30000,
                gross=True,
            ),
        ),
    )
    mandate = make_offer(
        external_id="mandate",
        title="Mandate Role",
        company="Man Co",
        salaries=(make_salary(contract=ContractType.MANDATE, max_pln_month=40000),),
    )
    hidden = make_offer(
        external_id="hidden",
        title="Hidden Role",
        company="Hid Co",
        salaries=(make_salary(min_pln_month=None, max_pln_month=None),),
    )
    _sync(repository, b2b_only, employment_30k, mandate, hidden)

    default = _search(repository, salary_min=30000)
    employment = _search(repository, salary_min=30000, contract=ContractType.EMPLOYMENT)
    contract_only = _search(repository, contract=ContractType.EMPLOYMENT)
    unfiltered = _search(repository)

    assert {item.offer.external_id for item in default.items} == {"b2b", "emp"}
    assert {item.offer.external_id for item in employment.items} == {"emp"}
    assert contract_only.total == unfiltered.total == 4


def test_min_score_includes_the_boundary_value(repository) -> None:
    _sync_sample(repository)
    page = _search(repository)
    score = page.items[0].score

    included = _search(repository, min_score=score)
    excluded = _search(repository, min_score=min(score + 1, 100))

    assert any(item.score == score for item in included.items)
    if score < 100:
        assert all(item.score > score for item in excluded.items)


@pytest.mark.parametrize("sort", list(OfferSort))
def test_each_sort_puts_missing_values_last_and_breaks_ties_by_id(
    repository, sort: OfferSort
) -> None:
    missing = make_offer(
        external_id="missing",
        title="Missing Role",
        company="Missing Co",
        skills=required("java"),
        salaries=(),
        published_at=None,
    )
    older = make_offer(
        external_id="older",
        title="Older Role",
        company="Older Co",
        skills=required("python"),
        salaries=(make_salary(max_pln_month=20000),),
        published_at=NOW - timedelta(days=2),
    )
    newer = make_offer(
        external_id="newer",
        title="Newer Role",
        company="Newer Co",
        skills=required("c++", "python"),
        salaries=(make_salary(max_pln_month=40000),),
        published_at=NOW - timedelta(days=1),
    )
    tied = make_offer(
        external_id="tied",
        title="Tied Role",
        company="Tied Co",
        skills=required("c++", "python"),
        salaries=(make_salary(max_pln_month=40000),),
        published_at=NOW - timedelta(days=1),
    )
    _sync(repository, missing, older, newer, tied)

    page = _search(repository, sort=sort, page_size=10)
    by_id = {item.offer.external_id: item for item in page.items}
    ids = [item.offer.external_id for item in page.items]

    missing_last = {
        OfferSort.PUBLISHED_AT,
        OfferSort.PUBLISHED_AT_DESC,
        OfferSort.SALARY,
        OfferSort.SALARY_DESC,
    }
    if sort in missing_last:
        assert ids[-1] == "missing"
    if sort is OfferSort.PUBLISHED_AT:
        assert ids.index("older") < ids.index("newer")
    if sort is OfferSort.PUBLISHED_AT_DESC:
        assert ids.index("newer") < ids.index("older")
    if sort is OfferSort.SALARY:
        assert ids.index("older") < ids.index("newer")
    if sort is OfferSort.SALARY_DESC:
        assert ids.index("newer") < ids.index("older")
    if sort is OfferSort.SCORE:
        scores = [item.score for item in page.items]
        assert scores == sorted(scores)
    if sort is OfferSort.SCORE_DESC:
        scores = [item.score for item in page.items]
        assert scores == sorted(scores, reverse=True)
    if by_id["newer"].score == by_id["tied"].score:
        pair = [item.id for item in page.items if item.offer.external_id in {"newer", "tied"}]
        assert pair == sorted(pair)


def test_paging_covers_every_group_once_and_a_late_page_is_empty(repository) -> None:
    _sync_sample(repository)
    seen: list[int] = []
    for page_number in (1, 2, 3):
        page = _search(repository, page=page_number, page_size=5)
        assert page.total == 12
        assert page.page == page_number
        assert page.page_size == 5
        seen.extend(item.id for item in page.items)

    late = _search(repository, page=4, page_size=5)

    assert len(seen) == 12
    assert len(set(seen)) == 12
    assert late.items == ()
    assert late.total == 12


def test_search_without_a_stored_profile_returns_an_empty_page(repository) -> None:
    page = _search(repository)

    assert page.items == ()
    assert page.total == 0
    assert page.page == 1
    assert page.page_size == 25


def test_set_state_returns_false_for_an_unknown_offer(repository) -> None:
    with repository.transaction():
        assert repository.set_state(99, OfferStatus.SAVED, "note", NOW) is False


def _search(repository: SqlAlchemyOfferRepository, **changes: object):
    query = replace(OfferQuery(), **changes)
    return SearchOffers(repository, FixedClock(NOW)).run(query)


def _ids(repository: SqlAlchemyOfferRepository, **changes: object) -> set[str]:
    return {item.offer.external_id for item in _search(repository, **changes).items}


def _sync_sample(repository: SqlAlchemyOfferRepository) -> None:
    SyncOffers(
        MockProvider(ROOT_DIR / "data" / "sample_jobs.json"),
        repository,
        FixedClock(NOW),
        ttl_days=30,
    ).run()


def _sync(repository: SqlAlchemyOfferRepository, *offers) -> None:
    SyncOffers(FakeProvider(offers), repository, FixedClock(NOW), ttl_days=30).run()


def _pair(*, live_changes: dict, dead_changes: dict):
    shared = {
        "company": "Acme",
        "work_mode": WorkMode.REMOTE,
        "seniority": Seniority.SENIOR,
        "title": "C++ Engineer",
    }
    live = make_offer(**{**shared, "external_id": "live", **live_changes})
    dead = make_offer(**{**shared, "external_id": "dead", "title": "Engineer C++", **dead_changes})
    return live, dead


def _deactivate(repository: SqlAlchemyOfferRepository, kept) -> None:
    SyncOffers(FakeProvider((kept,)), repository, FixedClock(NOW), ttl_days=30).run()


def _id(repository: SqlAlchemyOfferRepository, external_id: str) -> int:
    for item in repository.stored_offers():
        if item.offer.external_id == external_id:
            return item.id
    raise AssertionError(external_id)


def _scores_by_external_id(repository: SqlAlchemyOfferRepository):
    return stored_scores(repository)
