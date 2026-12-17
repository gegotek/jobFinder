from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any


class Seniority(StrEnum):
    INTERN = "intern"
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    LEAD = "lead"
    PRINCIPAL = "principal"
    UNKNOWN = "unknown"


class WorkMode(StrEnum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"
    UNKNOWN = "unknown"


class ContractType(StrEnum):
    B2B = "b2b"
    EMPLOYMENT = "employment"
    MANDATE = "mandate"
    OTHER = "other"


class SkillLevel(StrEnum):
    REQUIRED = "required"
    NICE_TO_HAVE = "nice_to_have"


@dataclass(frozen=True)
class Skill:
    name: str
    level: SkillLevel


@dataclass(frozen=True)
class Salary:
    contract: ContractType
    min_pln_month: int | None
    max_pln_month: int | None
    gross: bool | None
    original_currency: str
    original_period: str
    rate_to_pln: Decimal

    @property
    def best_amount(self) -> int | None:
        if self.max_pln_month is not None:
            return self.max_pln_month
        return self.min_pln_month


@dataclass(frozen=True)
class JobOffer:
    source: str
    external_id: str
    url: str
    title: str
    company: str
    seniority: Seniority
    work_mode: WorkMode
    locations: tuple[str, ...]
    skills: tuple[Skill, ...]
    salaries: tuple[Salary, ...]
    published_at: datetime | None
    source_expires_at: datetime | None
    description: str | None
    raw: Mapping[str, Any]
