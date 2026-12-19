from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.api.dependencies import Services, get_repository, get_services
from app.api.problems import problem_responses
from app.api.types import Utf8Str
from app.application.ports import OfferRepository
from app.application.profile import GetProfile
from app.domain.offer import ContractType, Seniority
from app.domain.profile import Profile, Weights

router = APIRouter()


class WeightsBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    technology: int
    role_seniority: int
    salary: int
    work_mode: int
    location: int


class ProfileBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    required_skills: list[Utf8Str]
    nice_skills: list[Utf8Str]
    avoid_skills: list[Utf8Str]
    target_roles: list[Utf8Str]
    seniority: list[Seniority]
    min_salary_pln_month: Annotated[int | None, Field(ge=0)]
    preferred_contract: Literal["b2b", "employment"]
    remote_ok: bool
    locations: list[Utf8Str]
    excluded_companies: list[Utf8Str]
    excluded_keywords: list[Utf8Str]
    weights: WeightsBody

    @model_validator(mode="after")
    def build_profile(self) -> "ProfileBody":
        self.to_profile()
        return self

    def to_profile(self) -> Profile:
        return Profile(
            required_skills=tuple(self.required_skills),
            nice_skills=tuple(self.nice_skills),
            avoid_skills=tuple(self.avoid_skills),
            target_roles=tuple(self.target_roles),
            seniority=tuple(self.seniority),
            min_salary_pln_month=self.min_salary_pln_month,
            preferred_contract=ContractType(self.preferred_contract),
            remote_ok=self.remote_ok,
            locations=tuple(self.locations),
            excluded_companies=tuple(self.excluded_companies),
            excluded_keywords=tuple(self.excluded_keywords),
            weights=Weights(
                technology=self.weights.technology,
                role_seniority=self.weights.role_seniority,
                salary=self.weights.salary,
                work_mode=self.weights.work_mode,
                location=self.weights.location,
            ),
        )


class ProfileUpdateOut(BaseModel):
    profile: ProfileBody
    rescored: int


@router.get("/profile", response_model=ProfileBody, responses=problem_responses(422))
def read_profile(
    repository: Annotated[OfferRepository, Depends(get_repository)],
) -> ProfileBody:
    return _body(GetProfile(repository).run())


@router.put("/profile", response_model=ProfileUpdateOut, responses=problem_responses(422))
def replace_profile(
    body: ProfileBody,
    services: Annotated[Services, Depends(get_services)],
) -> ProfileUpdateOut:
    updated = services.update_profile(body.to_profile())
    return ProfileUpdateOut(profile=_body(updated.profile), rescored=updated.rescored)


def _body(profile: Profile) -> ProfileBody:
    return ProfileBody(
        required_skills=list(profile.required_skills),
        nice_skills=list(profile.nice_skills),
        avoid_skills=list(profile.avoid_skills),
        target_roles=list(profile.target_roles),
        seniority=list(profile.seniority),
        min_salary_pln_month=profile.min_salary_pln_month,
        preferred_contract=(
            "employment" if profile.preferred_contract is ContractType.EMPLOYMENT else "b2b"
        ),
        remote_ok=profile.remote_ok,
        locations=list(profile.locations),
        excluded_companies=list(profile.excluded_companies),
        excluded_keywords=list(profile.excluded_keywords),
        weights=WeightsBody(
            technology=profile.weights.technology,
            role_seniority=profile.weights.role_seniority,
            salary=profile.weights.salary,
            work_mode=profile.weights.work_mode,
            location=profile.weights.location,
        ),
    )
