"""Scientific computation, research snapshots, manuscripts and evidence exports."""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import NeoObject
from app.models.research import PaperDocument, ResearchSnapshot
from app.services import calculations as calc
from app.services import experiments as experiments_service
from app.services import figures, neo_catalog, paper as paper_service, provenance, research_data
from app.services import analysis

router = APIRouter()


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------
class BatchRequest(BaseModel):
    identifiers: list[str] = Field(min_length=1, max_length=50)
    assumed_albedo: float | None = Field(default=None, gt=0, le=1)


class SnapshotRequest(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=2000)
    dataset_kind: str = "nhats"
    criteria: list[str] | None = None
    weights: dict[str, float] | None = None
    normalization: str = "minmax"
    filters: dict = Field(default_factory=dict)
    simulations: int = Field(default=2000, ge=100, le=20000)
    seed: int = 20261129
    top_k: int = Field(default=10, ge=1, le=50)
    snapshot_uid: str | None = None
    frozen: bool = False


class ExperimentRequest(BaseModel):
    snapshot_uid: str | None = None
    simulations: int = Field(default=2000, ge=100, le=20000)
    seed: int = 20261129


# ---------------------------------------------------------------------------
# Computation engine
# ---------------------------------------------------------------------------
@router.get("/compute/registry")
def computation_registry():
    return calc.registry_payload()


@router.get("/compute/asteroid/{identifier}")
def compute_asteroid(
    identifier: str,
    assumed_albedo: float | None = Query(default=None, gt=0, le=1),
    include_analysis: bool = True,
    store: bool = True,
    db: Session = Depends(get_db),
):
    try:
        profile = provenance.build_profile(db, identifier, assumed_albedo, include_analysis)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    dataset_uid = (
        (profile["reliability"].get("dataset", {}).get("catalogue_snapshot") or {}).get("uid")
        or (profile["reliability"].get("dataset", {}).get("nhats_snapshot") or {}).get("uid")
    )
    if store:
        profile["stored"] = provenance.store_profile(db, profile, dataset_uid)
    profile["dataset_uid"] = dataset_uid
    return profile


@router.post("/compute/batch")
def compute_batch(request: BatchRequest, format: str = "json", db: Session = Depends(get_db)):
    rows, results, errors = [], [], []
    for identifier in request.identifiers:
        try:
            profile = provenance.build_profile(db, identifier, request.assumed_albedo,
                                               include_analysis=False)
        except LookupError as exc:
            errors.append({"identifier": identifier, "error": str(exc)})
            continue
        sections = {section["key"]: section for section in profile["sections"]}
        orbital = {item["calculation_id"]: item for item in sections["orbital"]["items"]}
        physical = sections["physical"]["items"][0]
        source = {item["label"]: item["value"] for item in sections["source"]["items"]}

        def value_of(calc_id):
            item = orbital.get(calc_id) or {}
            return item.get("value")

        row = {
            "designation": profile["identity"]["designation"],
            "full_name": profile["identity"]["full_name"],
            "stable_id": profile["identity"]["stable_id"],
            "classification": profile["identity"]["classification"],
            "semi_major_axis_au": source.get("Semi-major axis"),
            "eccentricity": source.get("Eccentricity"),
            "inclination_deg": source.get("Inclination"),
            "perihelion_au": value_of("orbital.perihelion"),
            "aphelion_au": value_of("orbital.aphelion"),
            "period_days": value_of("orbital.period"),
            "mean_motion_deg_day": value_of("orbital.mean_motion"),
            "specific_energy_au2_day2": value_of("orbital.specific_energy"),
            "derived_group": value_of("orbital.group_check"),
            "diameter_km": physical.get("value"),
            "diameter_status": physical.get("status"),
            "calculated_status": profile["status_summary"],
        }
        rows.append(row)
        results.append({
            "identifier": identifier,
            "designation": row["designation"],
            "status_summary": profile["status_summary"],
            "reliability": profile["reliability"]["validation_warnings"],
        })

    if format == "csv":
        buffer = io.StringIO()
        fieldnames = list(rows[0].keys()) if rows else ["designation"]
        writer = csv.DictWriter(buffer, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: (json.dumps(v, sort_keys=True) if isinstance(v, dict) else v)
                             for k, v in row.items()})
        return Response(
            content=buffer.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="astradecision-batch-computation.csv"'},
        )
    return {
        "count": len(rows),
        "calculation_version": calc.CALCULATION_VERSION,
        "columns": list(rows[0].keys()) if rows else [],
        "results": results,
        "rows": rows,
        "errors": errors,
        "note": (
            "Every value is produced by the central computation engine from the stored "
            "source record. Nothing is typed in or estimated without a status label."
        ),
    }


