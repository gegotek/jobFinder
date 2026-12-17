import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import replace
from decimal import ROUND_HALF_UP, Decimal
from urllib.parse import urlsplit, urlunsplit

from app.domain.offer import ContractType, JobOffer, Salary, Seniority, Skill, SkillLevel

_TITLE_SEPARATORS = frozenset(" /,|()-\u2013")
_GENDER_TAG = re.compile(r"\((?:[mfkwdxn]/)+[mfkwdxn]\)")
_TITLE_LEVELS: tuple[tuple[tuple[str, ...], Seniority], ...] = (
    (("principal",), Seniority.PRINCIPAL),
    (("architect",), Seniority.PRINCIPAL),
    (("lead",), Seniority.LEAD),
    (("tech", "lead"), Seniority.LEAD),
    (("staff",), Seniority.LEAD),
    (("senior",), Seniority.SENIOR),
    (("mid",), Seniority.MID),
    (("regular",), Seniority.MID),
    (("junior",), Seniority.JUNIOR),
)

_SKILL_ALIASES = {
    "cpp": "c++",
    "golang": "go",
    "k8s": "kubernetes",
    "js": "javascript",
    "c/c++": "c++",
    "amazon aws": "aws",
    "ms azure": "azure",
}
_CITY_ALIASES = {"warsaw": "warszawa"}
_COMPANY_SUFFIXES = (
    re.compile(r"[\s,]+sp\.?\s*z\.?\s*o\.?\s*o\.?\s*$"),
    re.compile(r"[\s,]+p\.?\s*s\.?\s*a\.?\s*$"),
    re.compile(r"[\s,]+s\.?\s*a\.?\s*$"),
    re.compile(r"[\s,]+g\.?\s*m\.?\s*b\.?\s*h\.?\s*$"),
    re.compile(r"[\s,]+l\.?\s*t\.?\s*d\.?\s*$"),
    re.compile(r"[\s,]+i\.?\s*n\.?\s*c\.?\s*$"),
    re.compile(r"[\s,]+sp\.?\s*k\.?\s*$"),
)

_PERIOD_FACTOR = {
    "hour": Decimal(168),
    "month": Decimal(1),
    "year": Decimal(1) / Decimal(12),
}


class UnknownCurrencyError(ValueError):
    def __init__(self, currency: str) -> None:
        super().__init__(f"unknown currency {currency}")


def fold_text(text: str) -> str:
    replaced = text.replace("Ł", "L").replace("ł", "l")
    decomposed = unicodedata.normalize("NFD", replaced)
    without_marks = "".join(char for char in decomposed if unicodedata.category(char) != "Mn")
    return without_marks.lower()


def company_norm(company: str) -> str:
    current = " ".join(fold_text(company).split())
    removed = True
    while removed:
        removed = False
        for pattern in _COMPANY_SUFFIXES:
            updated = " ".join(pattern.sub("", current).split()).strip(" ,")
            if updated and updated != current:
                current = updated
                removed = True
                break
    return current


def normalize_skill_name(name: str) -> str:
    lowered = " ".join(name.lower().split())
    return _SKILL_ALIASES.get(lowered, lowered)


def normalize_skills(skills: Iterable[Skill]) -> tuple[Skill, ...]:
    order: list[str] = []
    levels: dict[str, SkillLevel] = {}
    for skill in skills:
        name = normalize_skill_name(skill.name)
        if name not in levels:
            order.append(name)
            levels[name] = skill.level
        elif skill.level is SkillLevel.REQUIRED:
            levels[name] = SkillLevel.REQUIRED
    return tuple(Skill(name, levels[name]) for name in order)


def normalize_city(city: str) -> str:
    folded = " ".join(fold_text(city).split())
    return _CITY_ALIASES.get(folded, folded)


def title_tokens(title: str) -> tuple[str, ...]:
    folded = _GENDER_TAG.sub(" ", fold_text(title))
    tokens: list[str] = []
    current: list[str] = []
    for char in folded:
        if char.isspace() or char in _TITLE_SEPARATORS:
            if current:
                tokens.append("".join(current))
                current = []
        else:
            current.append(char)
    if current:
        tokens.append("".join(current))
    return tuple(tokens)


def title_seniority(title: str) -> Seniority:
    tokens = title_tokens(title)
    for phrase, level in _TITLE_LEVELS:
        width = len(phrase)
        for start in range(len(tokens) - width + 1):
            if tuple(tokens[start : start + width]) == phrase:
                return level
    return Seniority.UNKNOWN


def resolve_seniority(published: Seniority, title: str) -> Seniority:
    if published is not Seniority.UNKNOWN:
        return published
    return title_seniority(title)


def normalize_cities(cities: Iterable[str]) -> tuple[str, ...]:
    seen: dict[str, None] = {}
    for city in cities:
        name = normalize_city(city)
        if name:
            seen.setdefault(name, None)
    return tuple(seen)


def to_pln_month(amount: Decimal, period: str, rate_to_pln: Decimal) -> int:
    value = amount * rate_to_pln * _PERIOD_FACTOR[period]
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def normalize_salary(
    contract: ContractType,
    minimum: Decimal | int | None,
    maximum: Decimal | int | None,
    currency: str,
    period: str,
    gross: bool | None,
    rates: Mapping[str, Decimal],
) -> Salary:
    code = currency.strip().upper()
    rate = _rate_to_pln(code, rates)
    return Salary(
        contract=contract,
        min_pln_month=_convert(minimum, period, rate),
        max_pln_month=_convert(maximum, period, rate),
        gross=gross,
        original_currency=code,
        original_period=period,
        rate_to_pln=rate,
    )


def search_text(title: str, company: str, skills: Iterable[Skill]) -> str:
    parts = [fold_text(title), fold_text(company)]
    parts.extend(fold_text(skill.name) for skill in skills)
    return " ".join(parts)


def same_content(a: JobOffer, b: JobOffer) -> bool:
    return _comparable(a) == _comparable(b)


def _comparable(offer: JobOffer) -> JobOffer:
    return replace(offer, url=_url_without_query(offer.url), raw={})


def _url_without_query(url: str) -> str:
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", parts.fragment))


def one_salary_per_contract(salaries: Iterable[Salary]) -> tuple[Salary, ...]:
    chosen: dict[ContractType, Salary] = {}
    order: list[ContractType] = []
    for item in salaries:
        current = chosen.get(item.contract)
        if current is None:
            order.append(item.contract)
            chosen[item.contract] = item
        elif _beats(item, current):
            chosen[item.contract] = item
    return tuple(chosen[contract] for contract in order)


def _rate_to_pln(currency: str, rates: Mapping[str, Decimal]) -> Decimal:
    if currency == "PLN":
        return Decimal(1)
    table = {key.upper(): value for key, value in rates.items()}
    try:
        return table[currency]
    except KeyError:
        raise UnknownCurrencyError(currency) from None


def _convert(amount: Decimal | int | None, period: str, rate: Decimal) -> int | None:
    if amount is None:
        return None
    return to_pln_month(Decimal(amount), period, rate)


def _representative_amount(salary: Salary) -> int | None:
    if salary.max_pln_month is not None:
        return salary.max_pln_month
    return salary.min_pln_month


def _beats(candidate: Salary, current: Salary) -> bool:
    candidate_amount = _representative_amount(candidate)
    current_amount = _representative_amount(current)
    if candidate_amount is None:
        return False
    if current_amount is None:
        return True
    return candidate_amount > current_amount
