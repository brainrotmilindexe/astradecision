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


class JobConflict(RuntimeError):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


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
