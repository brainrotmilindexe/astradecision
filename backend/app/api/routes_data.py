"""Health, dataset, audit and methodology endpoints."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import APP_VERSION, ROOT
from app.database.session import get_db
from app.models import Snapshot
from app.services import analysis, acquisition, math_engine as me
from app.api.errors import to_http

router = APIRouter()


@router.get("/health")
def health():
    return {
        "status": "ok",
        "app": "ASTRADECISION",
        "software_version": APP_VERSION,
        "model_version": me.MODEL_VERSION,
        "time": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/data/status")
def data_status(db: Session = Depends(get_db)):
    snapshot = analysis.latest_snapshot(db)
    custom_count = db.query(Snapshot).count()
    if snapshot is None:
        return {
            "has_data": False,
            "snapshot": None,
            "counts": {"snapshots": custom_count},
            "freshness_hours": None,
            "stale": None,
            "message": (
                "No verified dataset snapshot exists yet. Run the acquisition pipeline to retrieve "
                "live NASA/JPL NHATS and SBDB data. No substitute data is generated."
            ),
            "criteria": analysis.criterion_catalog(),
            "presets": analysis.PRESETS,
            "software_version": APP_VERSION,
            "model_version": me.MODEL_VERSION,
        }
    meta = analysis.dataset_meta(db, snapshot)
    created = snapshot.created_at
    if created and created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    age_hours = None
    if created:
        age_hours = round((datetime.now(timezone.utc) - created).total_seconds() / 3600.0, 2)
    report = snapshot.validation_report or {}
    return {
        "has_data": True,
        "snapshot": meta,
        "counts": {
            "snapshots": custom_count,
            "nhats_records": snapshot.nhats_count,
            "sbdb_records": snapshot.sbdb_count,
            "matched": snapshot.matched_count,
            "eligible": snapshot.eligible_count,
            "excluded": snapshot.excluded_count,
        },
        "freshness_hours": age_hours,
        "stale": bool(age_hours is not None and age_hours > 24 * 7),
        "source_health": snapshot.source_health,
        "missing_by_criterion": report.get("missing_by_criterion", {}),
        "diameter_sources": report.get("diameter_sources", {}),
        "criteria": analysis.criterion_catalog(),
        "presets": analysis.PRESETS,
        "software_version": APP_VERSION,
        "model_version": me.MODEL_VERSION,
    }


@router.get("/data/connectivity")
def connectivity():
    return {"checked_at": datetime.now(timezone.utc).isoformat(), "sources": acquisition.check_connectivity()}


@router.get("/datasets")
def list_datasets(db: Session = Depends(get_db)):
    snapshots = db.query(Snapshot).order_by(Snapshot.created_at.desc()).limit(50).all()
    latest = analysis.latest_snapshot(db)
    return {
        "datasets": [
            {
                **analysis.dataset_meta(db, s),
                "is_latest": bool(latest and latest.id == s.id),
            }
            for s in snapshots
        ]
    }


@router.get("/datasets/latest")
def latest_dataset(db: Session = Depends(get_db)):
    snapshot = analysis.latest_snapshot(db)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="no completed dataset snapshot exists yet")
    return analysis.dataset_meta(db, snapshot)


@router.get("/datasets/{uid}")
def get_dataset(uid: str, db: Session = Depends(get_db)):
    try:
        snapshot = analysis.resolve_snapshot(db, uid)
    except Exception as exc:  # noqa: BLE001
        raise to_http(exc)
    return {
        "dataset": analysis.dataset_meta(db, snapshot),
        "validation_report": snapshot.validation_report,
        "transformation_log": snapshot.transformation_log,
        "source_health": snapshot.source_health,
    }


@router.get("/data/audit")
def audit(snapshot_uid: str | None = None, db: Session = Depends(get_db)):
    try:
        return analysis.data_audit(db, snapshot_uid)
    except Exception as exc:  # noqa: BLE001
        raise to_http(exc)


@router.get("/data/raw/{kind}")
def raw_payload(kind: str, snapshot_uid: str | None = None, db: Session = Depends(get_db)):
    try:
        snapshot = analysis.resolve_snapshot(db, snapshot_uid)
    except Exception as exc:  # noqa: BLE001
        raise to_http(exc)
    mapping = {
        "nhats": snapshot.raw_nhats_path,
        "sbdb": snapshot.raw_sbdb_path,
        "requests": f"data/raw/{snapshot.uid}/requests.json",
    }
    if kind not in mapping:
        raise HTTPException(status_code=404, detail="raw payload kind must be 'nhats', 'sbdb' or 'requests'")
    relative = mapping[kind]
    if not relative:
        raise HTTPException(status_code=404, detail=f"no raw {kind} payload recorded for this snapshot")
    path = ROOT / relative
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"raw {kind} payload file is missing from storage")
    return FileResponse(path, filename=f"{snapshot.uid}_{kind}.json", media_type="application/json")


@router.get("/methodology")
def methodology(asteroid_id: int | None = None, db: Session = Depends(get_db)):
    payload = {
        "criteria": analysis.criterion_catalog(),
        "equations": {
            "rocket": {
                "latex": r"\Delta v = v_e \ln\left(\frac{m_0}{m_f}\right)",
                "description": (
                    "The ideal rocket equation relates achievable velocity change to exhaust velocity "
                    "and the wet-to-dry mass ratio. NHATS reports an achievable total delta-v for a "
                    "mission profile; converting it to propellant mass requires assumptions about "
                    "propulsion (Isp), spacecraft dry mass and margins that this platform deliberately "
                    "does not invent."
                ),
            },
            "diameter": {
                "latex": r"D = \frac{1329}{\sqrt{p_V}} 10^{-H/5}",
                "description": (
                    "Diameter in kilometres from absolute magnitude H and geometric albedo p_V. "
                    "Applied only when both values come from SBDB; otherwise a published diameter or "
                    "the flagged NHATS size interval midpoint is used."
                ),
            },
            "normalization": {
                "latex": r"z_i = \frac{x_i - x_{\min}}{x_{\max} - x_{\min}}",
                "cost_latex": r"z_i = \frac{x_{\max} - x_i}{x_{\max} - x_{\min}}",
                "description": (
                    "Min-max normalisation maps each criterion to [0,1] within the analysed "
                    "population. Cost criteria (delta-v, duration, OCC) are inverted so that higher "
                    "normalised values are always better. A constant criterion maps to the neutral "
                    "value 0.5 because it carries no discriminating information."
                ),
            },
            "weighted_sum": {
                "latex": r"S_i = \sum_j w_j z_{ij}",
                "constraints": r"w_j \ge 0,\ \sum_j w_j = 1",
                "description": (
                    "The composite score is the weighted sum of normalised criterion values. "
                    "Weights are validated to be non-negative and to sum to one across the active "
                    "criteria."
                ),
            },
            "monte_carlo": {
                "latex": r"\mathbf{w} \sim \mathrm{Dirichlet}(\boldsymbol{\alpha})",
                "description": (
                    "Weights are sampled from a Dirichlet distribution via normalised Gamma variates. "
                    "Each sample is constrained to the simplex and every candidate is re-scored and "
                    "re-ranked, producing Top-1/Top-k frequencies and rank moments."
                ),
            },
            "pareto": {
                "latex": r"a \succ b \iff \forall j\ a_j \ge b_j \ \wedge\ \exists j\ a_j > b_j",
                "description": (
                    "With cost criteria inverted, candidate a dominates b when it is at least as good "
                    "on every active criterion and strictly better on at least one. Non-dominated "
                    "candidates form the Pareto frontier."
                ),
            },
        },
        "limitations": [
            "NHATS accessibility is evaluated for the recorded query constraints, not globally.",
            "Delta-v and duration are taken from one NHATS opportunity record; opportunities are never mixed.",
            "Diameter is a coarse proxy for scientific potential; many small NHATS objects have no published diameter.",
            "OCC is an exploratory criterion describing orbit-fit quality, not navigation risk.",
            "Weighted-sum scoring imposes additive preference independence between criteria.",
            "Monte Carlo frequencies describe preference sensitivity, not physical mission probability.",
            "No trajectory propagation is performed by this platform; all delta-v and duration values come from JPL.",
        ],
        "missing_policy": me.MISSING_POLICY,
        "software_version": APP_VERSION,
        "model_version": me.MODEL_VERSION,
        "worked_example": None,
    }
    try:
        snapshot = analysis.latest_snapshot(db)
        if snapshot:
            criteria = list(me.DEFAULT_CRITERIA)
            dataset = analysis.build_dataset(db, snapshot, criteria, None)
            if dataset["rows"]:
                if asteroid_id is not None:
                    target = asteroid_id
                else:
                    ranked = analysis.compute_ranking(
                        dataset["rows"], dataset["matrix"], criteria,
                        {c: 1 / 3 for c in criteria}, "minmax"
                    )
                    top = next((c for c in ranked["candidates"] if c["pareto"]), ranked["candidates"][0])
                    target = top["id"]
                payload["worked_example"] = analysis.methodology_example(
                    db, target, criteria, {c: 1 / 3 for c in criteria}, "minmax"
                )
    except Exception as exc:  # noqa: BLE001
        payload["worked_example_error"] = str(exc)
    return payload


@router.get("/methodology/worked-example")
def worked_example(
    asteroid_id: int | None = Query(default=None),
    normalization: str = Query(default="minmax"),
    db: Session = Depends(get_db),
):
    criteria = list(me.DEFAULT_CRITERIA)
    try:
        snapshot = analysis.latest_snapshot(db)
        if snapshot is None:
            raise LookupError("no completed dataset snapshot exists yet")
        if asteroid_id is None:
            dataset = analysis.build_dataset(db, snapshot, criteria, None)
            ranked = analysis.compute_ranking(dataset["rows"], dataset["matrix"], criteria,
                                              {c: 1 / 3 for c in criteria}, normalization)
            asteroid_id = ranked["candidates"][0]["id"]
        return analysis.methodology_example(db, asteroid_id, criteria,
                                            {c: 1 / 3 for c in criteria}, normalization)
    except Exception as exc:  # noqa: BLE001
        raise to_http(exc)
