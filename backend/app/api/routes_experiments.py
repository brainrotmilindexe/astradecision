"""Read-only endpoints for recorded experiments."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.services import experiments

router = APIRouter()


@router.get("/experiments")
def list_experiments():
    return {"experiments": [experiments.experiment_one_summary()]}


@router.get("/experiments/{slug}")
def get_experiment(slug: str):
    if slug != experiments.SLUG:
        raise HTTPException(status_code=404, detail=f"experiment '{slug}' not found")
    return {
        "summary": experiments.experiment_one_summary(),
        "result": experiments.experiment_one(),
    }
