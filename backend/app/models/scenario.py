"""Saved analytical scenarios.

A scenario is a named, reproducible configuration of the decision engine: the
dataset snapshot, the candidate filters, the active criteria, the weights and
the normalisation method. Running it executes the real ranking engine and
records the resulting analysis run, so a saved scenario can always be reopened
and reproduced.

A scenario is not a mission design and does not assert that any candidate is
mission-ready.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base
from app.models.entities import _uid, utcnow


class Scenario(Base):
    __tablename__ = "scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[str] = mapped_column(String(36), unique=True, index=True, default=_uid)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")

    snapshot_uid: Mapped[str | None] = mapped_column(String(36), nullable=True)
    criteria: Mapped[list] = mapped_column(JSON, default=list)
    weights: Mapped[dict] = mapped_column(JSON, default=dict)
    normalization: Mapped[str] = mapped_column(String(16), default="minmax")
    filters: Mapped[dict] = mapped_column(JSON, default=dict)

    last_run_uid: Mapped[str | None] = mapped_column(String(36), nullable=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
