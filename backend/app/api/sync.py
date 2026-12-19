from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from app.api.dependencies import Services, get_repository, get_services
from app.api.offers import DbInt
from app.api.problems import problem_responses
from app.application.ports import (
    ImportPathError,
    OfferRepository,
    ProviderOptionsError,
    SyncRun,
)

router = APIRouter()


class ProviderOut(BaseModel):
    name: str
    snapshot: bool
    options: list[str]


class SyncRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str
    options: dict[str, str] = Field(default_factory=dict)


class RecordErrorOut(BaseModel):
    source: str | None
    external_id: str | None
    error: str


class SyncRunOut(BaseModel):
    id: int
    provider: str
    sources: list[str]
    status: str
    fetched: int
    created: int
    updated: int
    unchanged: int
    deactivated: int
    errors: list[RecordErrorOut]
    started_at: str
    finished_at: str | None


class SyncRunList(BaseModel):
    items: list[SyncRunOut]
    total: int
    page: int
    page_size: int


@router.get("/providers", response_model=list[ProviderOut])
def list_providers(services: Annotated[Services, Depends(get_services)]) -> list[ProviderOut]:
    return [
        ProviderOut(name=item.name, snapshot=item.snapshot, options=list(item.options))
        for item in services.providers
    ]


@router.post("/sync", response_model=SyncRunOut, responses=problem_responses(400, 422))
def run_sync(
    body: SyncRequest,
    services: Annotated[Services, Depends(get_services)],
) -> SyncRunOut:
    try:
        run = services.sync(body.provider, body.options)
    except ProviderOptionsError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except ImportPathError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return _run(run)


@router.get("/sync-runs", response_model=SyncRunList, responses=problem_responses(422))
def list_runs(
    repository: Annotated[OfferRepository, Depends(get_repository)],
    page: Annotated[DbInt, Query(ge=1, le=1_000_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> SyncRunList:
    result = repository.sync_runs(page, page_size)
    return SyncRunList(
        items=[_run(item) for item in result.items],
        total=result.total,
        page=result.page,
        page_size=result.page_size,
    )


@router.get("/sync-runs/{id}", response_model=SyncRunOut, responses=problem_responses(404, 422))
def read_run(
    id: DbInt,
    repository: Annotated[OfferRepository, Depends(get_repository)],
) -> SyncRunOut:
    run = repository.sync_run(id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"No sync run with id {id}")
    return _run(run)


def _run(run: SyncRun) -> SyncRunOut:
    return SyncRunOut(
        id=run.id,
        provider=run.provider,
        sources=list(run.sources),
        status=run.status.value,
        fetched=run.fetched,
        created=run.created,
        updated=run.updated,
        unchanged=run.unchanged,
        deactivated=run.deactivated,
        errors=[
            RecordErrorOut(source=item.source, external_id=item.external_id, error=item.error)
            for item in run.errors
        ],
        started_at=_instant(run.started_at),
        finished_at=None if run.finished_at is None else _instant(run.finished_at),
    )


def _instant(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
