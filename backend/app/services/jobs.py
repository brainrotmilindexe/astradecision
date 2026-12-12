"""Persistent background job runner for pipeline operations.

Jobs run in worker threads and are written to the database so the UI can show
real stage-by-stage progress, logs, failures and retry history. Duplicate
concurrent runs of the same job kind are rejected.
"""
from __future__ import annotations

import threading
import traceback
from datetime import datetime, timezone
from typing import Callable

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.database.session import SessionLocal
from app.models import PipelineJob

logger = get_logger(__name__)

_LOCK = threading.Lock()

STALE_JOB_MINUTES = 20


class JobConflict(RuntimeError):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime | None) -> datetime | None:
    """Treat a naive timestamp from SQLite as UTC."""
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def reap_stale_jobs(max_age_minutes: int = STALE_JOB_MINUTES) -> int:
    """Fail jobs that an earlier instance left in ``queued`` or ``running``.

    Jobs run in a thread, so a restart or a spin-down kills them without a
    status change. The row would then block every later run of the same kind
    (``start_job`` rejects a concurrent run). Startup calls this once.
    """
    db = SessionLocal()
    try:
        cutoff = _now().timestamp() - max_age_minutes * 60
        active = db.query(PipelineJob).filter(
            PipelineJob.status.in_(["queued", "running"])
        ).all()
        stale = []
        for job in active:
            stamp = _as_utc(job.started_at or job.created_at)
            if stamp is not None and stamp.timestamp() >= cutoff:
                continue
            job.status = "failed"
            job.stage = "failed"
            job.error = "interrupted: the instance stopped while this job was running"
            job.message = "Job interrupted by an instance restart"
            job.finished_at = _now()
            job.logs = list(job.logs or []) + [
                {"ts": _now().isoformat(), "stage": "failed", "message": job.error}
            ]
            stale.append(job)
        if stale:
            db.commit()
            logger.warning("marked %d interrupted job(s) as failed", len(stale))
        return len(stale)
    except Exception:  # noqa: BLE001 - startup must not fail because of this
        db.rollback()
        logger.exception("could not clear interrupted jobs")
        return 0
    finally:
        db.close()


def active_job(db: Session, kind: str) -> PipelineJob | None:
    return (
        db.query(PipelineJob)
        .filter(PipelineJob.kind == kind, PipelineJob.status.in_(["queued", "running"]))
        .order_by(PipelineJob.id.desc())
        .first()
    )


def start_job(kind: str, config: dict, target: Callable[..., dict], *, allow_concurrent: bool = False) -> str:
    db = SessionLocal()
    try:
        with _LOCK:
            existing = active_job(db, kind)
            if existing and not allow_concurrent:
                raise JobConflict(f"job '{kind}' is already {existing.status} ({existing.uid})")
            job = PipelineJob(kind=kind, config=config, status="queued", stage="queued",
                              message="Queued", logs=[])
            db.add(job)
            db.commit()
            uid = job.uid
    finally:
        db.close()

    thread = threading.Thread(target=_execute, args=(uid, target), daemon=True,
                              name=f"job-{kind}-{uid[:8]}")
    thread.start()
    return uid


def _execute(uid: str, target: Callable[..., dict]) -> None:
    db = SessionLocal()
    try:
        job = db.query(PipelineJob).filter(PipelineJob.uid == uid).one()
        job.status = "running"
        job.stage = "starting"
        job.started_at = _now()
        job.message = "Worker started"
        db.commit()

        def progress(stage: str, pct: float, message: str, log: str | None = None) -> None:
            job.stage = stage
            job.progress = max(0.0, min(100.0, float(pct)))
            job.message = message
            if log:
                job.logs = list(job.logs or []) + [
                    {"ts": _now().isoformat(), "stage": stage, "message": log}
                ]
            db.commit()

        result = target(db, progress) or {}
        job.result = result
        job.status = "succeeded"
        job.stage = "complete"
        job.progress = 100.0
        job.message = "Completed successfully"
        job.logs = list(job.logs or []) + [
            {"ts": _now().isoformat(), "stage": "complete", "message": "Job completed"}
        ]
        job.finished_at = _now()
        db.commit()
    except Exception as exc:  # noqa: BLE001 - failure is part of the job contract
        logger.exception("job %s failed", uid)
        db.rollback()
        job = db.query(PipelineJob).filter(PipelineJob.uid == uid).one()
        job.status = "failed"
        job.stage = "failed"
        job.error = f"{type(exc).__name__}: {exc}"
        job.message = "Job failed"
        job.result = job.result or {}
        job.logs = list(job.logs or []) + [
            {
                "ts": _now().isoformat(),
                "stage": "failed",
                "message": f"{type(exc).__name__}: {exc}",
                "traceback": traceback.format_exc()[-4000:],
            }
        ]
        job.finished_at = _now()
        db.commit()
    finally:
        db.close()


def serialize_job(job: PipelineJob, include_logs: bool = True) -> dict:
    return {
        "uid": job.uid,
        "kind": job.kind,
        "status": job.status,
        "stage": job.stage,
        "progress": job.progress,
        "message": job.message,
        "config": job.config,
        "result": job.result,
        "error": job.error,
        "logs": (job.logs or []) if include_logs else (job.logs or [])[-20:],
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
    }