@router.get("/compute/history/{identifier}")
def computation_history(identifier: str, db: Session = Depends(get_db)):
    return provenance.history(db, identifier)


# ---------------------------------------------------------------------------
# Research snapshots
# ---------------------------------------------------------------------------
def _load_snapshot(db: Session, uid: str) -> ResearchSnapshot:
    snapshot = db.query(ResearchSnapshot).filter(ResearchSnapshot.uid == uid).first()
    if snapshot is None:
        raise HTTPException(status_code=404, detail=f"research snapshot '{uid}' not found")
    return snapshot


@router.get("/research/overview")
def research_overview(db: Session = Depends(get_db)):
    snapshots = db.query(ResearchSnapshot).order_by(ResearchSnapshot.created_at.desc()).limit(50).all()
    papers = db.query(PaperDocument).order_by(PaperDocument.created_at.desc()).limit(50).all()
    catalogue = neo_catalog.latest_catalog(db)
    nhats = analysis.latest_snapshot(db)
    return {
        "calculation_version": calc.CALCULATION_VERSION,
        "datasets": {
            "catalogue": {
                "uid": catalogue.uid if catalogue else None,
                "object_count": catalogue.object_count if catalogue else 0,
            },
            "nhats": {
                "uid": nhats.uid if nhats else None,
                "eligible_count": nhats.eligible_count if nhats else 0,
            },
        },
        "snapshots": [research_data.serialize(s) for s in snapshots],
        "papers": [paper_service.serialize_paper(p) for p in papers],
        "experiments": [definition["summary"] for definition in EXPERIMENTS],
    }


@router.post("/research/snapshots")
def create_snapshot(request: SnapshotRequest, db: Session = Depends(get_db)):
    config = {
        "dataset_kind": request.dataset_kind,
        "criteria": request.criteria,
        "weights": request.weights,
        "normalization": request.normalization,
        "filters": request.filters or {},
        "simulations": request.simulations,
        "seed": request.seed,
        "top_k": request.top_k,
        "snapshot_uid": request.snapshot_uid,
    }
    try:
        snapshot = research_data.create_snapshot(db, request.name, request.description, config,
                                                 frozen=request.frozen)
    except (LookupError, ValueError) as exc:
        raise HTTPException(status_code=422 if isinstance(exc, ValueError) else 404,
                            detail=str(exc)) from exc
    return research_data.serialize(snapshot, include_outputs=True)


@router.get("/research/snapshots")
def list_snapshots(db: Session = Depends(get_db)):
    rows = db.query(ResearchSnapshot).order_by(ResearchSnapshot.created_at.desc()).all()
    return {"count": len(rows), "snapshots": [research_data.serialize(s) for s in rows]}


@router.get("/research/snapshots/{uid}")
def get_snapshot(uid: str, db: Session = Depends(get_db)):
    snapshot = _load_snapshot(db, uid)
    payload = research_data.serialize(snapshot, include_outputs=True)
    payload["verify"] = {
        "stored_checksum": snapshot.checksum,
        "recomputed_checksum": research_data.checksum(snapshot.outputs),
    }
    return payload


