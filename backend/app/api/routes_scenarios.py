"""Saved analytical scenarios: create, list, run, reproduce, delete."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from app.api.errors import to_http
from app.database.session import get_db
from app.models import AnalysisRun, Scenario
from app.services import analysis
from app.services.math_engine import CRITERIA, DEFAULT_CRITERIA

router = APIRouter()


class ScenarioCreate(BaseModel):
    """A named, reproducible analysis configuration."""

    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    snapshot_uid: str | None = Field(default=None, max_length=64)
    criteria: list[str] = Field(default_factory=lambda: list(DEFAULT_CRITERIA))
    weights: dict[str, float] = Field(default_factory=dict)
    normalization: str = "minmax"
    filters: dict = Field(default_factory=dict)

    @field_validator("criteria")
    @classmethod
    def criteria_are_real(cls, value):
        if not value:
            raise ValueError("at least one criterion must be active")
        if len(set(value)) != len(value):
            raise ValueError("criteria must not contain duplicates")
        unknown = [key for key in value if key not in CRITERIA]
        if unknown:
            raise ValueError(f"unknown criteria: {', '.join(unknown)}")
        return value

    @field_validator("normalization")
    @classmethod
    def normalization_is_real(cls, value):
        if value not in ("minmax", "percentile"):
            raise ValueError("normalization must be 'minmax' or 'percentile'")
        return value

    @model_validator(mode="after")
    def weights_are_valid(self):
        criteria = list(self.criteria)
        weights = dict(self.weights or {})
        if not weights:
            weights = {key: round(1.0 / len(criteria), 10) for key in criteria}
        unknown = [key for key in weights if key not in criteria]
        if unknown:
            raise ValueError(f"weights given for inactive criteria: {', '.join(unknown)}")
        missing = [key for key in criteria if key not in weights]
        if missing:
            raise ValueError(f"missing weight for active criteria: {', '.join(missing)}")
        if any(value < 0 for value in weights.values()):
            raise ValueError("weights must be non-negative")
        total = sum(weights.values())
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"weights must sum to 1.0 (received {total:.6f})")
        self.weights = weights
        return self


class ScenarioUpdate(ScenarioCreate):
    pass


def serialize(scenario: Scenario) -> dict:
    return {
        "uid": scenario.uid,
        "name": scenario.name,
        "description": scenario.description,
        "snapshot_uid": scenario.snapshot_uid,
        "criteria": scenario.criteria,
        "weights": scenario.weights,
        "normalization": scenario.normalization,
        "filters": scenario.filters,
        "last_run_uid": scenario.last_run_uid,
        "last_run_at": scenario.last_run_at.isoformat() if scenario.last_run_at else None,
        "created_at": scenario.created_at.isoformat() if scenario.created_at else None,
        "updated_at": scenario.updated_at.isoformat() if scenario.updated_at else None,
    }


def _get(db: Session, uid: str) -> Scenario:
    scenario = db.query(Scenario).filter(Scenario.uid == uid).first()
    if scenario is None:
        raise HTTPException(status_code=404, detail="scenario not found")
    return scenario


@router.get("/scenarios")
def list_scenarios(db: Session = Depends(get_db)):
    rows = db.query(Scenario).order_by(Scenario.updated_at.desc()).all()
    return {"scenarios": [serialize(row) for row in rows], "count": len(rows)}


@router.post("/scenarios", status_code=201)
def create_scenario(body: ScenarioCreate, db: Session = Depends(get_db)):
    scenario = Scenario(
        name=body.name.strip(),
        description=body.description,
        snapshot_uid=body.snapshot_uid,
        criteria=list(body.criteria),
        weights=dict(body.weights),
        normalization=body.normalization,
        filters=dict(body.filters),
    )
    db.add(scenario)
    db.commit()
    db.refresh(scenario)
    return serialize(scenario)


@router.get("/scenarios/{uid}")
def get_scenario(uid: str, db: Session = Depends(get_db)):
    return serialize(_get(db, uid))


@router.put("/scenarios/{uid}")
def update_scenario(uid: str, body: ScenarioUpdate, db: Session = Depends(get_db)):
    scenario = _get(db, uid)
    scenario.name = body.name.strip()
    scenario.description = body.description
    scenario.snapshot_uid = body.snapshot_uid
    scenario.criteria = list(body.criteria)
    scenario.weights = dict(body.weights)
    scenario.normalization = body.normalization
    scenario.filters = dict(body.filters)
    db.commit()
    db.refresh(scenario)
    return serialize(scenario)


@router.delete("/scenarios/{uid}")
def delete_scenario(uid: str, db: Session = Depends(get_db)):
    scenario = _get(db, uid)
    db.delete(scenario)
    db.commit()
    return {"deleted": uid}


@router.post("/scenarios/{uid}/run")
def run_scenario(uid: str, db: Session = Depends(get_db)):
    """Execute the saved configuration through the real ranking engine.

    The run is persisted, so its report can be generated later and the exact
    configuration is recoverable from the analysis-run record.
    """
    scenario = _get(db, uid)
    request = {
        "snapshot_uid": scenario.snapshot_uid,
        "criteria": scenario.criteria,
        "weights": scenario.weights,
        "normalization": scenario.normalization,
        "filters": scenario.filters or {},
        "include_baseline": True,
        "persist": True,
        "limit": 200,
    }
    try:
        result = analysis.run_ranking(db, request)
    except Exception as exc:  # noqa: BLE001 - surfaced as a structured HTTP error
        raise to_http(exc)

    scenario.last_run_uid = result.get("analysis_uid")
    scenario.last_run_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(scenario)

    return {
        "scenario": serialize(scenario),
        "analysis": result,
        "report": {
            "markdown": f"/api/reports/{result.get('analysis_uid')}.md",
            "json": f"/api/reports/{result.get('analysis_uid')}.json",
        },
    }


@router.get("/scenarios/{uid}/runs")
def scenario_runs(uid: str, db: Session = Depends(get_db)):
    """History of runs produced from this scenario configuration."""
    scenario = _get(db, uid)
    if not scenario.last_run_uid:
        return {"runs": []}
    run = db.query(AnalysisRun).filter(AnalysisRun.uid == scenario.last_run_uid).first()
    return {
        "runs": [] if run is None else [{
            "uid": run.uid, "kind": run.kind,
            "created_at": run.created_at.isoformat() if run.created_at else None,
            "duration_ms": run.duration_ms,
        }]
    }
