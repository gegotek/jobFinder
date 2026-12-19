from datetime import datetime
from typing import Any

from sqlalchemy import and_, exists, func, literal, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.sql.selectable import Subquery

from app.application.ports import (
    DuplicateRef,
    GroupView,
    OfferSort,
    OfferStatus,
    Page,
    SearchCriteria,
)
from app.domain.offer import ContractType
from app.infrastructure.database.mapping import row_to_offer
from app.infrastructure.database.models import OfferRow, OfferScoreRow, UserOfferStateRow


def search_groups(
    session: Session, criteria: SearchCriteria, profile_id: int, now: datetime
) -> Page[GroupView]:
    live = and_(
        OfferRow.is_active.is_(True),
        or_(OfferRow.expires_at.is_(None), OfferRow.expires_at > now),
    )
    eligible = _eligible_salary(criteria.contract)
    passing = (
        select(
            OfferRow.id.label("id"),
            OfferRow.group_key.label("group_key"),
            OfferRow.last_seen_at.label("last_seen_at"),
            OfferRow.published_at.label("published_at"),
            OfferScoreRow.score.label("score"),
            live.label("live"),
            eligible.label("eligible_salary"),
        )
        .join(
            OfferScoreRow,
            and_(
                OfferScoreRow.offer_id == OfferRow.id,
                OfferScoreRow.profile_id == profile_id,
            ),
        )
        .where(*_row_filters(criteria, eligible))
        .subquery("passing")
    )
    ranked = select(
        passing,
        func.row_number()
        .over(
            partition_by=passing.c.group_key,
            order_by=(
                passing.c.live.desc(),
                passing.c.score.desc(),
                passing.c.last_seen_at.desc(),
                passing.c.id.asc(),
            ),
        )
        .label("rn"),
    ).subquery("ranked")
    representatives = select(ranked).where(ranked.c.rn == 1).subquery("representatives")

    state_rows = (
        select(
            OfferRow.group_key.label("group_key"),
            UserOfferStateRow.status.label("status"),
            UserOfferStateRow.offer_id.label("offer_id"),
            func.row_number()
            .over(
                partition_by=OfferRow.group_key,
                order_by=(
                    UserOfferStateRow.updated_at.desc(),
                    UserOfferStateRow.offer_id.desc(),
                ),
            )
            .label("rn"),
        ).join(UserOfferStateRow, UserOfferStateRow.offer_id == OfferRow.id)
    ).subquery("state_rows")
    latest_state = select(state_rows).where(state_rows.c.rn == 1).subquery("latest_state")

    grouped = (
        select(
            representatives.c.id,
            representatives.c.group_key,
            representatives.c.score,
            representatives.c.live,
            representatives.c.published_at,
            representatives.c.eligible_salary,
            latest_state.c.status,
        )
        .select_from(
            representatives.outerjoin(
                latest_state, latest_state.c.group_key == representatives.c.group_key
            )
        )
        .where(*_group_filters(criteria, representatives, latest_state))
        .subquery("grouped")
    )

    total = session.scalar(select(func.count()).select_from(grouped)) or 0
    ordered = select(grouped).order_by(*_order(criteria.sort, grouped))
    offset = (criteria.page - 1) * criteria.page_size
    page_rows = session.execute(ordered.offset(offset).limit(criteria.page_size)).all()
    if not page_rows:
        return Page(items=(), total=total, page=criteria.page, page_size=criteria.page_size)

    ids = [row.id for row in page_rows]
    offers = {row.id: row for row in session.scalars(select(OfferRow).where(OfferRow.id.in_(ids)))}
    group_keys = [row.group_key for row in page_rows]
    members = list(
        session.scalars(
            select(OfferRow).where(OfferRow.group_key.in_(group_keys)).order_by(OfferRow.id)
        )
    )
    duplicates: dict[str, list[DuplicateRef]] = {key: [] for key in group_keys}
    representative_ids = {row.group_key: row.id for row in page_rows}
    for member in members:
        if member.id == representative_ids[member.group_key]:
            continue
        duplicates[member.group_key].append(
            DuplicateRef(id=member.id, source=member.source, url=member.url or "")
        )

    items = []
    for row in page_rows:
        offer_row = offers[row.id]
        status = OfferStatus(row.status) if row.status is not None else None
        items.append(
            GroupView(
                id=row.id,
                offer=row_to_offer(offer_row),
                score=row.score,
                status=status,
                group_key=row.group_key,
                live=bool(row.live),
                duplicates=tuple(duplicates[row.group_key]),
            )
        )
    return Page(
        items=tuple(items),
        total=total,
        page=criteria.page,
        page_size=criteria.page_size,
    )


