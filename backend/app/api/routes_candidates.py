"""Candidate search, detail, history and live JPL opportunity endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.errors import to_http
from app.database.session import get_db
from app.models import Asteroid, Snapshot
from app.services import analysis, candidate_detail

router = APIRouter()

SORT_FIELDS = {
    "des": Asteroid.des,
    "min_dv": Asteroid.min_dv_km_s,
    "duration": Asteroid.min_dv_duration_days,
    "diameter": Asteroid.diameter_km,
    "occ": Asteroid.occ,
    "completeness": Asteroid.completeness,
}


@router.get("/asteroids")
def list_asteroids(
    search: str | None = None,
    sort: str = Query(default="des"),
    order: str = Query(default="asc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    snapshot_uid: str | None = None,
    db: Session = Depends(get_db),
):
    try:
        snapshot = analysis.resolve_snapshot(db, snapshot_uid)
    except Exception as exc:  # noqa: BLE001
        raise to_http(exc)
    query = db.query(Asteroid).filter(Asteroid.snapshot_id == snapshot.id)
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(or_(Asteroid.des.ilike(like), Asteroid.fullname.ilike(like),
                                 Asteroid.spkid.ilike(like)))
    column = SORT_FIELDS.get(sort)
    if column is None:
        raise HTTPException(status_code=422, detail=f"sort must be one of {sorted(SORT_FIELDS)}")
    query = query.order_by(column.desc() if order == "desc" else column.asc())
    total = query.count()
    rows = query.offset((page - 1) * page_size).limit(page_size).all()
    return {
        "dataset": analysis.dataset_meta(db, snapshot),
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, (total + page_size - 1) // page_size),
        "candidates": [analysis.candidate_row(a) for a in rows],
    }


@router.get("/asteroids/{asteroid_id}")
def get_asteroid(
    asteroid_id: int,
    refresh: bool = False,
    normalization: str = "minmax",
    db: Session = Depends(get_db),
):
    try:
        return candidate_detail.candidate_detail(db, asteroid_id, normalization=normalization,
                                                 refresh=refresh)
    except Exception as exc:  # noqa: BLE001
        raise to_http(exc)


@router.get("/asteroids/{asteroid_id}/history")
def get_history(asteroid_id: int, db: Session = Depends(get_db)):
    asteroid = db.query(Asteroid).filter(Asteroid.id == asteroid_id).first()
    if asteroid is None:
        raise HTTPException(status_code=404, detail=f"candidate {asteroid_id} not found")
    history = []
    for other in db.query(Asteroid).filter(Asteroid.des == asteroid.des).order_by(Asteroid.id).all():
        snapshot = db.query(Snapshot).filter(Snapshot.id == other.snapshot_id).first()
        history.append({
            "snapshot_uid": snapshot.uid if snapshot else None,
            "retrieved_at": snapshot.created_at.isoformat() if snapshot and snapshot.created_at else None,
            "min_dv_km_s": other.min_dv_km_s,
            "min_dv_duration_days": other.min_dv_duration_days,
            "diameter_km": other.diameter_km,
            "occ": other.occ,
        })
    return {"des": asteroid.des, "history": history}


@router.get("/asteroids/{asteroid_id}/opportunities")
def get_opportunities(asteroid_id: int, refresh: bool = False, db: Session = Depends(get_db)):
    asteroid = db.query(Asteroid).filter(Asteroid.id == asteroid_id).first()
    if asteroid is None:
        raise HTTPException(status_code=404, detail=f"candidate {asteroid_id} not found")
    record = candidate_detail.nhats_detail(asteroid.des, refresh=refresh)
    from app.services import nhats

    payload = record.get("payload") or {}
    return {
        "des": asteroid.des,
        "available": bool(payload),
        "records": nhats.normalise_opportunities(payload) if payload else [],
        "retrieved_at": record.get("fetched_at"),
        "cached": record.get("cached"),
        "error": record.get("error"),
        "note": (
            "Opportunity records are separate trajectories. Delta-v and duration from different "
            "records are never combined into one artificial mission profile."
        ),
    }
