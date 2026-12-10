"""Broad near-Earth object catalogue entities.

These tables belong to the SBDB catalogue domain and are deliberately separate
from ``Snapshot`` / ``Asteroid``, which hold the frozen NHATS mission-target
research population. The two domains are never joined.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base
from app.models.entities import _uid, utcnow


class CatalogSnapshot(Base):
    """One ingestion of the broad near-Earth object catalogue."""

    __tablename__ = "catalog_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[str] = mapped_column(String(36), unique=True, index=True, default=_uid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="pending", index=True)

    source_name: Mapped[str] = mapped_column(String(120), default="")
    source_version: Mapped[str] = mapped_column(String(32), default="")
    endpoint: Mapped[str] = mapped_column(String(255), default="")
    query_fields: Mapped[list] = mapped_column(JSON, default=list)
    query_params: Mapped[dict] = mapped_column(JSON, default=dict)

    raw_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reported_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    object_count: Mapped[int] = mapped_column(Integer, default=0)
    rejected_count: Mapped[int] = mapped_column(Integer, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0)

    statistics: Mapped[dict] = mapped_column(JSON, default=dict)
    rejection_log: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class NeoObject(Base):
    """A near-Earth object from the broad SBDB catalogue.

    Published values are stored exactly as retrieved. Derived values (orbital
    group from the elements, period in years) are stored beside them with the
    published class retained, so a disagreement is visible instead of hidden.
    """

    __tablename__ = "neo_objects"
    __table_args__ = (
        UniqueConstraint("catalog_id", "spkid", name="uq_neo_catalog_spkid"),
        Index("ix_neo_catalog_group", "catalog_id", "orbit_group"),
        Index("ix_neo_catalog_a", "catalog_id", "a_au"),
        Index("ix_neo_catalog_diameter", "catalog_id", "diameter_km"),
        Index("ix_neo_catalog_pdes", "catalog_id", "pdes"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    catalog_id: Mapped[int] = mapped_column(
        ForeignKey("catalog_snapshots.id", ondelete="CASCADE"), index=True
    )
    spkid: Mapped[str] = mapped_column(String(24), index=True)
    pdes: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    full_name: Mapped[str] = mapped_column(String(160), default="")

    orbit_class: Mapped[str | None] = mapped_column(String(16), nullable=True)
    orbit_group: Mapped[str] = mapped_column(String(16), index=True)
    class_mismatch: Mapped[bool] = mapped_column(Boolean, default=False)
    pha: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    # --- osculating orbital elements, JPL epoch ---------------------------
    epoch_jd: Mapped[float | None] = mapped_column(Float, nullable=True)
    a_au: Mapped[float | None] = mapped_column(Float, nullable=True)
    e: Mapped[float | None] = mapped_column(Float, nullable=True)
    i_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    om_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    w_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    ma_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    q_au: Mapped[float | None] = mapped_column(Float, nullable=True)
    ad_au: Mapped[float | None] = mapped_column(Float, nullable=True)
    period_days: Mapped[float | None] = mapped_column(Float, nullable=True)
    period_years: Mapped[float | None] = mapped_column(Float, nullable=True)

    # --- physical characteristics -----------------------------------------
    h_mag: Mapped[float | None] = mapped_column(Float, nullable=True)
    diameter_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    diameter_source: Mapped[str] = mapped_column(String(24), default="unavailable")
    albedo: Mapped[float | None] = mapped_column(Float, nullable=True)
    condition_code: Mapped[int | None] = mapped_column(Integer, nullable=True)

    missing_fields: Mapped[list] = mapped_column(JSON, default=list)
    data_source: Mapped[str] = mapped_column(String(48), default="NASA/JPL SBDB")