@router.post("/research/snapshots/{uid}/reproduce")
def reproduce_snapshot(uid: str, db: Session = Depends(get_db)):
    snapshot = _load_snapshot(db, uid)
    try:
        return research_data.reproduce(db, snapshot)
    except (LookupError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/research/snapshots/{uid}/paper")
def generate_paper(uid: str, db: Session = Depends(get_db)):
    snapshot = _load_snapshot(db, uid)
    document = paper_service.create_paper(db, snapshot)
    verification = paper_service.verify_claims(snapshot, document.claims)
    payload = paper_service.serialize_paper(document, include_blocks=True)
    payload["verification"] = verification
    payload["markdown"] = document.markdown
    payload["claims_detail"] = document.claims
    return payload


@router.get("/research/papers")
def list_papers(db: Session = Depends(get_db)):
    rows = db.query(PaperDocument).order_by(PaperDocument.created_at.desc()).all()
    return {"count": len(rows), "papers": [paper_service.serialize_paper(p) for p in rows]}


@router.get("/research/papers/{uid}")
def get_paper(uid: str, db: Session = Depends(get_db)):
    document = db.query(PaperDocument).filter(PaperDocument.uid == uid).first()
    if document is None:
        raise HTTPException(status_code=404, detail="manuscript not found")
    payload = paper_service.serialize_paper(document, include_blocks=True)
    payload["markdown"] = document.markdown
    payload["claims_detail"] = document.claims
    return payload


@router.get("/research/papers/{uid}/claims")
def paper_claims(uid: str, db: Session = Depends(get_db)):
    document = db.query(PaperDocument).filter(PaperDocument.uid == uid).first()
    if document is None:
        raise HTTPException(status_code=404, detail="manuscript not found")
    snapshot = _load_snapshot(db, document.snapshot_uid)
    return {
        "paper_uid": document.uid,
        "snapshot_uid": snapshot.uid,
        "claims": document.claims,
        "verification": paper_service.verify_claims(snapshot, document.claims),
    }


@router.post("/research/papers/{uid}/approve")
def approve_paper(uid: str, db: Session = Depends(get_db)):
    document = db.query(PaperDocument).filter(PaperDocument.uid == uid).first()
    if document is None:
        raise HTTPException(status_code=404, detail="manuscript not found")
    snapshot = _load_snapshot(db, document.snapshot_uid)
    verification = paper_service.verify_claims(snapshot, document.claims)
    if not verification["verified"]:
        raise HTTPException(status_code=409, detail={
            "message": "the manuscript contains claims that no longer match the snapshot",
            **verification,
        })
    document.approved = True
    db.commit()
    return {"uid": document.uid, "approved": True, "verification": verification}


@router.get("/research/papers/{uid}/file/{fmt}")
def paper_file(uid: str, fmt: str, db: Session = Depends(get_db)):
    document = db.query(PaperDocument).filter(PaperDocument.uid == uid).first()
    if document is None:
        raise HTTPException(status_code=404, detail="manuscript not found")
    snapshot = _load_snapshot(db, document.snapshot_uid)
    verification = paper_service.verify_claims(snapshot, document.claims)
    stamp = document.created_at.strftime("%Y%m%d") if document.created_at else "manuscript"
    base = f"astradecision-manuscript-v{document.version}-{stamp}"
    if fmt == "md":
        return Response(
            content=document.markdown,
            media_type="text/markdown",
            headers={"Content-Disposition": f'attachment; filename="{base}.md"'},
        )
    if fmt == "json":
        payload = {
            "manuscript": paper_service.serialize_paper(document),
            "title": document.title,
            "snapshot_uid": document.snapshot_uid,
            "snapshot_checksum": document.snapshot_checksum,
            "blocks": document.blocks,
            "claims": document.claims,
            "verification": verification,
            "disclaimer": (
                "Exported from a stored research snapshot. Numerical values are read from "
                "that snapshot; this file is not a peer-reviewed publication."
            ),
        }
        return Response(
            content=json.dumps(payload, indent=2, default=str),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{base}.json"'},
        )
    if fmt == "docx":
        return Response(
            content=paper_service.render_docx(document.blocks),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="{base}.docx"'},
        )
    if fmt == "pdf":
        return Response(
            content=paper_service.render_pdf(document.blocks),
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{base}.pdf"'},
        )
    if fmt == "csv":
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["claim_id", "section", "label", "value", "unit", "path",
                         "calculation_id", "status"])
        for claim in document.claims:
            writer.writerow([claim["id"], claim["section"], claim["label"],
                             claim.get("value"), claim["unit"], claim["path"],
                             claim["calculation_id"], claim["status"]])
        return Response(
            content=buffer.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{base}-claims.csv"'},
        )
    raise HTTPException(status_code=422, detail="format must be md, json, docx, pdf or csv")


@router.get("/research/snapshots/{uid}/figures/{name}.svg")
def snapshot_figure(uid: str, name: str, db: Session = Depends(get_db)):
    snapshot = _load_snapshot(db, uid)
    try:
        content = figures.render(name, snapshot)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(content=content, media_type="image/svg+xml")


