"""Catalogue analytics endpoints: relationships, population, similarity."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.services import explore, neo_catalog

router = APIRouter()

Variable = Literal[
    "a_au", "e", "i_deg", "q_au", "ad_au", "period_years",
    "h_mag", "diameter_km", "albedo", "condition_code",
]


def _snapshot(db: Session):
    snapshot = neo_catalog.latest_catalog(db)
    if snapshot is None:
        raise HTTPException(
            status_code=404,
            detail="no near-Earth object catalogue has been ingested yet",
        )
    return snapshot


@router.get("/explore/variables")
def explore_variables():
    return explore.variables_payload()


@router.get("/explore/scatter")
def explore_scatter(
    x: Variable = "a_au",
    y: Variable = "e",
    group: Literal["all", "Apollo", "Amor", "Aten", "Atira"] = "all",
    pha_only: bool = False,
    limit: int = Query(default=3000, ge=100, le=8000),
    db: Session = Depends(get_db),
):
    snapshot = _snapshot(db)
    try:
        return explore.scatter(db, snapshot, x, y, group, limit, pha_only)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/explore/population")
def explore_population(db: Session = Depends(get_db)):
    return explore.population(db, _snapshot(db))


@router.get("/explore/similar/{spkid}")
def explore_similar(
    spkid: str,
    k: int = Query(default=8, ge=1, le=25),
    db: Session = Depends(get_db),
):
    snapshot = _snapshot(db)
    try:
        return explore.similar(db, snapshot, spkid, k)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
