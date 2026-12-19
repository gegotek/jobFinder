from datetime import datetime
from decimal import Decimal

from app.domain.deduplication import (
    group_key,
    group_seniority,
    grouping_seniority,
    match_key,
    title_norm,
)
from app.domain.normalization import company_norm, search_text
from app.domain.offer import ContractType, JobOffer, Salary, Seniority, Skill, SkillLevel, WorkMode
from app.domain.profile import Profile, Weights
from app.infrastructure.database.models import OfferRow


def offer_values(
    offer: JobOffer, seen_at: datetime, expires_at: datetime | None
) -> dict[str, object]:
    key = match_key(offer.company, offer.title, offer.work_mode, offer.locations)
    own = grouping_seniority(offer.seniority, offer.title)
    return {
        "source": offer.source,
        "external_id": offer.external_id,
        "url": offer.url,
        "title": offer.title,
        "company": offer.company,
        "company_norm": company_norm(offer.company),
        "title_norm": title_norm(offer.title),
        "search_text": search_text(offer.title, offer.company, offer.skills),
        "seniority": offer.seniority.value,
        "work_mode": offer.work_mode.value,
        "locations": list(offer.locations),
        "skills": [{"name": skill.name, "level": skill.level.value} for skill in offer.skills],
        "salaries": [_salary_json(salary) for salary in offer.salaries],
        "salary_b2b_max": _amount_for(offer, ContractType.B2B),
        "salary_emp_max": _amount_for(offer, ContractType.EMPLOYMENT),
        "description": offer.description,
        "published_at": offer.published_at,
        "source_expires_at": offer.source_expires_at,
        "is_active": True,
        "expires_at": expires_at,
        "last_seen_at": seen_at,
        "match_key": key,
        "group_key": group_key(key, group_seniority(own, ())),
        "raw": dict(offer.raw),
    }


def row_to_offer(row: OfferRow) -> JobOffer:
    return JobOffer(
        source=row.source,
        external_id=row.external_id,
        url=row.url or "",
        title=row.title,
        company=row.company,
        seniority=Seniority(row.seniority),
        work_mode=WorkMode(row.work_mode),
        locations=tuple(row.locations),
        skills=tuple(Skill(item["name"], SkillLevel(item["level"])) for item in row.skills),
        salaries=tuple(_salary(item) for item in row.salaries),
        published_at=row.published_at,
        source_expires_at=row.source_expires_at,
        description=row.description,
        raw=row.raw,
    )


def _salary_json(salary: Salary) -> dict[str, object]:
    return {
        "contract": salary.contract.value,
        "min_pln_month": salary.min_pln_month,
        "max_pln_month": salary.max_pln_month,
        "gross": salary.gross,
        "original_currency": salary.original_currency,
        "original_period": salary.original_period,
        "rate_to_pln": str(salary.rate_to_pln),
    }


def _salary(item: dict[str, object]) -> Salary:
    return Salary(
        contract=ContractType(str(item["contract"])),
        min_pln_month=_optional_int(item["min_pln_month"]),
        max_pln_month=_optional_int(item["max_pln_month"]),
        gross=item["gross"] if isinstance(item["gross"], bool) else None,
        original_currency=str(item["original_currency"]),
        original_period=str(item["original_period"]),
        rate_to_pln=Decimal(str(item["rate_to_pln"])),
    )


def _amount_for(offer: JobOffer, contract: ContractType) -> int | None:
    for salary in offer.salaries:
        if salary.contract is contract:
            return salary.best_amount
    return None


def _optional_int(value: object) -> int | None:
    if value is None:
        return None
    return int(str(value))


def profile_json(profile: Profile) -> dict[str, object]:
    return {
        "required_skills": list(profile.required_skills),
        "nice_skills": list(profile.nice_skills),
        "avoid_skills": list(profile.avoid_skills),
        "target_roles": list(profile.target_roles),
        "seniority": [item.value for item in profile.seniority],
        "min_salary_pln_month": profile.min_salary_pln_month,
        "preferred_contract": profile.preferred_contract.value,
        "remote_ok": profile.remote_ok,
        "locations": list(profile.locations),
        "excluded_companies": list(profile.excluded_companies),
        "excluded_keywords": list(profile.excluded_keywords),
        "weights": {
            "technology": profile.weights.technology,
            "role_seniority": profile.weights.role_seniority,
            "salary": profile.weights.salary,
            "work_mode": profile.weights.work_mode,
            "location": profile.weights.location,
        },
    }


def profile_from(data: dict[str, object]) -> Profile:
    weights = data["weights"]
    assert isinstance(weights, dict)
    seniorities = data["seniority"]
    assert isinstance(seniorities, list)
    return Profile(
        required_skills=tuple(str(item) for item in _strings(data["required_skills"])),
        nice_skills=tuple(str(item) for item in _strings(data["nice_skills"])),
        avoid_skills=tuple(str(item) for item in _strings(data["avoid_skills"])),
        target_roles=tuple(str(item) for item in _strings(data["target_roles"])),
        seniority=tuple(Seniority(str(item)) for item in seniorities),
        min_salary_pln_month=_optional_int(data["min_salary_pln_month"]),
        preferred_contract=ContractType(str(data["preferred_contract"])),
        remote_ok=bool(data["remote_ok"]),
        locations=tuple(str(item) for item in _strings(data["locations"])),
        excluded_companies=tuple(str(item) for item in _strings(data["excluded_companies"])),
        excluded_keywords=tuple(str(item) for item in _strings(data["excluded_keywords"])),
        weights=Weights(
            technology=int(weights["technology"]),
            role_seniority=int(weights["role_seniority"]),
            salary=int(weights["salary"]),
            work_mode=int(weights["work_mode"]),
            location=int(weights["location"]),
        ),
    )


def _strings(value: object) -> list[object]:
    if not isinstance(value, list):
        raise TypeError("profile list is missing")
    return value