@router.get("/research/consistency/{uid}")
def snapshot_consistency(uid: str, db: Session = Depends(get_db)):
    snapshot = _load_snapshot(db, uid)
    papers = db.query(PaperDocument).filter(PaperDocument.snapshot_uid == uid).all()
    return {
        "snapshot_uid": uid,
        "stored_checksum": snapshot.checksum,
        "recomputed_checksum": research_data.checksum(snapshot.outputs),
        "papers": [
            {
                "uid": p.uid,
                "version": p.version,
                "checksum": p.checksum,
                "claims": paper_service.verify_claims(snapshot, p.claims),
            }
            for p in papers
        ],
    }


@router.get("/research/impact")
def dataset_impact(dataset_uid: str = Query(min_length=2), db: Session = Depends(get_db)):
    return provenance.affected_by_dataset(db, dataset_uid)


# ---------------------------------------------------------------------------
# Research experiments E1-E6
# ---------------------------------------------------------------------------
EXPERIMENTS = [
    {
        "key": "E1",
        "summary": {
            "key": "E1", "title": "Accessibility constraints and candidate population",
            "status": "frozen",
            "note": "Recorded from two dedicated acquisitions; never recomputed in place.",
        },
    },
    {"key": "E2", "summary": {"key": "E2", "title": "Decision preference and weight sensitivity", "status": "recomputable"}},
    {"key": "E3", "summary": {"key": "E3", "title": "Monte Carlo uncertainty and robustness", "status": "recomputable"}},
    {"key": "E4", "summary": {"key": "E4", "title": "Pareto optimality and mission trade-offs", "status": "recomputable"}},
    {"key": "E5", "summary": {"key": "E5", "title": "Candidate population and dataset-size sensitivity", "status": "requires_two_datasets"}},
    {"key": "E6", "summary": {"key": "E6", "title": "Alternative ranking methods", "status": "recomputable"}},
]


@router.get("/research/experiments")
def list_experiments():
    return {"experiments": [definition["summary"] for definition in EXPERIMENTS]}


@router.post("/research/experiments/{key}/run")
def run_experiment(key: str, request: ExperimentRequest, db: Session = Depends(get_db)):
    key = key.upper()
    if key not in {definition["key"] for definition in EXPERIMENTS}:
        raise HTTPException(status_code=404, detail=f"unknown experiment '{key}'")
    started = datetime.now(timezone.utc)
    if key == "E1":
        return {
            "key": key, "status": "frozen",
            "recorded": experiments_service.experiment_one_summary(),
            "note": (
                "E1 compares two acquisitions. It is served from the frozen recorded bundle "
                "so the original evidence is preserved. Use E5 to document why a second "
                "population cannot be recomputed in one running instance."
            ),
        }
    if key == "E5":
        return {
            "key": key, "status": "not_available",
            "reason": (
                "E5 needs two complete acquisitions of different size in one instance. The "
                "platform stores one active NHATS snapshot at a time, so the experiment is "
                "documented as unavailable instead of being simulated."
            ),
            "recorded_reference": experiments_service.experiment_one_summary()["observations"],
        }

    if request.snapshot_uid:
        snapshot = _load_snapshot(db, request.snapshot_uid)
        outputs = snapshot.outputs
    else:
        try:
            outputs = research_data.build_outputs(db, {
                "simulations": request.simulations, "seed": request.seed,
            })
        except (LookupError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    if key == "E2":
        return {"key": key, "status": "computed", "sensitivity": outputs.get("sensitivity"),
                "config": outputs.get("config")}
    if key == "E3":
        return {"key": key, "status": "computed", "monte_carlo": outputs.get("monte_carlo"),
                "config": outputs.get("config")}
    if key == "E4":
        return {"key": key, "status": "computed", "pareto": outputs.get("pareto"),
                "ranking": (outputs.get("ranking") or {}).get("top"),
                "population": outputs.get("population")}
    return {"key": key, "status": "computed", "alternative_methods": outputs.get("alternative_methods"),
            "config": outputs.get("config"),
            "elapsed_ms": int((datetime.now(timezone.utc) - started).total_seconds() * 1000)}

