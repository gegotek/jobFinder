from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.domain.normalization import normalize_cities
from app.domain.offer import ContractType, Seniority, WorkMode
from app.domain.profile import Weights, normalized_profile
from app.domain.scoring import SCORING_VERSION, CriterionScore, Score, score
from tests.builders import DEFAULT_PROFILE, make_offer, make_salary, nice, required


def test_excluded_company_matches_by_company_norm() -> None:
    profile = replace(DEFAULT_PROFILE, excluded_companies=("XTB",))
    result = score(make_offer(company="XTB S.A."), profile)

    assert result.total == 0
    assert result.version == SCORING_VERSION
    assert len(result.breakdown) == 1
    entry = result.breakdown[0]
    assert entry.criterion == "exclusion"
    assert (entry.points, entry.max) == (0, 0)
    assert entry.reason.startswith("excluded")


@pytest.mark.parametrize(
    "title",
    ["Embedded  Automotive Engineer", "Embedded\u00a0Automotive Engineer"],
)
def test_a_phrase_matches_across_repeated_or_non_breaking_spaces(title: str) -> None:
    profile = replace(DEFAULT_PROFILE, excluded_keywords=("embedded automotive",))
    excluded = score(make_offer(title=title), profile)
    role = score(make_offer(title="C++ Technical  Lead", seniority=Seniority.LEAD), DEFAULT_PROFILE)

    assert excluded.breakdown[0].criterion == "exclusion"
    assert _criterion(role, "role_seniority").points == 25


def test_the_profile_phrase_is_folded_too() -> None:
    accent = replace(DEFAULT_PROFILE, excluded_keywords=("Główny",))
    spaced = replace(DEFAULT_PROFILE, excluded_keywords=("embedded  automotive",))

    folded = score(make_offer(title="Programista Glowny"), accent)

    assert folded.breakdown[0].criterion == "exclusion"
    assert (
        score(make_offer(title="Embedded Automotive Engineer"), spaced).breakdown[0].criterion
        == "exclusion"
    )


def test_a_keyword_does_not_match_inside_a_word_or_a_tech_token() -> None:
    java_script = replace(DEFAULT_PROFILE, excluded_keywords=("script",))
    letter_c = replace(DEFAULT_PROFILE, excluded_keywords=("c",))

    assert score(make_offer(title="JavaScript Developer"), java_script).breakdown[0].criterion != (
        "exclusion"
    )
    assert score(make_offer(title="Script Developer"), java_script).breakdown[0].criterion == (
        "exclusion"
    )
    for title in ("C++ Developer", "C# Developer"):
        assert score(make_offer(title=title), letter_c).breakdown[0].criterion != "exclusion"


def test_a_folded_keyword_matches_a_title_with_diacritics() -> None:
    profile = replace(DEFAULT_PROFILE, excluded_keywords=("glowny",))

    result = score(make_offer(title="Programista Główny"), profile)

    assert result.breakdown[0].criterion == "exclusion"


def test_excluded_keyword_matches_a_whole_phrase() -> None:
    profile = replace(DEFAULT_PROFILE, excluded_keywords=("java",))

    blocked = score(make_offer(title="Senior Java Engineer"), profile)
    allowed = score(make_offer(title="JavaScript Developer"), profile)

    assert blocked.breakdown[0].criterion == "exclusion"
    assert all(item.criterion != "exclusion" for item in allowed.breakdown)


def test_technology_example_scores_29_75() -> None:
    offer = make_offer(skills=required("c++", "python", "rust", "cmake"))
    result = score(offer, DEFAULT_PROFILE)
    technology = _criterion(result, "technology")

    assert technology.points == 29.75
    assert technology.reason == (
        "required skills known 3/4 (missing rust); profile core skills 2/2"
    )


def test_missing_skill_lists_score_neutrally() -> None:
    no_required = score(make_offer(skills=()), DEFAULT_PROFILE)
    no_profile_core = score(
        make_offer(skills=required("c++", "python")),
        replace(DEFAULT_PROFILE, required_skills=(), nice_skills=()),
    )

    assert _criterion(no_required, "technology").points == 10.5
    assert _criterion(no_profile_core, "technology").points == 7


def test_a_core_skill_counts_when_the_offer_lists_it_as_nice_to_have() -> None:
    offer = make_offer(skills=nice("c++", "python"))

    assert _criterion(score(offer, DEFAULT_PROFILE), "technology").points == 24.5


def test_an_avoided_required_skill_zeroes_technology() -> None:
    avoided = score(make_offer(skills=required("php")), DEFAULT_PROFILE)
    only_nice = score(
        make_offer(skills=required("c++", "python") + nice("php")),
        DEFAULT_PROFILE,
    )

    assert _criterion(avoided, "technology").points == 0
    assert _criterion(avoided, "technology").reason == "avoided required skill php"
    assert _criterion(only_nice, "technology").points == 35


