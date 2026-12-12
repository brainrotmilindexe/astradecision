"""Scoring, ranking, Pareto, Monte Carlo, sensitivity, statistics and comparison."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.errors import to_http
from app.database.session import get_db
from app.models import AnalysisRun
from app.schemas.requests import (
    CompareRequest,
    FindingsRequest,
    MonteCarloRequest,
    ParetoRequest,
    RankingRequest,
    SensitivityRequest,
    SnapshotComparisonRequest,
    StatisticsRequest,
)
from app.services import analysis, snapshot_compare

router = APIRouter()


def _run(db: Session, fn, request) -> dict:
    try:
        return fn(db, request.model_dump())
    except Exception as exc:  # noqa: BLE001
        raise to_http(exc)


@router.post("/analysis/rank")
def rank(request: RankingRequest, db: Session = Depends(get_db)):
    return _run(db, analysis.run_ranking, request)


@router.post("/analysis/pareto")
def pareto(request: ParetoRequest, db: Session = Depends(get_db)):
    return _run(db, analysis.run_pareto, request)


@router.post("/analysis/monte-carlo")
def monte_carlo(request: MonteCarloRequest, db: Session = Depends(get_db)):
    return _run(db, analysis.run_monte_carlo, request)


@router.post("/analysis/findings")
def findings(request: FindingsRequest, db: Session = Depends(get_db)):
    return _run(db, analysis.run_findings, request)


@router.post("/analysis/sensitivity")
def sensitivity(request: SensitivityRequest, db: Session = Depends(get_db)):
    return _run(db, analysis.run_sensitivity, request)


@router.post("/analysis/statistics")
def statistics(request: StatisticsRequest, db: Session = Depends(get_db)):
    return _run(db, analysis.run_statistics, request)


@router.post("/analysis/snapshot-comparison")
def snapshot_comparison(request: SnapshotComparisonRequest, db: Session = Depends(get_db)):
    try:
        return snapshot_compare.compare_snapshots(db, request.model_dump())
    except Exception as exc:  # noqa: BLE001
        raise to_http(exc)


@router.post("/analysis/compare")
def compare(request: CompareRequest, db: Session = Depends(get_db)):
    payload = request.model_dump()
    payload["candidate_ids"] = request.candidate_ids
    try:
        return analysis.run_compare(db, payload)
    except Exception as exc:  # noqa: BLE001
        raise to_http(exc)


@router.get("/analysis/runs")
def list_runs(kind: str | None = None, limit: int = Query(default=50, ge=1, le=200),
              db: Session = Depends(get_db)):
    query = db.query(AnalysisRun)
    if kind:
        query = query.filter(AnalysisRun.kind == kind)
    runs = query.order_by(AnalysisRun.created_at.desc()).limit(limit).all()
    return {
        "runs": [
            {
                "uid": r.uid,
                "kind": r.kind,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "snapshot_id": r.snapshot_id,
                "config": r.config,
                "seed": r.seed,
                "duration_ms": r.duration_ms,
                "software_version": r.software_version,
                "model_version": r.model_version,
                "input_digest": r.input_digest,
                "summary": {
                    "candidates": len((r.result or {}).get("candidates", [])),
                    "simulations": (r.result or {}).get("simulations"),
                    "pareto_count": ((r.result or {}).get("summary") or {}).get("pareto_count")
                    if isinstance(r.result, dict) else None,
                },
            }
            for r in runs
        ]
    }


@router.get("/analysis/runs/{uid}")
def get_run(uid: str, db: Session = Depends(get_db)):
    run = db.query(AnalysisRun).filter(AnalysisRun.uid == uid).first()
    if run is None:
        raise HTTPException(status_code=404, detail=f"analysis run {uid} not found")
    return {
        "uid": run.uid,
        "kind": run.kind,
        "created_at": run.created_at.isoformat() if run.created_at else None,
        "config": run.config,
        "result": run.result,
        "seed": run.seed,
        "software_version": run.software_version,
        "model_version": run.model_version,
        "input_digest": run.input_digest,
        "duration_ms": run.duration_ms,
    }


@router.delete("/analysis/runs/{uid}")
def delete_run(uid: str, db: Session = Depends(get_db)):
    run = db.query(AnalysisRun).filter(AnalysisRun.uid == uid).first()
    if run is None:
        raise HTTPException(status_code=404, detail=f"analysis run {uid} not found")
    db.delete(run)
    db.commit()
    return {"deleted": uid}
