from enum import StrEnum
from typing import Annotated, Literal, NoReturn

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, BeforeValidator, ConfigDict

from app.api.dependencies import Services, get_repository, get_services
from app.api.problems import problem_responses
from app.api.types import ApiDateTime, DbInt, Utf8Str
from app.application.offers import SearchOffers
from app.application.ports import (
    GroupView,
    OfferQuery,
    OfferRepository,
    OfferSort,
    OfferStatus,
    OfferView,
)
from app.domain.offer import ContractType, Seniority, SkillLevel, WorkMode

router = APIRouter()


def _blank_to_none(value: object) -> object:
    if isinstance(value, str) and not value.strip():
        return None
    return value


ContractParam = Annotated[
    Literal["b2b", "employment"] | None,
    BeforeValidator(_blank_to_none),
]


class SkillOut(BaseModel):
    name: str
    level: SkillLevel


class SalaryOut(BaseModel):
    contract: ContractType
    min_pln_month: int | None
    max_pln_month: int | None


class DuplicateOut(BaseModel):
    id: int
    source: str
    url: str


class OfferItem(BaseModel):
    id: int
    title: str
    company: str
    url: str
    source: str
    seniority: Seniority
    work_mode: WorkMode
    locations: list[str]
    skills: list[SkillOut]
    salaries: list[SalaryOut]
    published_at: ApiDateTime | None
    score: int
    status: OfferStatus | None
    group_key: str
    duplicate_count: int
    live: bool
    duplicates: list[DuplicateOut] | None


class OfferList(BaseModel):
    items: list[OfferItem]
    total: int
    page: int
    page_size: int


class CriterionOut(BaseModel):
    criterion: str
    points: float
    max: int
    reason: str


class ScoreOut(BaseModel):
    total: int
    version: str
    breakdown: list[CriterionOut]


class OfferDetail(BaseModel):
    id: int
    title: str
    company: str
    url: str
    source: str
    seniority: Seniority
    work_mode: WorkMode
    locations: list[str]
    skills: list[SkillOut]
    salaries: list[SalaryOut]
    published_at: ApiDateTime | None
    score: ScoreOut
    status: OfferStatus | None
    group_key: str
    duplicate_count: int
    live: bool
    duplicates: list[DuplicateOut]
    description: str | None
    first_seen_at: ApiDateTime
    last_seen_at: ApiDateTime
    note: str | None


class StateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: OfferStatus
    note: Utf8Str | None = None


class StateOut(BaseModel):
    status: OfferStatus
    note: str | None


