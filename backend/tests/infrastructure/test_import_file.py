import json
from decimal import Decimal
from pathlib import Path

import jsonschema
import pytest

from app.application.ports import ImportFileError, ImportPathError, RecordError
from app.domain.offer import JobOffer
from app.infrastructure.providers.import_file import (
    ImportFileModel,
    JsonProvider,
    resolve_import_file,
)
from app.settings import ROOT_DIR

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "import_file"
JJIT_EXPORT = FIXTURES.parent / "jjit_mcp" / "export.json"
RATES = {"EUR": Decimal("4.30"), "USD": Decimal("3.70")}
SCHEMA = json.loads((ROOT_DIR / "docs" / "import-schema.json").read_text(encoding="utf-8"))
VALIDATOR = jsonschema.Draft202012Validator(
    SCHEMA, format_checker=jsonschema.Draft202012Validator.FORMAT_CHECKER
)


def test_golden_import_normalizes_currency_period_and_hidden_salary() -> None:
    path = FIXTURES / "currency.json"
    provider = JsonProvider(path, rates=RATES)

    batch = provider.fetch()
    offer = provider.normalize(batch.offers[0])

    assert batch.snapshot is False
    assert offer.raw == json.loads(path.read_text(encoding="utf-8"))["offers"][0]
    assert _public(offer) == json.loads(
        (FIXTURES / "currency.expected.json").read_text(encoding="utf-8")
    )


def test_golden_jjit_export_normalizes_every_offer() -> None:
    provider = JsonProvider(JJIT_EXPORT, rates=RATES)

    batch = provider.fetch()
    offers = [provider.normalize(raw) for raw in batch.offers]
    expected = json.loads(JJIT_EXPORT.with_suffix(".expected.json").read_text(encoding="utf-8"))

    assert batch.snapshot is False
    assert [_public(offer) for offer in offers] == expected


def test_model_and_schema_accept_the_jjit_export() -> None:
    document = json.loads(JJIT_EXPORT.read_text(encoding="utf-8"))

    assert _model_accepts(document)
    assert _schema_accepts(document)


def test_a_record_error_lists_every_invalid_field(tmp_path: Path) -> None:
    provider = _provider(tmp_path, [_offer(company="", seniority="guru")])

    with pytest.raises(RecordError) as caught:
        provider.normalize(provider.fetch().offers[0])

    message = str(caught.value)
    assert "company" in message
    assert "seniority" in message


def test_an_amount_over_the_limit_is_a_record_error(tmp_path: Path) -> None:
    provider = _provider(
        tmp_path,
        [
            _offer(
                salaries=[
                    {"contract": "b2b", "min": 1_000_000_001, "currency": "PLN", "period": "month"}
                ]
            )
        ],
    )

    with pytest.raises(RecordError, match="too large"):
        provider.normalize(provider.fetch().offers[0])


def test_a_nan_amount_is_a_record_error(tmp_path: Path) -> None:
    path = tmp_path / "jobs.json"
    path.write_text(
        '{"schema_version": "1", "source": "sample", "offers": ['
        '{"external_id": "a", "title": "Dev", "company": "Acme",'
        ' "salaries": [{"contract": "b2b", "min": NaN, "currency": "PLN", "period": "month"}]}]}',
        encoding="utf-8",
    )
    provider = JsonProvider(path, rates=RATES)

    with pytest.raises(RecordError):
        provider.normalize(provider.fetch().offers[0])


def test_a_blank_title_or_company_is_a_record_error(tmp_path: Path) -> None:
    for changes in ({"title": "   "}, {"company": "   "}):
        provider = _provider(tmp_path, [_offer(**changes)])
        with pytest.raises(RecordError, match="non-space"):
            provider.normalize(provider.fetch().offers[0])


def test_unknown_currency_is_a_record_error(tmp_path: Path) -> None:
    provider = _provider(
        tmp_path,
        [_offer(salaries=[{"contract": "b2b", "currency": "CHF", "period": "month"}])],
    )

    with pytest.raises(RecordError):
        provider.normalize(provider.fetch().offers[0])


def test_empty_company_is_a_record_error(tmp_path: Path) -> None:
    provider = _provider(tmp_path, [_offer(company="")])

    with pytest.raises(RecordError):
        provider.normalize(provider.fetch().offers[0])


def test_invalid_url_is_a_record_error(tmp_path: Path) -> None:
    provider = _provider(tmp_path, [_offer(url="http://[")])

    with pytest.raises(RecordError):
        provider.normalize(provider.fetch().offers[0])


def test_non_object_record_is_a_record_error(tmp_path: Path) -> None:
    provider = _provider(tmp_path, ["nope", _offer()])
    batch = provider.fetch()

    with pytest.raises(RecordError):
        provider.normalize(batch.offers[0])
    assert provider.normalize(batch.offers[1]).external_id == "a"
    assert batch.offers[0].source is None
    assert batch.offers[0].external_id is None


