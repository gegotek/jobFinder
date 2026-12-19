from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.database.models import OfferRow, OfferScoreRow, SyncRunRow
from app.infrastructure.database.repository import SqlAlchemyOfferRepository


def latest_run(repository: SqlAlchemyOfferRepository) -> SyncRunRow:
    with Session(repository._engine) as session:
        row = session.scalar(select(SyncRunRow).order_by(SyncRunRow.id.desc()))
        if row is None:
            raise RuntimeError("no sync run was stored")
        session.expunge(row)
        return row


def break_keys(
    repository: SqlAlchemyOfferRepository, offer_id: int, match_key: str, group_key: str
) -> None:
    with Session(repository._engine) as session, session.begin():
        row = session.get(OfferRow, offer_id)
        if row is None:
            raise RuntimeError(f"offer {offer_id} does not exist")
        row.match_key = match_key
        row.group_key = group_key


def stored_scores(
    repository: SqlAlchemyOfferRepository,
) -> dict[int, tuple[int, str, tuple[str, ...]]]:
    with Session(repository._engine) as session:
        rows = session.scalars(select(OfferScoreRow).order_by(OfferScoreRow.offer_id))
        return {
            row.offer_id: (
                row.score,
                row.scoring_version,
                tuple(str(item["criterion"]) for item in row.breakdown),
            )
            for row in rows
        }