@router.get("/offers", response_model=OfferList, responses=problem_responses(422))
def list_offers(
    repository: Annotated[OfferRepository, Depends(get_repository)],
    services: Annotated[Services, Depends(get_services)],
    q: str | None = None,
    skills: Annotated[str | None, Query(description="Comma-separated skill names")] = None,
    seniority: Annotated[str | None, Query(description="Comma-separated seniority values")] = None,
    work_mode: Annotated[str | None, Query(description="Comma-separated work modes")] = None,
    location: str | None = None,
    contract: ContractParam = None,
    salary_min: Annotated[DbInt | None, Query(ge=0)] = None,
    source: Annotated[str | None, Query(description="Comma-separated sources")] = None,
    min_score: Annotated[int | None, Query(ge=0, le=100)] = None,
    status: Annotated[str | None, Query(description="Comma-separated statuses")] = None,
    include_inactive: bool = False,
    include_duplicates: bool = False,
    sort: OfferSort = OfferSort.SCORE_DESC,
    page: Annotated[DbInt, Query(ge=1, le=1_000_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> OfferList:
    query = OfferQuery(
        q=q,
        skills=_csv(skills),
        seniority=_enums(seniority, Seniority, "seniority"),
        work_mode=_enums(work_mode, WorkMode, "work_mode"),
        location=location,
        contract=None if contract is None else ContractType(contract),
        salary_min=salary_min,
        sources=_csv(source),
        min_score=min_score,
        statuses=_statuses(status),
        include_inactive=include_inactive,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    result = SearchOffers(repository, services.clock).run(query)
    return OfferList(
        items=[_item(view, include_duplicates) for view in result.items],
        total=result.total,
        page=result.page,
        page_size=result.page_size,
    )


@router.get("/offers/{id}", response_model=OfferDetail, responses=problem_responses(404, 422))
def read_offer(
    id: DbInt,
    repository: Annotated[OfferRepository, Depends(get_repository)],
    services: Annotated[Services, Depends(get_services)],
) -> OfferDetail:
    view = _load(repository, services, id)
    return _detail(view)


@router.put(
    "/offers/{id}/state",
    response_model=StateOut,
    responses=problem_responses(404, 422),
)
def put_state(
    id: DbInt,
    body: StateBody,
    repository: Annotated[OfferRepository, Depends(get_repository)],
    services: Annotated[Services, Depends(get_services)],
) -> StateOut:
    with repository.transaction():
        stored = repository.set_state(id, body.status, body.note, services.clock.now())
    if not stored:
        raise HTTPException(status_code=404, detail=f"No offer with id {id}")
    return StateOut(status=body.status, note=body.note)


@router.delete("/offers/{id}/state", status_code=204, responses=problem_responses(404, 422))
def delete_state(
    id: DbInt,
    repository: Annotated[OfferRepository, Depends(get_repository)],
) -> Response:
    with repository.transaction():
        cleared = repository.clear_state(id)
    if not cleared:
        raise HTTPException(status_code=404, detail=f"No offer with id {id}")
    return Response(status_code=204)


def _load(repository: OfferRepository, services: Services, offer_id: int) -> OfferView:
    stored = repository.active_profile()
    if stored is None:
        raise HTTPException(status_code=404, detail=f"No offer with id {offer_id}")
    view = repository.get(offer_id, stored.id, services.clock.now())
    if view is None:
        raise HTTPException(status_code=404, detail=f"No offer with id {offer_id}")
    return view


def _detail(view: OfferView) -> OfferDetail:
    offer = view.offer
    return OfferDetail(
        id=view.id,
        title=offer.title,
        company=offer.company,
        url=offer.url,
        source=offer.source,
        seniority=offer.seniority,
        work_mode=offer.work_mode,
        locations=list(offer.locations),
        skills=[SkillOut(name=skill.name, level=skill.level) for skill in offer.skills],
        salaries=[
            SalaryOut(
                contract=salary.contract,
                min_pln_month=salary.min_pln_month,
                max_pln_month=salary.max_pln_month,
            )
            for salary in offer.salaries
        ],
        published_at=offer.published_at,
        score=ScoreOut(
            total=view.score.total,
            version=view.score.version,
            breakdown=[
                CriterionOut(
                    criterion=item.criterion,
                    points=item.points,
                    max=item.max,
                    reason=item.reason,
                )
                for item in view.score.breakdown
            ],
        ),
        status=view.status,
        group_key=view.group_key,
        duplicate_count=len(view.duplicates),
        live=view.live,
        duplicates=[
            DuplicateOut(id=item.id, source=item.source, url=item.url) for item in view.duplicates
        ],
        description=offer.description,
        first_seen_at=view.first_seen_at,
        last_seen_at=view.last_seen_at,
        note=view.note,
    )


def _item(view: GroupView, include_duplicates: bool) -> OfferItem:
    offer = view.offer
    duplicates = [
        DuplicateOut(id=item.id, source=item.source, url=item.url) for item in view.duplicates
    ]
    return OfferItem(
        id=view.id,
        title=offer.title,
        company=offer.company,
        url=offer.url,
        source=offer.source,
        seniority=offer.seniority,
        work_mode=offer.work_mode,
        locations=list(offer.locations),
        skills=[SkillOut(name=skill.name, level=skill.level) for skill in offer.skills],
        salaries=[
            SalaryOut(
                contract=salary.contract,
                min_pln_month=salary.min_pln_month,
                max_pln_month=salary.max_pln_month,
            )
            for salary in offer.salaries
        ],
        published_at=offer.published_at,
        score=view.score,
        status=view.status,
        group_key=view.group_key,
        duplicate_count=len(view.duplicates),
        live=view.live,
        duplicates=duplicates if include_duplicates else None,
    )


def _csv(value: str | None) -> tuple[str, ...]:
    if value is None:
        return ()
    return tuple(part.strip() for part in value.split(",") if part.strip())


def _enums[E: StrEnum](value: str | None, enum_cls: type[E], field: str) -> tuple[E, ...]:
    parsed: list[E] = []
    for part in _csv(value):
        try:
            parsed.append(enum_cls(part))
        except ValueError:
            _invalid(field, part)
    return tuple(parsed)


def _statuses(value: str | None) -> tuple[OfferStatus | None, ...] | None:
    if value is None:
        return None
    parsed: list[OfferStatus | None] = []
    for part in _csv(value):
        if part == "none":
            parsed.append(None)
            continue
        try:
            parsed.append(OfferStatus(part))
        except ValueError:
            _invalid("status", part)
    return tuple(parsed)


def _invalid(field: str, value: str) -> NoReturn:
    raise RequestValidationError(
        [{"type": "value_error", "loc": ("query", field), "msg": f"invalid value {value}"}]
    )
