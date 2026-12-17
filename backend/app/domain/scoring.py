from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

from app.domain.normalization import company_norm, fold_text
from app.domain.offer import ContractType, JobOffer, Salary, Seniority, SkillLevel, WorkMode
from app.domain.profile import Profile

SCORING_VERSION = "1"


@dataclass(frozen=True)
class CriterionScore:
    criterion: str
    points: float
    max: int
    reason: str


@dataclass(frozen=True)
class Score:
    total: int
    version: str
    breakdown: tuple[CriterionScore, ...]


def score(offer: JobOffer, profile: Profile) -> Score:
    excluded = _exclusion_reason(offer, profile)
    if excluded is not None:
        return Score(
            0,
            SCORING_VERSION,
            (CriterionScore("exclusion", 0, 0, excluded),),
        )

    parts = (
        _technology(offer, profile),
        _role(offer, profile),
        _salary(offer, profile),
        _work_mode(offer, profile),
        _location(offer, profile),
    )
    exact = sum((fraction * weight for fraction, weight, _, _ in parts), start=Fraction(0))
    breakdown = tuple(
        CriterionScore(name, _points(fraction, weight), weight, reason)
        for fraction, weight, name, reason in parts
    )
    return Score(_whole(exact), SCORING_VERSION, breakdown)


def _exclusion_reason(offer: JobOffer, profile: Profile) -> str | None:
    company = company_norm(offer.company)
    for excluded in profile.excluded_companies:
        if company and company_norm(excluded) == company:
            return f"excluded: company {company}"
    for keyword in profile.excluded_keywords:
        if keyword and _phrase_in(keyword, offer.title):
            return f"excluded: {keyword}"
    return None


def _technology(offer: JobOffer, profile: Profile) -> tuple[Fraction, int, str, str]:
    weight = profile.weights.technology
    required = [skill.name for skill in offer.skills if skill.level is SkillLevel.REQUIRED]
    avoided = next((name for name in required if name in profile.avoid_skills), None)
    if avoided is not None:
        return Fraction(0), weight, "technology", f"avoided required skill {avoided}"
    known_to_profile = set(profile.required_skills) | set(profile.nice_skills)
    offer_names = {skill.name for skill in offer.skills}
    if required:
        known = [name for name in required if name in known_to_profile]
        missing = [name for name in required if name not in known_to_profile]
        coverage = Fraction(len(known), len(required))
        missing_text = f" (missing {', '.join(missing)})" if missing else ""
        coverage_reason = f"required skills known {len(known)}/{len(required)}{missing_text}"
    else:
        coverage = Fraction(1, 2)
        coverage_reason = "no required skills"
    if profile.required_skills:
        hit = sum(name in offer_names for name in profile.required_skills)
        core = Fraction(hit, len(profile.required_skills))
        core_reason = f"profile core skills {hit}/{len(profile.required_skills)}"
    else:
        core = Fraction(1, 2)
        core_reason = "no profile core skills"
    fraction = Fraction(3, 5) * coverage + Fraction(2, 5) * core
    return fraction, weight, "technology", f"{coverage_reason}; {core_reason}"


def _role(offer: JobOffer, profile: Profile) -> tuple[Fraction, int, str, str]:
    weight = profile.weights.role_seniority
    seniority_matches = (
        offer.seniority is not Seniority.UNKNOWN and offer.seniority in profile.seniority
    )
    matched_role = next(
        (role for role in profile.target_roles if role and _phrase_in(role, offer.title)),
        None,
    )
    if seniority_matches and matched_role is not None:
        fraction = Fraction(1)
        reason = f"seniority {offer.seniority.value} in profile; title contains '{matched_role}'"
    elif seniority_matches:
        fraction = Fraction(3, 5)
        reason = f"seniority {offer.seniority.value} in profile"
    elif matched_role is not None:
        fraction = Fraction(3, 5)
        reason = f"title contains '{matched_role}'"
    else:
        fraction = Fraction(0)
        reason = "seniority and role do not match"
    return fraction, weight, "role_seniority", reason


def _salary(offer: JobOffer, profile: Profile) -> tuple[Fraction, int, str, str]:
    weight = profile.weights.salary
    if profile.min_salary_pln_month is None:
        return Fraction(1), weight, "salary", "no salary minimum"
    chosen = _best_salary(offer, profile)
    if chosen is None:
        return Fraction(1, 2), weight, "salary", "no eligible salary"
    amount = _amount(chosen)
    assert amount is not None
    minimum = profile.min_salary_pln_month
    if amount >= minimum:
        fraction = Fraction(1)
    elif amount * 10 <= minimum * 7:
        fraction = Fraction(0)
    else:
        fraction = Fraction(amount * 10 - minimum * 7, minimum * 3)
    return fraction, weight, "salary", _salary_reason(chosen, amount, minimum, profile, fraction)


