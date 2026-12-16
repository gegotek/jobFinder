from dataclasses import replace
from decimal import Decimal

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


def required(*names: str) -> tuple[Skill, ...]:
    return tuple(Skill(name, SkillLevel.REQUIRED) for name in names)


def nice(*names: str) -> tuple[Skill, ...]:
    return tuple(Skill(name, SkillLevel.NICE_TO_HAVE) for name in names)