@pytest.mark.parametrize(
    ("title", "seniority", "expected"),
    [
        ("C++ Technical Lead", Seniority.LEAD, 25),
        ("C++ Developer", Seniority.SENIOR, 15),
        ("Software Engineer", Seniority.JUNIOR, 15),
        ("Java Developer", Seniority.JUNIOR, 0),
        ("C++ Developer", Seniority.UNKNOWN, 0),
        ("Software Architecture Engineer", Seniority.JUNIOR, 0),
        ("Software Architect", Seniority.JUNIOR, 15),
    ],
)
def test_role_and_seniority(title: str, seniority: Seniority, expected: float) -> None:
    result = score(make_offer(title=title, seniority=seniority), DEFAULT_PROFILE)

    assert _criterion(result, "role_seniority").points == expected


def test_salary_ramps_down_to_zero_at_70_percent() -> None:
    assert _salary(25000) == 20
    assert _salary(21250) == 10
    assert _salary(17500) == 0
    assert _salary(10000) == 0


def test_salary_without_a_profile_minimum_is_full_even_when_hidden() -> None:
    profile = replace(DEFAULT_PROFILE, min_salary_pln_month=None)
    hidden = make_offer(salaries=(make_salary(min_pln_month=None, max_pln_month=None),))

    assert _criterion(score(make_offer(salaries=()), profile), "salary").points == 20
    assert _criterion(score(hidden, profile), "salary").points == 20


def test_hidden_or_missing_salary_is_neutral_when_a_minimum_is_set() -> None:
    hidden = make_offer(salaries=(make_salary(min_pln_month=None, max_pln_month=None),))

    assert _criterion(score(make_offer(salaries=()), DEFAULT_PROFILE), "salary").points == 10
    assert _criterion(score(hidden, DEFAULT_PROFILE), "salary").points == 10


def test_a_salary_with_only_a_minimum_uses_that_minimum() -> None:
    offer = make_offer(salaries=(make_salary(min_pln_month=25000, max_pln_month=None),))

    assert _criterion(score(offer, DEFAULT_PROFILE), "salary").points == 20


def test_employment_preference_ignores_b2b() -> None:
    profile = replace(DEFAULT_PROFILE, preferred_contract=ContractType.EMPLOYMENT)
    offer = make_offer(salaries=(make_salary(max_pln_month=35000),))

    assert _criterion(score(offer, profile), "salary").points == 10


def test_b2b_preference_counts_gross_employment_one_to_one() -> None:
    offer = make_offer(
        salaries=(
            make_salary(
                contract=ContractType.EMPLOYMENT,
                min_pln_month=25000,
                max_pln_month=30000,
                gross=True,
            ),
        )
    )
    salary = _criterion(score(offer, DEFAULT_PROFILE), "salary")

    assert salary.points == 20
    assert salary.reason == "employment max 30000 (gross, 1:1) ≥ 25000"


def test_mandate_is_never_eligible() -> None:
    offer = make_offer(salaries=(make_salary(contract=ContractType.MANDATE, max_pln_month=40000),))

    assert _criterion(score(offer, DEFAULT_PROFILE), "salary").points == 10


def test_equal_amounts_name_the_preferred_contract() -> None:
    offer = make_offer(
        salaries=(
            make_salary(contract=ContractType.EMPLOYMENT, max_pln_month=30000, gross=True),
            make_salary(contract=ContractType.B2B, max_pln_month=30000),
        )
    )
    reason = _criterion(score(offer, DEFAULT_PROFILE), "salary").reason

    assert reason.startswith("b2b max 30000")


def test_a_blank_city_scores_as_missing_data() -> None:
    offer = make_offer(work_mode=WorkMode.HYBRID, locations=normalize_cities(["", "  "]))
    result = score(offer, DEFAULT_PROFILE)

    assert _criterion(result, "work_mode").points == 7.5
    assert _criterion(result, "location").points == 2.5


@pytest.mark.parametrize(
    ("work_mode", "locations", "remote_ok", "mode_points", "location_points"),
    [
        (WorkMode.REMOTE, (), True, 15, 5),
        (WorkMode.REMOTE, ("krakow",), False, 0, 5),
        (WorkMode.HYBRID, (), True, 7.5, 2.5),
        (WorkMode.HYBRID, ("warszawa",), True, 9, 5),
        (WorkMode.HYBRID, ("krakow",), True, 0, 0),
        (WorkMode.ONSITE, (), True, 7.5, 2.5),
        (WorkMode.ONSITE, ("warszawa",), True, 15, 5),
        (WorkMode.ONSITE, ("krakow",), True, 0, 0),
        (WorkMode.UNKNOWN, ("warszawa",), True, 7.5, 5),
        (WorkMode.UNKNOWN, ("krakow",), True, 7.5, 0),
        (WorkMode.UNKNOWN, (), True, 7.5, 2.5),
    ],
)
def test_work_mode_and_location(
    work_mode: WorkMode,
    locations: tuple[str, ...],
    remote_ok: bool,
    mode_points: float,
    location_points: float,
) -> None:
    profile = replace(DEFAULT_PROFILE, remote_ok=remote_ok)
    offer = make_offer(work_mode=work_mode, locations=locations)
    result = score(offer, profile)

    assert _criterion(result, "work_mode").points == mode_points
    assert _criterion(result, "location").points == location_points