def _eligible_salary(contract: ContractType) -> Any:
    if contract is ContractType.EMPLOYMENT:
        return OfferRow.salary_emp_max
    return func.max(
        func.coalesce(OfferRow.salary_b2b_max, OfferRow.salary_emp_max),
        func.coalesce(OfferRow.salary_emp_max, OfferRow.salary_b2b_max),
    )


def _row_filters(criteria: SearchCriteria, eligible: Any) -> list[ColumnElement[bool]]:
    filters: list[ColumnElement[bool]] = []
    for word in criteria.words:
        filters.append(func.instr(OfferRow.search_text, word) > 0)
    for skill in criteria.skills:
        skill_rows = func.json_each(OfferRow.skills).table_valued("value")
        filters.append(
            exists(
                select(literal(1))
                .select_from(skill_rows)
                .where(func.json_extract(skill_rows.c.value, "$.name") == skill)
            )
        )
    if criteria.seniority:
        filters.append(OfferRow.seniority.in_([item.value for item in criteria.seniority]))
    if criteria.work_mode:
        filters.append(OfferRow.work_mode.in_([item.value for item in criteria.work_mode]))
    if criteria.location:
        location_rows = func.json_each(OfferRow.locations).table_valued("value")
        filters.append(
            exists(
                select(literal(1))
                .select_from(location_rows)
                .where(location_rows.c.value == criteria.location)
            )
        )
    if criteria.salary_min is not None:
        filters.append(eligible >= criteria.salary_min)
    if criteria.sources:
        filters.append(OfferRow.source.in_(criteria.sources))
    return filters


def _group_filters(
    criteria: SearchCriteria, representatives: Subquery, latest_state: Subquery
) -> list[ColumnElement[bool]]:
    filters: list[ColumnElement[bool]] = []
    if not criteria.include_inactive:
        filters.append(representatives.c.live.is_(True))
    if criteria.min_score is not None:
        filters.append(representatives.c.score >= criteria.min_score)
    status_clauses: list[ColumnElement[bool]] = []
    named = [status.value for status in criteria.statuses if status is not None]
    if None in criteria.statuses:
        status_clauses.append(latest_state.c.status.is_(None))
    if named:
        status_clauses.append(latest_state.c.status.in_(named))
    if status_clauses:
        filters.append(or_(*status_clauses))
    return filters


def _order(sort: OfferSort, grouped: Subquery) -> tuple[Any, ...]:
    if sort is OfferSort.SCORE:
        return (grouped.c.score.asc(), grouped.c.id.asc())
    if sort is OfferSort.SCORE_DESC:
        return (grouped.c.score.desc(), grouped.c.id.asc())
    if sort is OfferSort.PUBLISHED_AT:
        return (
            grouped.c.published_at.is_(None),
            grouped.c.published_at.asc(),
            grouped.c.id.asc(),
        )
    if sort is OfferSort.PUBLISHED_AT_DESC:
        return (
            grouped.c.published_at.is_(None),
            grouped.c.published_at.desc(),
            grouped.c.id.asc(),
        )
    if sort is OfferSort.SALARY:
        return (
            grouped.c.eligible_salary.is_(None),
            grouped.c.eligible_salary.asc(),
            grouped.c.id.asc(),
        )
    return (
        grouped.c.eligible_salary.is_(None),
        grouped.c.eligible_salary.desc(),
        grouped.c.id.asc(),
    )
