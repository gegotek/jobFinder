from dataclasses import replace
from datetime import datetime
from decimal import Decimal

import pytest

from app.domain.normalization import (
    UnknownCurrencyError,
    normalize_cities,
    normalize_salary,
    normalize_skill_name,
    normalize_skills,
    one_salary_per_contract,
    resolve_seniority,
    same_content,
    search_text,
)
from app.domain.offer import (
    ContractType,
    JobOffer,
    Salary,
    Seniority,
    Skill,
    SkillLevel,
    WorkMode,
)

RATES = {"EUR": Decimal("4.30"), "USD": Decimal("3.70")}


def offer(**changes: object) -> JobOffer:
    base = JobOffer(
        source="sample",
        external_id="sample-001",
        url="https://example.com/jobs/1?utm=a",
        title="Senior C++ Engineer",
        company="Łódź Systems",
        seniority=Seniority.SENIOR,
        work_mode=WorkMode.REMOTE,
        locations=("lodz",),
        skills=(),
        salaries=(),
        published_at=datetime(2026, 12, 1),
        source_expires_at=datetime(2026, 12, 20),
        description=None,
        raw={},
    )
    return replace(base, **changes)


def salary(
    contract: ContractType,
    minimum: int | None,
    maximum: int | None,
) -> Salary:
    return Salary(
        contract=contract,
        min_pln_month=minimum,
        max_pln_month=maximum,
        gross=False,
        original_currency="PLN",
        original_period="month",
        rate_to_pln=Decimal(1),
    )


def test_hourly_pln_uses_168_hours() -> None:
    salary = normalize_salary(ContractType.B2B, 170, 210, "PLN", "hour", False, {})

    assert (salary.min_pln_month, salary.max_pln_month) == (28560, 35280)
    assert salary.rate_to_pln == Decimal(1)


def test_yearly_pln_is_divided_by_12_and_rounded_half_up() -> None:
    salary = normalize_salary(ContractType.EMPLOYMENT, 475000, None, "PLN", "year", True, {})

    assert salary.min_pln_month == 39583
    assert salary.max_pln_month is None


def test_half_up_rounds_a_trailing_five_away_from_zero() -> None:
    salary = normalize_salary(ContractType.B2B, Decimal("10.5"), None, "PLN", "month", False, {})

    assert salary.min_pln_month == 11


def test_eur_month_uses_the_supplied_rate() -> None:
    salary = normalize_salary(ContractType.B2B, 7000, None, "EUR", "month", False, RATES)

    assert salary.min_pln_month == 30100
    assert salary.rate_to_pln == Decimal("4.30")
    assert salary.original_currency == "EUR"


def test_usd_hour_converts_rate_and_period_once() -> None:
    salary = normalize_salary(ContractType.B2B, Decimal("40.5"), None, "USD", "hour", None, RATES)

    assert salary.min_pln_month == 25175
    assert salary.rate_to_pln == Decimal("3.70")


def test_hidden_salary_keeps_the_contract() -> None:
    salary = normalize_salary(ContractType.EMPLOYMENT, None, None, "PLN", "month", None, {})

    assert salary.min_pln_month is None
    assert salary.max_pln_month is None
    assert salary.contract is ContractType.EMPLOYMENT


def test_unknown_currency_names_the_code() -> None:
    with pytest.raises(UnknownCurrencyError, match="XYZ"):
        normalize_salary(ContractType.B2B, 1000, None, "XYZ", "month", False, RATES)


@pytest.mark.parametrize("gross", [True, False, None])
def test_gross_flag_is_kept_as_published(gross: bool | None) -> None:
    salary = normalize_salary(ContractType.B2B, 1000, None, "PLN", "month", gross, {})

    assert salary.gross is gross


def test_duplicate_contract_keeps_the_entry_with_an_amount() -> None:
    hidden = salary(ContractType.OTHER, None, None)
    visible = salary(ContractType.OTHER, 8000, 12000)

    assert one_salary_per_contract([hidden, visible]) == (visible,)
    assert one_salary_per_contract([visible, hidden]) == (visible,)