def test_the_worked_example_totals_95() -> None:
    offer = make_offer(
        title="C++ Technical Lead",
        seniority=Seniority.LEAD,
        skills=required("c++", "python", "rust", "cmake"),
        salaries=(make_salary(min_pln_month=28000, max_pln_month=35000),),
    )
    result = score(offer, DEFAULT_PROFILE)

    assert result.total == 95
    assert [(item.criterion, item.points, item.max) for item in result.breakdown] == [
        ("technology", 29.75, 35),
        ("role_seniority", 25, 25),
        ("salary", 20, 20),
        ("work_mode", 15, 15),
        ("location", 5, 5),
    ]


def test_custom_weights_are_respected_and_a_zero_weight_is_listed() -> None:
    profile = replace(
        DEFAULT_PROFILE,
        weights=Weights(technology=100, role_seniority=0, salary=0, work_mode=0, location=0),
    )
    result = score(make_offer(skills=required("c++", "python")), profile)

    assert result.total == 100
    assert [item.criterion for item in result.breakdown] == [
        "technology",
        "role_seniority",
        "salary",
        "work_mode",
        "location",
    ]
    assert _criterion(result, "role_seniority").max == 0


def test_repeated_profile_skills_do_not_lower_technology() -> None:
    profile = normalized_profile(
        replace(
            DEFAULT_PROFILE,
            required_skills=("c++", "cpp", "python"),
            locations=("Warsaw", "Warszawa"),
        )
    )
    offer = make_offer(
        title="Python Developer",
        seniority=Seniority.JUNIOR,
        skills=required("python"),
    )

    assert profile.required_skills == ("c++", "python")
    assert profile.locations == ("warszawa",)
    assert _criterion(score(offer, profile), "technology").points == 28


def test_a_blank_profile_skill_does_not_lower_technology() -> None:
    profile = normalized_profile(replace(DEFAULT_PROFILE, required_skills=("c++", " ", "python")))
    offer = make_offer(skills=required("c++", "python"))

    assert profile.required_skills == ("c++", "python")
    assert _criterion(score(offer, profile), "technology").points == 35


def test_normalized_profile_folds_cities_aliases_skills_and_is_idempotent() -> None:
    profile = replace(
        DEFAULT_PROFILE,
        required_skills=("CPP", "  GoLang "),
        nice_skills=("K8s",),
        avoid_skills=("JS",),
        locations=("Warsaw", "Kraków"),
    )
    normalized = normalized_profile(profile)

    assert normalized.required_skills == ("c++", "go")
    assert normalized.nice_skills == ("kubernetes",)
    assert normalized.avoid_skills == ("javascript",)
    assert normalized.locations == ("warszawa", "krakow")
    assert normalized_profile(normalized) == normalized


@settings(max_examples=25, deadline=None)
@given(
    seniority=st.sampled_from(list(Seniority)),
    work_mode=st.sampled_from(list(WorkMode)),
    extra=st.text(alphabet="qwertyuiop", min_size=4, max_size=8),
)
def test_score_stays_in_range_and_an_unknown_skill_does_not_help(
    seniority: Seniority, work_mode: WorkMode, extra: str
) -> None:
    offer = make_offer(
        seniority=seniority,
        work_mode=work_mode,
        skills=(required("c++")[0],),
    )
    first = score(offer, DEFAULT_PROFILE)
    more = make_offer(
        seniority=seniority,
        work_mode=work_mode,
        skills=required("c++", extra),
    )

    assert 0 <= first.total <= 100
    assert score(offer, DEFAULT_PROFILE) == first
    assert (
        _criterion(score(more, DEFAULT_PROFILE), "technology").points
        <= _criterion(first, "technology").points
    )


def _criterion(result: Score, name: str) -> CriterionScore:
    matches = [item for item in result.breakdown if item.criterion == name]
    assert len(matches) == 1
    return matches[0]


def _salary(maximum: int) -> float:
    offer = make_offer(salaries=(make_salary(min_pln_month=maximum, max_pln_month=maximum),))
    return _criterion(score(offer, DEFAULT_PROFILE), "salary").points
