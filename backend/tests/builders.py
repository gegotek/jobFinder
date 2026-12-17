import json
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from app.domain.normalization import (
    normalize_cities,
    normalize_salary,
    normalize_skills,
    one_salary_per_contract,
    resolve_seniority,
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
from app.domain.profile import Profile, Weights

DEFAULT_PROFILE = Profile(
    required_skills=("c++", "python"),
    nice_skills=("cmake", "linux", "docker"),
    avoid_skills=("php",),
    target_roles=("tech lead", "technical lead", "architect", "software engineer"),
    seniority=(Seniority.SENIOR, Seniority.LEAD, Seniority.PRINCIPAL),
    min_salary_pln_month=25000,
    preferred_contract=ContractType.B2B,
    remote_ok=True,
    locations=("warszawa",),
    excluded_companies=(),
    excluded_keywords=("embedded automotive",),
    weights=Weights(),
)


def make_salary(**changes: object) -> Salary:
    salary = Salary(
        contract=ContractType.B2B,
        min_pln_month=28000,
        max_pln_month=35000,
        gross=False,
        original_currency="PLN",
        original_period="month",
        rate_to_pln=Decimal(1),
    )
    return replace(salary, **changes)


def make_offer(**changes: object) -> JobOffer:
    offer = JobOffer(
        source="sample",
        external_id="offer",
        url="https://example.com/jobs/1",
        title="C++ Developer",
        company="Acme",
        seniority=Seniority.SENIOR,
        work_mode=WorkMode.REMOTE,
        locations=(),
        skills=(),
        salaries=(),
        published_at=None,
        source_expires_at=None,
        description=None,
        raw={},
    )
    return replace(offer, **changes)


def load_sample_offers() -> tuple[JobOffer, ...]:
    """Temporary stand-in for the mock provider. M2 replaces it."""
    path = Path(__file__).resolve().parents[2] / "data" / "sample_jobs.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    default_source = str(document["source"])
    return tuple(_sample_offer(item, default_source) for item in document["offers"])


def _sample_offer(item: dict[str, object], default_source: str) -> JobOffer:
    title = str(item["title"])
    published = Seniority(str(item["seniority"])) if item.get("seniority") else Seniority.UNKNOWN
    skills = item.get("skills", [])
    salaries = item.get("salaries", [])
    locations = item.get("locations", [])
    assert isinstance(skills, list)
    assert isinstance(salaries, list)
    assert isinstance(locations, list)
    return JobOffer(
        source=str(item.get("source", default_source)),
        external_id=str(item["external_id"]),
        url=str(item["url"]),
        title=title,
        company=str(item["company"]),
        seniority=resolve_seniority(published, title),
        work_mode=WorkMode(str(item["work_mode"])),
        locations=normalize_cities(str(city) for city in locations),
        skills=normalize_skills(_sample_skills(skills)),
        salaries=one_salary_per_contract(_sample_salaries(salaries)),
        published_at=_timestamp(item.get("published_at")),
        source_expires_at=_timestamp(item.get("expires_at")),
        description=str(item["description"]) if item.get("description") is not None else None,
        raw=item,
    )


def _sample_skills(skills: list[object]) -> tuple[Skill, ...]:
    parsed: list[Skill] = []
    for skill in skills:
        assert isinstance(skill, dict)
        parsed.append(Skill(str(skill["name"]), SkillLevel(str(skill["level"]))))
    return tuple(parsed)


def _sample_salaries(salaries: list[object]) -> tuple[Salary, ...]:
    rates = {"EUR": Decimal("4.30"), "USD": Decimal("3.70")}
    parsed: list[Salary] = []
    for salary in salaries:
        assert isinstance(salary, dict)
        minimum = salary.get("min")
        maximum = salary.get("max")
        parsed.append(
            normalize_salary(
                ContractType(str(salary["contract"])),
                _amount(minimum),
                _amount(maximum),
                str(salary["currency"]),
                str(salary["period"]),
                salary.get("gross") if isinstance(salary.get("gross"), bool) else None,
                rates,
            )
        )
    return tuple(parsed)


def _amount(value: object) -> Decimal | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise AssertionError(value)
    return Decimal(str(value))


def _timestamp(value: object) -> datetime | None:
    if value is None:
        return None
    assert isinstance(value, str)
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def required(*names: str) -> tuple[Skill, ...]:
    return tuple(Skill(name, SkillLevel.REQUIRED) for name in names)


def nice(*names: str) -> tuple[Skill, ...]:
    return tuple(Skill(name, SkillLevel.NICE_TO_HAVE) for name in names)
