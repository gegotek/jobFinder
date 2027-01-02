import json
import re
from collections.abc import Mapping
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError, model_validator
from pydantic.functional_validators import BeforeValidator

from app.application.ports import (
    FetchedBatch,
    ImportFileError,
    ImportPathError,
    RawOffer,
    RecordError,
)
from app.application.rates import DEFAULT_RATES
from app.domain.normalization import (
    normalize_cities,
    normalize_salary,
    normalize_skills,
    one_salary_per_contract,
    resolve_seniority,
)
from app.domain.offer import ContractType, JobOffer, Seniority, Skill, SkillLevel, WorkMode

SOURCE_PATTERN = r"^[a-z][a-z0-9_]*$"
_SOURCE = re.compile(SOURCE_PATTERN)
_RFC3339 = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$")
_MAX_AMOUNT = 1_000_000_000


def _json_string(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("must be a string")
    return value


def _json_bool(value: object) -> bool:
    if not isinstance(value, bool):
        raise ValueError("must be a boolean")
    return value


def _json_number(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError("must be a number")
    if value < 0:
        raise ValueError("must be >= 0")
    return float(value)


def _rfc3339(value: object) -> str:
    if not isinstance(value, str) or _RFC3339.fullmatch(value) is None:
        raise ValueError("must be an RFC 3339 datetime")
    return value


def _reject_nulls(data: object, allowed: frozenset[str]) -> object:
    if isinstance(data, dict):
        for key, value in data.items():
            if value is None and key not in allowed:
                raise ValueError(f"{key} cannot be null")
    return data


JsonString = Annotated[str, BeforeValidator(_json_string)]
JsonBool = Annotated[bool, BeforeValidator(_json_bool)]
JsonNumber = Annotated[float, BeforeValidator(_json_number)]
Rfc3339 = Annotated[AwareDatetime, BeforeValidator(_rfc3339)]


class SkillModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[JsonString, Field(min_length=1)]
    level: Literal["required", "nice_to_have"] = "required"

    @model_validator(mode="before")
    @classmethod
    def reject_null(cls, data: object) -> object:
        return _reject_nulls(data, frozenset())


class SalaryModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract: Literal["b2b", "employment", "mandate", "other"]
    min: JsonNumber | None = None
    max: JsonNumber | None = None
    currency: Annotated[JsonString, Field(pattern=r"^[A-Z]{3}$")]
    period: Literal["hour", "month", "year"]
    gross: JsonBool | None = None

    @model_validator(mode="before")
    @classmethod
    def reject_null(cls, data: object) -> object:
        return _reject_nulls(data, frozenset({"min", "max"}))


class OfferModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: Annotated[JsonString, Field(pattern=SOURCE_PATTERN)] | None = None
    external_id: Annotated[JsonString, Field(min_length=1)]
    url: JsonString | None = None
    title: Annotated[JsonString, Field(min_length=1)]
    company: Annotated[JsonString, Field(min_length=1)]
    seniority: (
        Literal["intern", "junior", "mid", "senior", "lead", "principal", "unknown"] | None
    ) = None
    work_mode: Literal["remote", "hybrid", "onsite", "unknown"] | None = None
    locations: list[JsonString] = Field(default_factory=list)
    skills: list[SkillModel] = Field(default_factory=list)
    salaries: list[SalaryModel] = Field(default_factory=list)
    published_at: Rfc3339 | None = None
    expires_at: Rfc3339 | None = None
    description: JsonString | None = None

    @model_validator(mode="before")
    @classmethod
    def reject_null(cls, data: object) -> object:
        return _reject_nulls(data, frozenset())

    def check_url(self) -> None:
        if self.url is None:
            return
        try:
            parts = urlsplit(self.url)
        except ValueError as error:
            raise ValueError("invalid url") from error
        if parts.scheme not in {"http", "https"} or not parts.netloc:
            raise ValueError("invalid url")


class ImportFileModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1"]
    source: Annotated[JsonString, Field(pattern=SOURCE_PATTERN)]
    exported_at: Rfc3339 | None = None
    snapshot: JsonBool = False
    offers: list[OfferModel]

    @model_validator(mode="before")
    @classmethod
    def reject_null(cls, data: object) -> object:
        return _reject_nulls(data, frozenset())


def resolve_import_file(import_dir: Path, file_name: str) -> Path:
    try:
        path = Path(file_name)
        root = import_dir.resolve()
        if path.is_absolute() or ".." in path.parts:
            raise ImportPathError(file_name)
        resolved = (import_dir / path).resolve()
    except ValueError as error:
        raise ImportPathError(file_name) from error
    if not resolved.is_relative_to(root) or resolved == root:
        raise ImportPathError(file_name or "file name is required")
    return resolved


class JsonProvider:
    name = "json"

    def __init__(
        self,
        path: Path,
        rates: Mapping[str, Decimal] | None = None,
        file_name: str | None = None,
    ) -> None:
        self._path = path
        self._rates = dict(DEFAULT_RATES if rates is None else rates)
        self._file_name = path.name if file_name is None else file_name

    def fetch(self) -> FetchedBatch:
        return _fetch(self._path, force_snapshot=None, file_name=self._file_name)

    def normalize(self, raw: RawOffer) -> JobOffer:
        return _normalize(raw, self._rates)


class MockProvider:
    name = "mock"

    def __init__(self, path: Path, rates: Mapping[str, Decimal] | None = None) -> None:
        self._path = path
        self._rates = dict(DEFAULT_RATES if rates is None else rates)

    def fetch(self) -> FetchedBatch:
        return _fetch(self._path, force_snapshot=True, file_name=self._path.name)

    def normalize(self, raw: RawOffer) -> JobOffer:
        return _normalize(raw, self._rates)


def _fetch(path: Path, force_snapshot: bool | None, file_name: str) -> FetchedBatch:
    data = _read_json(path, file_name)
    if not isinstance(data, dict) or not isinstance(data.get("offers"), list):
        raise ImportFileError("invalid import envelope")
    raw_offers = list(data["offers"])
    try:
        envelope = ImportFileModel.model_validate({**data, "offers": []})
    except ValidationError as error:
        raise ImportFileError(_message(error)) from error
    snapshot = envelope.snapshot if force_snapshot is None else force_snapshot
    return FetchedBatch(
        snapshot=snapshot,
        offers=tuple(_to_raw(item, envelope.source) for item in raw_offers),
    )


def _read_json(path: Path, file_name: str) -> Any:
    try:
        if not path.is_file():
            raise ImportFileError(f"import file not found in the import directory: {file_name}")
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except ImportFileError:
        raise
    except OSError as error:
        raise ImportFileError("import file is unreadable") from error
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ImportFileError("import file is not valid JSON") from error


def _to_raw(item: object, default_source: str) -> RawOffer:
    if not isinstance(item, dict):
        return RawOffer(source=None, external_id=None, payload=item)
    source: str | None
    if "source" in item:
        candidate = item["source"]
        source = candidate if isinstance(candidate, str) and _SOURCE.fullmatch(candidate) else None
    else:
        source = default_source
    external_id = item.get("external_id")
    if not isinstance(external_id, str) or not external_id:
        external_id = None
    return RawOffer(source=source, external_id=external_id, payload=item)


def _normalize(raw: RawOffer, rates: Mapping[str, Decimal]) -> JobOffer:
    if not isinstance(raw.payload, dict):
        raise RecordError("offer must be an object")
    try:
        parsed = OfferModel.model_validate(raw.payload)
        parsed.check_url()
        if not parsed.title.strip() or not parsed.company.strip():
            raise RecordError("title and company must contain a non-space character")
        if raw.source is None or raw.external_id is None:
            raise RecordError("offer needs a source and external_id")
        salaries = one_salary_per_contract(_salary(item, rates) for item in parsed.salaries)
    except RecordError:
        raise
    except (ValidationError, ValueError, ArithmeticError) as error:
        message = _message(error) if isinstance(error, ValidationError) else str(error)
        raise RecordError(message) from error
    published = Seniority(parsed.seniority) if parsed.seniority is not None else Seniority.UNKNOWN
    return JobOffer(
        source=raw.source,
        external_id=raw.external_id,
        url=parsed.url or "",
        title=parsed.title,
        company=parsed.company,
        seniority=resolve_seniority(published, parsed.title),
        work_mode=WorkMode(parsed.work_mode) if parsed.work_mode is not None else WorkMode.UNKNOWN,
        locations=normalize_cities(parsed.locations),
        skills=normalize_skills(
            Skill(skill.name, SkillLevel(skill.level)) for skill in parsed.skills
        ),
        salaries=salaries,
        published_at=_instant(parsed.published_at),
        source_expires_at=_instant(parsed.expires_at),
        description=parsed.description,
        raw=raw.payload,
    )


def _salary(item: SalaryModel, rates: Mapping[str, Decimal]) -> Any:
    for amount in (item.min, item.max):
        if amount is not None and amount > _MAX_AMOUNT:
            raise RecordError("amount is too large")
    return normalize_salary(
        ContractType(item.contract),
        None if item.min is None else Decimal(str(item.min)),
        None if item.max is None else Decimal(str(item.max)),
        item.currency,
        item.period,
        item.gross,
        rates,
    )


def _instant(value: datetime | None) -> datetime | None:
    return value


def _message(error: ValidationError) -> str:
    parts: list[str] = []
    for detail in error.errors():
        location = ".".join(str(part) for part in detail["loc"])
        text = str(detail["msg"])
        parts.append(f"{location}: {text}" if location else text)
    return "; ".join(parts)
