import unicodedata

from hypothesis import assume, given, settings
from hypothesis import strategies as st

from app.domain.deduplication import (
    MATCH_KEY_VERSION,
    group_key,
    group_seniority,
    grouping_seniority,
    match_key,
)
from app.domain.normalization import fold_text
from app.domain.offer import Seniority, WorkMode

SAMPLE_001 = "f47832727467c6dc67b5783beb71953e8375aac9"
_LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ" + "ąćęłńóśźżĄĆĘŁŃÓŚŹŻ"
_FORBIDDEN = frozenset(
    {
        "intern",
        "junior",
        "mid",
        "regular",
        "senior",
        "staff",
        "lead",
        "principal",
        "expert",
        "gmbh",
        "ltd",
        "inc",
        "psa",
        "spk",
        "spzoo",
    }
)


def test_version_starts_at_one() -> None:
    assert MATCH_KEY_VERSION == "1"


def test_sample_001_has_the_golden_match_key() -> None:
    key = match_key(
        "Northwind Robotics Sp. z o.o.",
        "C++ Technical Lead",
        WorkMode.REMOTE,
        ["Warszawa"],
    )

    assert key == SAMPLE_001


def test_cross_source_pairs_share_a_match_key() -> None:
    sample_001 = match_key(
        "Northwind Robotics Sp. z o.o.",
        "C++ Technical Lead",
        WorkMode.REMOTE,
        ["Warszawa"],
    )
    other_7781 = match_key(
        "Northwind Robotics",
        "Technical Lead C++ (m/f)",
        WorkMode.REMOTE,
        ["Warsaw"],
    )
    sample_002 = match_key(
        "Contoso Medical Systems S.A.",
        "Senior C++ Software Engineer",
        WorkMode.REMOTE,
        ["Kraków", "Wrocław"],
    )
    other_7790 = match_key(
        "Contoso Medical Systems",
        "C++ Software Engineer",
        WorkMode.REMOTE,
        ["Kraków"],
    )

    assert sample_001 == other_7781
    assert sample_002 == other_7790


def test_legal_suffixes_do_not_change_the_company() -> None:
    pairs = [
        ("XTB S.A.", "XTB"),
        ("PEOPLEMORE P.S.A.", "Peoplemore"),
        ("VALORA OUTCOMES  SP. Z O.O.", "Valora Outcomes"),
        ("N7 Space Sp. z o. o. sp. k.", "N7 Space"),
        ("Foo, Inc.", "Foo"),
        ("Acme GmbH", "Acme"),
        ("Acme Ltd.", "Acme"),
    ]
    for left, right in pairs:
        assert match_key(left, "C++ Developer", WorkMode.REMOTE, []) == match_key(
            right, "C++ Developer", WorkMode.REMOTE, []
        )


def test_visa_is_unchanged_and_a_name_that_is_only_a_suffix_is_kept() -> None:
    visa = match_key("VISA", "Developer", WorkMode.REMOTE, [])
    only_suffix = match_key("S.A.", "Developer", WorkMode.REMOTE, [])
    other_suffix = match_key("GmbH", "Developer", WorkMode.REMOTE, [])

    assert visa != match_key("VI", "Developer", WorkMode.REMOTE, [])
    assert only_suffix == match_key("s.a.", "Developer", WorkMode.REMOTE, [])
    assert only_suffix != other_suffix


def test_suffixes_are_not_cut_out_of_a_word() -> None:
    assert match_key("Zinc", "Developer", WorkMode.REMOTE, []) != match_key(
        "Z", "Developer", WorkMode.REMOTE, []
    )


def test_technology_tokens_stay_distinct() -> None:
    keys = {
        match_key("Acme", title, WorkMode.REMOTE, [])
        for title in ("C++ Developer", "C# Developer", "C Developer")
    }

    assert len(keys) == 3


def test_onsite_cities_and_work_mode_change_the_key() -> None:
    krakow = match_key("Acme", "C++ Developer", WorkMode.ONSITE, ["Kraków"])
    gdansk = match_key("Acme", "C++ Developer", WorkMode.ONSITE, ["Gdańsk"])
    remote = match_key("Acme", "C++ Developer", WorkMode.REMOTE, ["Kraków"])

    assert krakow != gdansk
    assert krakow != remote


def test_gender_tag_and_seniority_word_do_not_change_the_title() -> None:
    plain = match_key("Acme", "Fullstack Developer", WorkMode.REMOTE, [])
    tagged = match_key("Acme", "Senior Fullstack Developer (K/M/D)", WorkMode.REMOTE, [])

    assert plain == tagged


def test_onsite_warsaw_and_warszawa_share_a_match_key() -> None:
    warsaw = match_key("Acme", "C++ Developer", WorkMode.ONSITE, ["Warsaw"])
    warszawa = match_key("Acme", "C++ Developer", WorkMode.ONSITE, ["Warszawa"])

    assert warsaw == warszawa


def test_onsite_city_order_does_not_matter() -> None:
    forward = match_key("Acme", "C++ Developer", WorkMode.ONSITE, ["Kraków", "Gdańsk"])
    backward = match_key("Acme", "C++ Developer", WorkMode.ONSITE, ["Gdańsk", "Kraków"])

    assert forward == backward