def test_bom_and_bad_envelope(tmp_path: Path) -> None:
    path = tmp_path / "jobs.json"
    path.write_bytes(b"\xef\xbb\xbf" + json.dumps(_valid_file()).encode())
    assert len(JsonProvider(path, rates=RATES).fetch().offers) == 1

    path.write_text("{", encoding="utf-8")
    with pytest.raises(ImportFileError):
        JsonProvider(path, rates=RATES).fetch()

    path.write_text(
        json.dumps({"schema_version": "2", "source": "sample", "offers": []}),
        encoding="utf-8",
    )
    with pytest.raises(ImportFileError):
        JsonProvider(path, rates=RATES).fetch()


def test_path_escape_and_symlink_are_rejected(tmp_path: Path) -> None:
    imports = tmp_path / "imports"
    imports.mkdir()
    outside = tmp_path / "secret.json"
    outside.write_text("{}", encoding="utf-8")
    (imports / "link.json").symlink_to(outside)

    with pytest.raises(ImportPathError):
        resolve_import_file(imports, "../secret.json")
    with pytest.raises(ImportPathError):
        resolve_import_file(imports, "link.json")


def _provider(tmp_path: Path, offers: list[object]) -> JsonProvider:
    path = tmp_path / "jobs.json"
    path.write_text(
        json.dumps({"schema_version": "1", "source": "sample", "offers": offers}),
        encoding="utf-8",
    )
    return JsonProvider(path, rates=RATES)


def _offer(**changes: object) -> dict[str, object]:
    offer: dict[str, object] = {
        "external_id": "a",
        "title": "Dev",
        "company": "Acme",
        "url": "https://example.com/a",
    }
    offer.update(changes)
    return offer


def _valid_file(
    offer: dict[str, object] | None = None,
    extra: bool = False,
    snapshot: bool = False,
) -> dict[str, object]:
    body = _offer()
    if offer:
        body.update(offer)
    document: dict[str, object] = {
        "schema_version": "1",
        "source": "sample",
        "snapshot": snapshot,
        "offers": [body],
    }
    if extra:
        document["notes"] = "nope"
    return document


def _model_accepts(document: dict[str, object]) -> bool:
    try:
        ImportFileModel.model_validate(document)
    except Exception:
        return False
    return True


def _schema_accepts(document: dict[str, object]) -> bool:
    return not list(VALIDATOR.iter_errors(document))


@pytest.mark.parametrize("document", [_valid_file(), _valid_file(snapshot=True)])
def test_model_and_schema_accept_the_same_valid_documents(document: dict[str, object]) -> None:
    assert _model_accepts(document)
    assert _schema_accepts(document)


@pytest.mark.parametrize(
    "document",
    [
        _valid_file(extra=True),
        _valid_file(offer={"seniority": "guru"}),
        _valid_file(
            offer={
                "salaries": [
                    {"contract": "b2b", "min": "1000", "currency": "PLN", "period": "month"}
                ]
            }
        ),
        _valid_file(offer={"published_at": "2026-12-01T10:00:00"}),
        _valid_file(offer={"seniority": None}),
        _valid_file(offer={"url": None}),
        _valid_file(offer={"work_mode": None}),
        _valid_file(offer={"description": None}),
        _valid_file(offer={"published_at": None}),
        _valid_file(
            offer={
                "salaries": [
                    {"contract": "b2b", "gross": None, "currency": "PLN", "period": "month"}
                ]
            }
        ),
        _valid_file(offer={"published_at": 1733000000}),
        _valid_file(offer={"published_at": "2026-12-01 10:00:00Z"}),
    ],
    ids=[
        "unknown-field",
        "bad-enum",
        "number-as-text",
        "date-without-timezone",
        "null-seniority",
        "null-url",
        "null-work-mode",
        "null-description",
        "null-published-at",
        "null-gross",
        "date-as-number",
        "date-with-space",
    ],
)
def test_model_and_schema_reject_the_same_invalid_documents(document: dict[str, object]) -> None:
    assert not _model_accepts(document)
    assert not _schema_accepts(document)


def _public(offer: JobOffer) -> dict[str, object]:
    return {
        "source": offer.source,
        "external_id": offer.external_id,
        "url": offer.url,
        "title": offer.title,
        "company": offer.company,
        "seniority": offer.seniority.value,
        "work_mode": offer.work_mode.value,
        "locations": list(offer.locations),
        "skills": [{"name": skill.name, "level": skill.level.value} for skill in offer.skills],
        "salaries": [
            {
                "contract": salary.contract.value,
                "min_pln_month": salary.min_pln_month,
                "max_pln_month": salary.max_pln_month,
                "gross": salary.gross,
                "original_currency": salary.original_currency,
                "original_period": salary.original_period,
                "rate_to_pln": format(salary.rate_to_pln, "f"),
            }
            for salary in offer.salaries
        ],
        "published_at": None if offer.published_at is None else offer.published_at.isoformat(),
        "source_expires_at": None
        if offer.source_expires_at is None
        else offer.source_expires_at.isoformat(),
        "description": offer.description,
    }
