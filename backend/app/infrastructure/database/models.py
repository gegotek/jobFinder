from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, ForeignKey, Index, Integer, Text, UniqueConstraint, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.infrastructure.database.types import UtcDateTime


class Base(DeclarativeBase):
    pass


class OfferRow(Base):
    __tablename__ = "offers"
    __table_args__ = (
        UniqueConstraint("source", "external_id", name="uq_offers_source_external_id"),
        Index("ix_offers_match_key", "match_key"),
        Index("ix_offers_group_key", "group_key"),
        Index("ix_offers_published_at", "published_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    external_id: Mapped[str] = mapped_column(Text, nullable=False)
    url: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    company: Mapped[str] = mapped_column(Text, nullable=False)
    company_norm: Mapped[str] = mapped_column(Text, nullable=False)
    title_norm: Mapped[str] = mapped_column(Text, nullable=False)
    search_text: Mapped[str] = mapped_column(Text, nullable=False)
    seniority: Mapped[str] = mapped_column(Text, nullable=False)
    work_mode: Mapped[str] = mapped_column(Text, nullable=False)
    locations: Mapped[Any] = mapped_column(JSON, nullable=False)
    skills: Mapped[Any] = mapped_column(JSON, nullable=False)
    salaries: Mapped[Any] = mapped_column(JSON, nullable=False)
    salary_b2b_max: Mapped[int | None] = mapped_column(Integer)
    salary_emp_max: Mapped[int | None] = mapped_column(Integer)
    description: Mapped[str | None] = mapped_column(Text)
    published_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    first_seen_at: Mapped[datetime] = mapped_column(UtcDateTime, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(UtcDateTime, nullable=False)
    source_expires_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    match_key: Mapped[str] = mapped_column(Text, nullable=False)
    group_key: Mapped[str] = mapped_column(Text, nullable=False)
    raw: Mapped[Any] = mapped_column(JSON, nullable=False)


class ProfileRow(Base):
    __tablename__ = "profiles"
    __table_args__ = (
        Index(
            "uq_profiles_one_active",
            "is_active",
            unique=True,
            sqlite_where=text("is_active = 1"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False)
    criteria: Mapped[Any] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime, nullable=False)


class OfferScoreRow(Base):
    __tablename__ = "offer_scores"
    __table_args__ = (Index("ix_offer_scores_profile_score", "profile_id", "score"),)

    offer_id: Mapped[int] = mapped_column(ForeignKey("offers.id"), primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("profiles.id"), primary_key=True)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    breakdown: Mapped[Any] = mapped_column(JSON, nullable=False)
    scoring_version: Mapped[str] = mapped_column(Text, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(UtcDateTime, nullable=False)


class UserOfferStateRow(Base):
    __tablename__ = "user_offer_state"

    offer_id: Mapped[int] = mapped_column(ForeignKey("offers.id"), primary_key=True)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime, nullable=False)


class SyncRunRow(Base):
    __tablename__ = "sync_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    sources: Mapped[Any | None] = mapped_column(JSON)
    started_at: Mapped[datetime] = mapped_column(UtcDateTime, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    fetched: Mapped[int | None] = mapped_column(Integer)
    created: Mapped[int | None] = mapped_column(Integer)
    updated: Mapped[int | None] = mapped_column(Integer)
    unchanged: Mapped[int | None] = mapped_column(Integer)
    deactivated: Mapped[int | None] = mapped_column(Integer)
    errors: Mapped[Any | None] = mapped_column(JSON)