def _work_mode(offer: JobOffer, profile: Profile) -> tuple[Fraction, int, str, str]:
    weight = profile.weights.work_mode
    matches = _city_matches(offer, profile)
    if offer.work_mode is WorkMode.REMOTE:
        if profile.remote_ok:
            return Fraction(1), weight, "work_mode", "remote"
        return Fraction(0), weight, "work_mode", "remote not accepted"
    if offer.work_mode is WorkMode.UNKNOWN:
        return Fraction(1, 2), weight, "work_mode", "unknown work mode"
    if not offer.locations:
        return Fraction(1, 2), weight, "work_mode", "no cities"
    if offer.work_mode is WorkMode.HYBRID:
        if matches:
            return Fraction(3, 5), weight, "work_mode", "hybrid in a profile city"
        return Fraction(0), weight, "work_mode", "hybrid outside profile cities"
    if matches:
        return Fraction(1), weight, "work_mode", "on-site in a profile city"
    return Fraction(0), weight, "work_mode", "on-site outside profile cities"


def _location(offer: JobOffer, profile: Profile) -> tuple[Fraction, int, str, str]:
    weight = profile.weights.location
    if offer.work_mode is WorkMode.REMOTE:
        return Fraction(1), weight, "location", "remote (neutral)"
    if not offer.locations:
        return Fraction(1, 2), weight, "location", "no cities"
    if _city_matches(offer, profile):
        return Fraction(1), weight, "location", "city matches"
    return Fraction(0), weight, "location", "no city matches"


def _best_salary(offer: JobOffer, profile: Profile) -> Salary | None:
    eligible = [item for item in offer.salaries if _is_eligible(item, profile)]
    if not eligible:
        return None
    best = max(_amount(item) or 0 for item in eligible)
    tied = [item for item in eligible if _amount(item) == best]
    for item in tied:
        if item.contract is profile.preferred_contract:
            return item
    return tied[0]


def _is_eligible(salary: Salary, profile: Profile) -> bool:
    if _amount(salary) is None:
        return False
    if salary.contract in (ContractType.MANDATE, ContractType.OTHER):
        return False
    if profile.preferred_contract is ContractType.EMPLOYMENT:
        return salary.contract is ContractType.EMPLOYMENT
    return salary.contract in (ContractType.B2B, ContractType.EMPLOYMENT)


def _amount(salary: Salary) -> int | None:
    if salary.max_pln_month is not None:
        return salary.max_pln_month
    return salary.min_pln_month


def _salary_reason(
    salary: Salary,
    amount: int,
    minimum: int,
    profile: Profile,
    fraction: Fraction,
) -> str:
    kind = "max" if salary.max_pln_month is not None else "min"
    if (
        salary.contract is ContractType.EMPLOYMENT
        and profile.preferred_contract is ContractType.B2B
    ):
        label = f"employment {kind} {amount} (gross, 1:1)"
    else:
        label = f"{salary.contract.value} {kind} {amount}"
    if fraction == 1:
        return f"{label} ≥ {minimum}"
    if fraction == 0:
        return f"{label} ≤ 70% of {minimum}"
    return f"{label} is between 70% and {minimum}"


def _city_matches(offer: JobOffer, profile: Profile) -> bool:
    return bool(set(offer.locations) & set(profile.locations))


def _phrase_in(phrase: str, text: str) -> bool:
    folded_text = " ".join(fold_text(text).split())
    folded_phrase = " ".join(fold_text(phrase).split())
    if not folded_phrase:
        return False
    start = 0
    while True:
        index = folded_text.find(folded_phrase, start)
        if index < 0:
            return False
        end = index + len(folded_phrase)
        left_ok = index == 0 or not _is_word_char(folded_text[index - 1])
        right_ok = end == len(folded_text) or not _blocks_on_the_right(folded_text[end])
        if left_ok and right_ok:
            return True
        start = index + 1


def _is_word_char(char: str) -> bool:
    return char.isalnum() or char == "_"


def _blocks_on_the_right(char: str) -> bool:
    return _is_word_char(char) or char in "+#"


def _points(fraction: Fraction, weight: int) -> float:
    return float(_quantize(fraction * weight, Decimal("0.01")))


def _whole(value: Fraction) -> int:
    return int(_quantize(value, Decimal(1)))


def _quantize(value: Fraction, unit: Decimal) -> Decimal:
    decimal = Decimal(value.numerator) / Decimal(value.denominator)
    return decimal.quantize(unit, rounding=ROUND_HALF_UP)
