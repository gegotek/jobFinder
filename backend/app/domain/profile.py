from dataclasses import dataclass, replace

from app.domain.normalization import normalize_cities, normalize_skill_name
from app.domain.offer import ContractType, Seniority


@dataclass(frozen=True)
class Weights:
    technology: int = 35
    role_seniority: int = 25
    salary: int = 20
    work_mode: int = 15
    location: int = 5

    def __post_init__(self) -> None:
        values = (
            self.technology,
            self.role_seniority,
            self.salary,
            self.work_mode,
            self.location,
        )
        if any(value < 0 for value in values):
            raise ValueError("weights must be non-negative")
        if sum(values) != 100:
            raise ValueError("weights must sum to 100")


@dataclass(frozen=True)
class Profile:
    required_skills: tuple[str, ...]
    nice_skills: tuple[str, ...]
    avoid_skills: tuple[str, ...]
    target_roles: tuple[str, ...]
    seniority: tuple[Seniority, ...]
    min_salary_pln_month: int | None
    preferred_contract: ContractType
    remote_ok: bool
    locations: tuple[str, ...]
    excluded_companies: tuple[str, ...]
    excluded_keywords: tuple[str, ...]
    weights: Weights

    def __post_init__(self) -> None:
        if self.preferred_contract not in (ContractType.B2B, ContractType.EMPLOYMENT):
            raise ValueError("preferred_contract must be b2b or employment")


def normalized_profile(profile: Profile) -> Profile:
    return replace(
        profile,
        required_skills=_unique_names(profile.required_skills),
        nice_skills=_unique_names(profile.nice_skills),
        avoid_skills=_unique_names(profile.avoid_skills),
        locations=normalize_cities(profile.locations),
    )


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


def _unique_names(names: tuple[str, ...]) -> tuple[str, ...]:
    seen: dict[str, None] = {}
    for name in names:
        normalized = normalize_skill_name(name)
        if normalized:
            seen.setdefault(normalized, None)
    return tuple(seen)