def test_title_level_splits_groups_when_the_board_published_one_seniority() -> None:
    company = "Fictional Vision Labs"
    senior_title = "Senior Developer – Computer Vision & Edge AI"
    lead_title = "Lead Developer – Computer Vision & Edge AI"
    shared = match_key(company, senior_title, WorkMode.REMOTE, [])

    assert shared == match_key(company, lead_title, WorkMode.REMOTE, [])
    senior_group = group_key(shared, grouping_seniority(Seniority.SENIOR, senior_title))
    lead_group = group_key(shared, grouping_seniority(Seniority.SENIOR, lead_title))
    assert senior_group != lead_group


def test_grouping_seniority_uses_the_field_when_the_title_names_no_level() -> None:
    assert grouping_seniority(Seniority.SENIOR, "C++ Developer") is Seniority.SENIOR
    assert grouping_seniority(Seniority.UNKNOWN, "Middleware Engineer") is Seniority.UNKNOWN


def test_the_same_lead_title_groups_together_whatever_the_board_published() -> None:
    title = "Lead C++ Developer"
    key = match_key("Acme", title, WorkMode.REMOTE, [])
    as_senior = group_key(key, grouping_seniority(Seniority.SENIOR, title))
    as_lead = group_key(key, grouping_seniority(Seniority.LEAD, title))

    assert as_senior == as_lead
    assert as_senior == f"{key}:lead"


def test_group_seniority_keeps_a_known_level_and_adopts_a_single_other_one() -> None:
    assert group_seniority(Seniority.SENIOR, [Seniority.LEAD]) is Seniority.SENIOR
    assert group_seniority(Seniority.UNKNOWN, [Seniority.LEAD, Seniority.LEAD]) is Seniority.LEAD
    assert group_seniority(Seniority.UNKNOWN, [Seniority.UNKNOWN]) is Seniority.UNKNOWN
    assert group_seniority(Seniority.UNKNOWN, []) is Seniority.UNKNOWN
    assert (
        group_seniority(Seniority.UNKNOWN, [Seniority.LEAD, Seniority.SENIOR]) is Seniority.UNKNOWN
    )


def test_an_offer_with_no_cities_does_not_match_a_remote_offer() -> None:
    onsite = match_key("Acme", "C++ Developer", WorkMode.ONSITE, [])
    remote = match_key("Acme", "C++ Developer", WorkMode.REMOTE, [])

    assert onsite != remote


_word = st.text(alphabet=_LETTERS, min_size=4, max_size=12).filter(
    lambda word: fold_text(word) not in _FORBIDDEN
)


@settings(max_examples=40, deadline=None)
@given(
    company=_word,
    title_words=st.lists(_word, min_size=1, max_size=4, unique_by=fold_text),
)
def test_match_key_ignores_case_marks_space_suffix_gender_and_order(
    company: str, title_words: list[str]
) -> None:
    title = " ".join(title_words)
    base = match_key(company, title, WorkMode.REMOTE, [])

    assert base == match_key(company.upper(), title.upper(), WorkMode.REMOTE, [])
    assert base == match_key(_drop_marks(company), _drop_marks(title), WorkMode.REMOTE, [])
    assert base == match_key(f"  {company}  ", f"  {'  '.join(title_words)}  ", WorkMode.REMOTE, [])
    assert base == match_key(f"{company} Sp. z o.o.", title, WorkMode.REMOTE, [])
    assert base == match_key(company, f"{title} (K/M/D)", WorkMode.REMOTE, [])
    assert base == match_key(company, " ".join(reversed(title_words)), WorkMode.REMOTE, [])


@settings(max_examples=30, deadline=None)
@given(
    company=_word,
    title=_word,
    cities=st.lists(_word, max_size=3),
    others=st.lists(_word, max_size=3),
)
def test_remote_match_key_ignores_cities(
    company: str, title: str, cities: list[str], others: list[str]
) -> None:
    assert match_key(company, title, WorkMode.REMOTE, cities) == match_key(
        company, title, WorkMode.REMOTE, others
    )


@settings(max_examples=30, deadline=None)
@given(
    company=_word,
    title_words=st.lists(_word, min_size=1, max_size=3, unique_by=fold_text),
    extra=_word,
)
def test_a_new_title_word_changes_the_match_key(
    company: str, title_words: list[str], extra: str
) -> None:
    assume(fold_text(extra) not in {fold_text(word) for word in title_words})
    title = " ".join(title_words)

    assert match_key(company, title, WorkMode.REMOTE, []) != match_key(
        company, f"{title} {extra}", WorkMode.REMOTE, []
    )


@settings(max_examples=30, deadline=None)
@given(company=_word, other=_word, title=_word)
def test_a_different_company_word_changes_the_match_key(
    company: str, other: str, title: str
) -> None:
    assume(fold_text(company) != fold_text(other))

    assert match_key(company, title, WorkMode.REMOTE, []) != match_key(
        other, title, WorkMode.REMOTE, []
    )


@settings(max_examples=40, deadline=None)
@given(levels=st.lists(st.sampled_from(list(Seniority)), min_size=1, max_size=6))
def test_a_group_never_holds_two_known_seniorities(levels: list[Seniority]) -> None:
    buckets: dict[Seniority, set[Seniority]] = {}
    for index, own in enumerate(levels):
        others = [level for other_index, level in enumerate(levels) if other_index != index]
        resolved = group_seniority(own, others)
        buckets.setdefault(resolved, set()).add(own)

    for members in buckets.values():
        known = {level for level in members if level is not Seniority.UNKNOWN}
        assert len(known) <= 1


def _drop_marks(text: str) -> str:
    replaced = text.replace("Ł", "L").replace("ł", "l")
    decomposed = unicodedata.normalize("NFD", replaced)
    return "".join(char for char in decomposed if unicodedata.category(char) != "Mn")