def test_duplicate_contract_keeps_the_highest_amount_and_the_first_tie() -> None:
    low = salary(ContractType.B2B, 10000, 15000)
    high = salary(ContractType.B2B, 11000, 18000)
    tie = salary(ContractType.B2B, 12000, 18000)

    assert one_salary_per_contract([low, high]) == (high,)
    assert one_salary_per_contract([high, tie]) == (high,)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("CPP", "c++"),
        ("  GoLang ", "go"),
        ("K8s", "kubernetes"),
        ("JS", "javascript"),
        ("C/C++", "c++"),
        ("Amazon  AWS", "aws"),
        ("MS Azure", "azure"),
    ],
)
def test_skill_aliases_ignore_case_and_extra_spaces(raw: str, expected: str) -> None:
    assert normalize_skill_name(raw) == expected


def test_skill_names_keep_diacritics() -> None:
    assert normalize_skill_name("Zarządzanie interesariuszami") == "zarządzanie interesariuszami"


def test_aliased_skills_collapse_and_required_wins() -> None:
    skills = normalize_skills(
        [
            Skill("C++", SkillLevel.NICE_TO_HAVE),
            Skill("C/C++", SkillLevel.REQUIRED),
            Skill("cpp", SkillLevel.NICE_TO_HAVE),
        ]
    )

    assert skills == (Skill("c++", SkillLevel.REQUIRED),)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("Łódź", "lodz"), ("Kraków", "krakow"), ("Warsaw", "warszawa")],
)
def test_city_aliases_drop_diacritics(raw: str, expected: str) -> None:
    assert normalize_cities([raw]) == (expected,)


def test_city_aliases_collapse_to_the_first_spelling() -> None:
    assert normalize_cities(["Warsaw", "Warszawa"]) == ("warszawa",)


def test_published_seniority_wins_over_the_title() -> None:
    resolved = resolve_seniority(Seniority.SENIOR, "Lead Qt/QML Developer")

    assert resolved is Seniority.SENIOR


def test_title_seniority_reads_tech_lead_as_lead() -> None:
    title = "C++/Python Tech Lead – Computer Vision"

    assert resolve_seniority(Seniority.UNKNOWN, title) is Seniority.LEAD


def test_architect_in_the_title_outranks_senior() -> None:
    assert resolve_seniority(Seniority.UNKNOWN, "Senior Architect") is Seniority.PRINCIPAL


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Principal Engineer", Seniority.PRINCIPAL),
        ("Cloud Architect", Seniority.PRINCIPAL),
        ("Lead Developer", Seniority.LEAD),
        ("Tech Lead", Seniority.LEAD),
        ("Staff Engineer", Seniority.LEAD),
        ("Senior Engineer", Seniority.SENIOR),
        ("Mid Engineer", Seniority.MID),
        ("Regular Engineer", Seniority.MID),
        ("Junior Engineer", Seniority.JUNIOR),
    ],
)
def test_title_seniority_matches_each_keyword(title: str, expected: Seniority) -> None:
    assert resolve_seniority(Seniority.UNKNOWN, title) is expected


@pytest.mark.parametrize("title", ["Middleware Engineer", "Leading Edge Developer"])
def test_seniority_words_match_whole_tokens(title: str) -> None:
    assert resolve_seniority(Seniority.UNKNOWN, title) is Seniority.UNKNOWN


def test_search_text_folds_company_and_keeps_seniority_in_the_title() -> None:
    text = search_text("Senior C++ Engineer", "Łódź Systems", ())

    assert "lodz systems" in text
    assert "senior c++" in text


def test_search_text_includes_skill_names() -> None:
    text = search_text("Engineer", "Acme", (Skill("CMake", SkillLevel.REQUIRED),))

    assert "cmake" in text


def test_same_content_ignores_the_url_query_and_raw_payload() -> None:
    base = offer(
        url="https://example.com/jobs/1?utm=a", raw={"url": "https://example.com/jobs/1?utm=a"}
    )
    again = offer(url="https://example.com/jobs/1?utm=b", raw={"tracked": True})

    assert same_content(base, again) is True


@pytest.mark.parametrize(
    "changes",
    [
        {"url": "https://example.com/jobs/2?utm=a"},
        {"title": "Senior Rust Engineer"},
        {"salaries": (salary(ContractType.B2B, 1000, 2000),)},
        {"source_expires_at": datetime(2026, 12, 31)},
    ],
)
def test_same_content_sees_a_real_field_change(changes: dict[str, object]) -> None:
    assert same_content(offer(), offer(**changes)) is False
