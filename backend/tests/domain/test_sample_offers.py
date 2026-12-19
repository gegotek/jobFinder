import pytest

from app.domain.profile import normalized_profile
from app.domain.scoring import score
from app.infrastructure.providers.import_file import MockProvider
from app.settings import ROOT_DIR
from tests.builders import DEFAULT_PROFILE

SAMPLE = ROOT_DIR / "data" / "sample_jobs.json"

# Totals and criterion points from the M1 prototype, checked against the domain rules.
EXPECTED = {
    "sample-001": (100, 35, 25, 20, 15, 5),
    "other-7781": (100, 35, 25, 20, 15, 5),
    "sample-002": (83, 17.5, 25, 20, 15, 5),
    "other-7790": (73, 17.5, 15, 20, 15, 5),
    "sample-003": (90, 24.5, 25, 20, 15, 5),
    "sample-004": (33, 17.5, 0, 1.33, 9, 5),
    "sample-005": (25, 0, 15, 10, 0, 0),
    "sample-006": (0,),
    "sample-007": (90, 35, 15, 20, 15, 5),
    "sample-008": (35, 0, 15, 20, 0, 0),
    "sample-009": (48, 28, 0, 0, 15, 5),
    "sample-010": (83, 35, 25, 10, 7.5, 5),
    "sample-011": (67, 12.25, 15, 20, 15, 5),
    "sample-012": (73, 28, 15, 10, 15, 5),
    "sample-013": (83, 28, 15, 20, 15, 5),
}


@pytest.mark.parametrize("external_id", list(EXPECTED))
def test_sample_offer_matches_the_acceptance_score(external_id: str) -> None:
    provider = MockProvider(SAMPLE)
    normalized = [provider.normalize(raw) for raw in provider.fetch().offers]
    offers = {offer.external_id: offer for offer in normalized}
    result = score(offers[external_id], normalized_profile(DEFAULT_PROFILE))
    expected = EXPECTED[external_id]

    assert result.total == expected[0]
    if external_id == "sample-006":
        assert [item.criterion for item in result.breakdown] == ["exclusion"]
        assert result.breakdown[0].reason.startswith("excluded")
        return
    assert tuple(item.points for item in result.breakdown) == expected[1:]
