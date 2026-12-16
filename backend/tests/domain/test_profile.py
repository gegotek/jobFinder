import pytest

from app.domain.offer import ContractType, Seniority
from app.domain.profile import Profile, Weights


def test_default_weights_match_the_scoring_rule() -> None:
    weights = Weights()

    assert (
        weights.technology,
        weights.role_seniority,
        weights.salary,
        weights.work_mode,
        weights.location,
    ) == (35, 25, 20, 15, 5)


def test_weights_reject_a_negative_value() -> None:
    with pytest.raises(ValueError):
        Weights(technology=-1, role_seniority=26)


def test_weights_must_sum_to_100() -> None:
    with pytest.raises(ValueError):
        Weights(technology=34)


def test_profile_accepts_only_b2b_or_employment() -> None:
    profile(ContractType.B2B)
    profile(ContractType.EMPLOYMENT)
    with pytest.raises(ValueError):
        profile(ContractType.MANDATE)
    with pytest.raises(ValueError):
        profile(ContractType.OTHER)


def profile(preferred_contract: ContractType) -> Profile:
    return Profile(
        required_skills=(),
        nice_skills=(),
        avoid_skills=(),
        target_roles=(),
        seniority=(Seniority.SENIOR,),
        min_salary_pln_month=None,
        preferred_contract=preferred_contract,
        remote_ok=True,
        locations=(),
        excluded_companies=(),
        excluded_keywords=(),
        weights=Weights(),
    )
