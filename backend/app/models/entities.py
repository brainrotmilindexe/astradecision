"""Persistent entities.

Design notes
------------
* A ``Snapshot`` is an immutable record of one acquisition of the public
  NASA/JPL APIs: endpoints, query parameters, raw payload paths, counts,
  checksums and transformation history. Analyses reference a snapshot, so every
  published number can be traced back to the exact bytes it came from.
* ``Asteroid`` rows are per-snapshot candidate records. Missing measurements are
  stored as NULL and described in ``missing_fields`` / ``quality_flags``; they
  are never coerced to zero.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def _uid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Snapshot(Base):
    __tablename__ = "snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[str] = mapped_column(String(36), unique=True, index=True, default=_uid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="pending")

    nhats_endpoint: Mapped[str] = mapped_column(String(255), default="")
    nhats_params: Mapped[dict] = mapped_column(JSON, default=dict)
    nhats_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    sbdb_endpoint: Mapped[str] = mapped_column(String(255), default="")
    sbdb_params: Mapped[dict] = mapped_column(JSON, default=dict)
    sbdb_version: Mapped[str | None] = mapped_column(String(32), nullable=True)

    raw_nhats_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    raw_sbdb_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)

    nhats_count: Mapped[int] = mapped_column(Integer, default=0)
    sbdb_count: Mapped[int] = mapped_column(Integer, default=0)
    matched_count: Mapped[int] = mapped_column(Integer, default=0)
    eligible_count: Mapped[int] = mapped_column(Integer, default=0)
    excluded_count: Mapped[int] = mapped_column(Integer, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0)

    validation_report: Mapped[dict] = mapped_column(JSON, default=dict)
    transformation_log: Mapped[list] = mapped_column(JSON, default=list)
    exclusion_log: Mapped[list] = mapped_column(JSON, default=list)
    source_health: Mapped[dict] = mapped_column(JSON, default=dict)
    software_version: Mapped[str] = mapped_column(String(32), default="")

    # Lazy by default: candidates are always queried by snapshot_id, and eager
    # loading pulled ~7,000 rows (and their ORM objects) into every request that
    # merely read snapshot metadata, which cost seconds and hundreds of MB.
    asteroids: Mapped[list["Asteroid"]] = relationship(
        back_populates="snapshot", cascade="all, delete-orphan", lazy="select"
    )


class Asteroid(Base):
    __tablename__ = "asteroids"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    snapshot_id: Mapped[int] = mapped_column(ForeignKey("snapshots.id", ondelete="CASCADE"), index=True)
    des: Mapped[str] = mapped_column(String(64), index=True)
    fullname: Mapped[str] = mapped_column(String(160), default="")
    spkid: Mapped[str | None] = mapped_column(String(32), nullable=True)
    orbit_class: Mapped[str | None] = mapped_column(String(24), nullable=True)
    neo: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    pha: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    # --- physical characteristics -----------------------------------------
    h_mag: Mapped[float | None] = mapped_column(Float, nullable=True)
    h_sigma: Mapped[float | None] = mapped_column(Float, nullable=True)
    albedo: Mapped[float | None] = mapped_column(Float, nullable=True)
    albedo_sigma: Mapped[float | None] = mapped_column(Float, nullable=True)
    diameter_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    diameter_sigma_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    diameter_source: Mapped[str | None] = mapped_column(String(48), nullable=True)
    diameter_method: Mapped[str | None] = mapped_column(Text, nullable=True)
    diameter_min_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    diameter_max_km: Mapped[float | None] = mapped_column(Float, nullable=True)

    # --- mission accessibility (NHATS) ------------------------------------
    min_dv_km_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    min_dv_duration_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    min_duration_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    min_duration_dv_km_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    trajectory_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    n_via_traj: Mapped[int | None] = mapped_column(Integer, nullable=True)
    launch_window_start: Mapped[str | None] = mapped_column(String(16), nullable=True)
    launch_window_end: Mapped[str | None] = mapped_column(String(16), nullable=True)
    obs_mag: Mapped[float | None] = mapped_column(Float, nullable=True)
    obs_flag: Mapped[str | None] = mapped_column(String(8), nullable=True)
    radar_obs_a: Mapped[str | None] = mapped_column(String(16), nullable=True)
    radar_snr_a: Mapped[float | None] = mapped_column(Float, nullable=True)
    radar_obs_g: Mapped[str | None] = mapped_column(String(16), nullable=True)
    radar_snr_g: Mapped[float | None] = mapped_column(Float, nullable=True)

    # --- orbital information quality --------------------------------------
    occ: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sbdb_condition_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    orbit_id: Mapped[str | None] = mapped_column(String(16), nullable=True)

    # --- provenance and quality -------------------------------------------
    matched_sbdb: Mapped[bool] = mapped_column(Boolean, default=False)
    completeness: Mapped[float] = mapped_column(Float, default=0.0)
    missing_fields: Mapped[list] = mapped_column(JSON, default=list)
    quality_flags: Mapped[list] = mapped_column(JSON, default=list)
    exclusion_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Deferred: the verbatim per-object payloads are only used by the single
    # candidate detail view. Loading them with every ranking/Monte Carlo query
    # meant reading tens of MB of JSON per request.
    raw_nhats: Mapped[dict] = mapped_column(JSON, default=dict, deferred=True)
    raw_sbdb: Mapped[dict] = mapped_column(JSON, default=dict, deferred=True)

    snapshot: Mapped[Snapshot] = relationship(back_populates="asteroids")


class MissionProfile(Base):
    __tablename__ = "mission_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[str] = mapped_column(String(36), unique=True, index=True, default=_uid)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(Text, default="")
    weights: Mapped[dict] = mapped_column(JSON, default=dict)
    criteria: Mapped[list] = mapped_column(JSON, default=list)
    normalization: Mapped[str] = mapped_column(String(24), default="minmax")
    is_preset: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[str] = mapped_column(String(36), unique=True, index=True, default=_uid)
    snapshot_id: Mapped[int | None] = mapped_column(ForeignKey("snapshots.id"), nullable=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    seed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    software_version: Mapped[str] = mapped_column(String(32), default="")
    model_version: Mapped[str] = mapped_column(String(32), default="")
    input_digest: Mapped[str | None] = mapped_column(String(64), nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class PipelineJob(Base):
    __tablename__ = "pipeline_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[str] = mapped_column(String(36), unique=True, index=True, default=_uid)
    kind: Mapped[str] = mapped_column(String(48), index=True)
    status: Mapped[str] = mapped_column(String(16), default="queued", index=True)
    stage: Mapped[str] = mapped_column(String(64), default="queued")
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    message: Mapped[str] = mapped_column(Text, default="")
    logs: Mapped[list] = mapped_column(JSON, default=list)
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ExportArtifact(Base):
    __tablename__ = "export_artifacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[str] = mapped_column(String(36), unique=True, index=True, default=_uid)
    kind: Mapped[str] = mapped_column(String(48))
    format: Mapped[str] = mapped_column(String(16))
    filename: Mapped[str] = mapped_column(String(255))
    path: Mapped[str] = mapped_column(String(512))
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    run_uid: Mapped[str | None] = mapped_column(String(36), nullable=True)
    meta: Mapped[dict] = mapped_column(JSON, default=dict)
    # The generated bytes themselves. Hosts with an ephemeral filesystem lose the
    # export directory on restart, so the row carries the file and downloads keep
    # working. Deferred: listings must not pull megabytes of payload per row.
    content: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True, deferred=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
