"""Pipeline control: acquisition jobs, analysis jobs, logs and retries."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.errors import to_http
from app.core.config import APP_VERSION
from app.database.session import get_db
from app.models import PipelineJob
from app.schemas.requests import (
    JobRequest,
    MonteCarloRequest,
    ParetoRequest,
    RankingRequest,
    RefreshRequest,
    SensitivityRequest,
)
from app.services import acquisition, analysis, jobs

router = APIRouter()

STAGE_TOTALS = {
    "acquire": ["connectivity", "nhats_retrieval", "sbdb_retrieval", "raw_snapshot",
                "matching", "cleaning", "validation", "persistence", "complete"],
    "rank": ["prepare", "normalize", "score", "pareto", "persist", "complete"],
    "monte_carlo": ["prepare", "sample", "rank", "aggregate", "persist", "complete"],
}


def _target_acquire(db, progress, config):
    def forward(stage, pct, message, log=None):
        progress(stage, pct, message, log)

    snapshot = acquisition.acquire_snapshot(db, config, forward)
    return {
        "snapshot_uid": snapshot.uid,
        "counts": {
            "nhats": snapshot.nhats_count,
            "sbdb": snapshot.sbdb_count,
            "matched": snapshot.matched_count,
            "eligible": snapshot.eligible_count,
            "excluded": snapshot.excluded_count,
        },
    }


def _target_connectivity(db, progress, config):
    progress("connectivity", 10, "Probing public JPL endpoints")
    health = acquisition.check_connectivity()
    progress("complete", 100, "Connectivity checks finished")
    return health


def _target_rank(db, progress, config):
    progress("prepare", 10, "Preparing dataset and criteria")
    result = analysis.run_ranking(db, {**config, "persist": True})
    progress("persist", 90, "Stored analysis run")
    progress("complete", 100, "Ranking complete")
    return {"analysis_uid": result["analysis_uid"], "population": result["population"],
            "top": result["top"][:5]}


def _target_pareto(db, progress, config):
    progress("prepare", 10, "Preparing dataset")
    result = analysis.run_pareto(db, config)
    progress("complete", 100, "Pareto analysis complete")
    return {"analysis_uid": result["analysis_uid"], "summary": result["summary"]}


def _target_monte_carlo(db, progress, config):
    simulations = config.get("simulations", 10000)
    progress("prepare", 5, "Preparing normalized matrix")
    progress("sample", 20, f"Sampling {simulations} Dirichlet weight vectors")
    result = analysis.run_monte_carlo(db, config)
    progress("aggregate", 85, "Aggregating rank statistics")
    progress("complete", 100, "Monte Carlo analysis complete")
    return {"analysis_uid": result["analysis_uid"], "stability": result["result"]["stability"],
            "simulations": result["result"]["simulations"]}


def _target_sensitivity(db, progress, config):
    progress("prepare", 10, "Preparing sensitivity sweeps")
    result = analysis.run_sensitivity(db, config)
    progress("complete", 100, "Sensitivity analysis complete")
    return {"analysis_uid": result["analysis_uid"],
            "normalization_spearman": result["result"]["normalization_comparison"]["spearman_between_methods"]}


def _validated_config(kind: str, config: dict) -> dict:
    if kind == "acquire":
        return RefreshRequest(**config).model_dump()
    if kind == "connectivity":
        return {}
    if kind == "rank":
        return RankingRequest(**config).model_dump()
    if kind == "pareto":
        return ParetoRequest(**config).model_dump()
    if kind == "monte_carlo":
        return MonteCarloRequest(**config).model_dump()
    if kind == "sensitivity":
        return SensitivityRequest(**config).model_dump()
    raise HTTPException(status_code=422, detail=f"unsupported job kind '{kind}'")


def launch(kind: str, config: dict) -> str:
    validated = _validated_config(kind, config)
    try:
        if kind == "acquire":
            return jobs.start_job(kind, validated, lambda db, p: _target_acquire(db, p, validated))
        if kind == "connectivity":
            return jobs.start_job(kind, validated, lambda db, p: _target_connectivity(db, p, validated),
                                  allow_concurrent=True)
        if kind == "rank":
            return jobs.start_job(kind, validated, lambda db, p: _target_rank(db, p, validated))
        if kind == "pareto":
            return jobs.start_job(kind, validated, lambda db, p: _target_pareto(db, p, validated))
        if kind == "monte_carlo":
            return jobs.start_job(kind, validated, lambda db, p: _target_monte_carlo(db, p, validated))
        if kind == "sensitivity":
            return jobs.start_job(kind, validated, lambda db, p: _target_sensitivity(db, p, validated))
    except Exception as exc:  # noqa: BLE001
        raise to_http(exc)
    raise HTTPException(status_code=422, detail="unsupported job kind")


@router.post("/pipeline/jobs", status_code=202)
def create_job(request: JobRequest):
    kind = request.kind
    uid = launch(kind, request.config)
    return {"uid": uid, "kind": kind, "status": "queued"}


@router.get("/pipeline/jobs")
def list_jobs(limit: int = Query(default=30, ge=1, le=200), kind: str | None = None,
              db: Session = Depends(get_db)):
    query = db.query(PipelineJob)
    if kind:
        query = query.filter(PipelineJob.kind == kind)
    jobs_list = query.order_by(PipelineJob.created_at.desc()).limit(limit).all()
    return {
        "jobs": [jobs.serialize_job(j, include_logs=False) for j in jobs_list],
        "stage_totals": STAGE_TOTALS,
        "software_version": APP_VERSION,
    }


@router.get("/pipeline/jobs/{uid}")
def get_job(uid: str, db: Session = Depends(get_db)):
    job = db.query(PipelineJob).filter(PipelineJob.uid == uid).first()
    if job is None:
        raise HTTPException(status_code=404, detail=f"job {uid} not found")
    return jobs.serialize_job(job)


@router.post("/pipeline/jobs/{uid}/retry", status_code=202)
def retry_job(uid: str, db: Session = Depends(get_db)):
    job = db.query(PipelineJob).filter(PipelineJob.uid == uid).first()
    if job is None:
        raise HTTPException(status_code=404, detail=f"job {uid} not found")
    if job.status in ("queued", "running"):
        raise HTTPException(status_code=409, detail="job is still active")
    new_uid = launch(job.kind, job.config or {})
    return {"uid": new_uid, "retried_from": uid, "kind": job.kind, "status": "queued"}
