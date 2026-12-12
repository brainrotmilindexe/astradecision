"""Near-Earth object catalogue endpoints (broad SBDB domain).

These endpoints are intentionally separate from ``/api/asteroids`` and
``/api/analysis/*``, which serve the frozen NHATS mission-target research
population. Nothing here writes to that domain.
"""
from __future__ import annotations

import csv
import io
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database.session import SessionLocal, get_db
from app.models import NeoObject
from app.services import neo_catalog

router = APIRouter()

GROUPS = ("Apollo", "Amor", "Aten", "Atira")
EXPORT_COLUMNS = (
    "spkid", "pdes", "name", "orbit_class", "orbit_group", "pha",
    "a_au", "e", "i_deg", "om_deg", "w_deg", "ma_deg", "q_au", "ad_au",
    "period_days", "period_years", "epoch_jd", "h_mag", "diameter_km",
    "diameter_source", "albedo", "condition_code",
)


@router.get("/catalog/status")
def catalog_status(db: Session = Depends(get_db)):
    return neo_catalog.status_payload(db)


@router.get("/catalog/groups")
def catalog_groups():
    """Definitions actually used by the classifier, with counts taken from the data."""
    return {
        "definitions": [
            {"name": "Apollo", "code": "APO", "criterion": "a >= 1.0 AU and q <= 1.017 AU",
             "description": "Earth-crossing orbits with semi-major axis beyond Earth's."},
            {"name": "Amor", "code": "AMO", "criterion": "1.017 AU < q < 1.3 AU",
             "description": "Earth-approaching but not Earth-crossing under current elements."},
            {"name": "Aten", "code": "ATE", "criterion": "a < 1.0 AU and Q > 0.983 AU",
             "description": "Orbits mostly inside Earth's that still cross it near aphelion."},
            {"name": "Atira", "code": "IEO", "criterion": "Q < 0.983 AU",
             "description": "Interior-Earth objects; the whole orbit lies inside Earth's."},
        ],
        "thresholds_au": {
            "earth_perihelion": neo_catalog.EARTH_PERIHELION_AU,
            "earth_aphelion": neo_catalog.EARTH_APHELION_AU,
            "amor_outer": neo_catalog.AMOR_OUTER_AU,
        },
        "note": (
            "Groups are derived from the osculating elements and cross-checked against the "
            "published JPL orbit class. A disagreement is counted and flagged per object."
        ),
    }


@router.get("/catalog/objects")
def catalog_objects(
    search: str | None = Query(default=None, max_length=80),
    group: Literal["all", "Apollo", "Amor", "Aten", "Atira"] = "all",
    min_diameter: float | None = Query(default=None, ge=0),
    max_diameter: float | None = Query(default=None, ge=0),
    min_h: float | None = None,
    max_h: float | None = None,
    min_inclination: float | None = Query(default=None, ge=0, le=180),
    max_inclination: float | None = Query(default=None, ge=0, le=180),
    min_eccentricity: float | None = Query(default=None, ge=0, le=1),
    max_eccentricity: float | None = Query(default=None, ge=0, le=1),
    min_a: float | None = Query(default=None, ge=0),
    max_a: float | None = Query(default=None, ge=0),
    pha_only: bool = False,
    has_diameter: bool | None = None,
    class_mismatch: bool | None = None,
    sort: Literal["pdes", "spkid", "a_au", "e", "i_deg", "q_au", "ad_au", "period_years",
                  "diameter_km", "h_mag", "epoch_jd"] = "a_au",
    order: Literal["asc", "desc"] = "asc",
    page: int = Query(default=1, ge=1, le=10000),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    snapshot = neo_catalog.latest_catalog(db)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="no near-Earth object catalogue has been ingested yet")
    if min_diameter is not None and max_diameter is not None and min_diameter > max_diameter:
        raise HTTPException(status_code=422, detail="min_diameter must not exceed max_diameter")
    if min_a is not None and max_a is not None and min_a > max_a:
        raise HTTPException(status_code=422, detail="min_a must not exceed max_a")
    try:
        return neo_catalog.query_objects(
            db, snapshot,
            search=search, group=group, pha_only=pha_only, has_diameter=has_diameter,
            class_mismatch=class_mismatch,
            min_diameter=min_diameter, max_diameter=max_diameter, min_h=min_h, max_h=max_h,
            min_inclination=min_inclination, max_inclination=max_inclination,
            min_eccentricity=min_eccentricity, max_eccentricity=max_eccentricity,
            min_a=min_a, max_a=max_a, sort=sort, order=order, page=page, page_size=page_size,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/catalog/objects/{spkid}")
def catalog_object(spkid: str, db: Session = Depends(get_db)):
    snapshot = neo_catalog.latest_catalog(db)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="no near-Earth object catalogue has been ingested yet")
    term = spkid.strip()
    record = (
        db.query(NeoObject)
        .filter(NeoObject.catalog_id == snapshot.id, NeoObject.spkid == term)
        .first()
    )
    if record is None:
        # Accept the designation as well, so /catalog/433 and /catalog/2000%20SG344 work.
        record = (
            db.query(NeoObject)
            .filter(NeoObject.catalog_id == snapshot.id, NeoObject.pdes == term)
            .first()
        )
    if record is None:
        raise HTTPException(
            status_code=404,
            detail=f"no catalogue object matches SPK-ID or designation '{term}'",
        )
    return neo_catalog.object_detail(record, snapshot)


@router.get("/catalog/export.csv")
def catalog_export(
    search: str | None = None,
    group: Literal["all", "Apollo", "Amor", "Aten", "Atira"] = "all",
    min_diameter: float | None = None,
    max_diameter: float | None = None,
    pha_only: bool = False,
    class_mismatch: bool | None = None,
    db: Session = Depends(get_db),
):
    """Stream the filtered catalogue as CSV, with its provenance in a header comment."""
    snapshot = neo_catalog.latest_catalog(db)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="no near-Earth object catalogue has been ingested yet")

    def rows():
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow([f"# source: {snapshot.source_name} {snapshot.source_version}".strip()])
        writer.writerow([f"# endpoint: {snapshot.endpoint}"])
        writer.writerow([f"# retrieved_at: {snapshot.created_at.isoformat() if snapshot.created_at else ''}"])
        writer.writerow([f"# catalog_uid: {snapshot.uid}  checksum: {snapshot.checksum}"])
        writer.writerow([f"# filter: group={group} search={search or ''} "
                         f"diameter={min_diameter}..{max_diameter} pha_only={pha_only} "
                         f"class_mismatch={class_mismatch}"])
        writer.writerow(EXPORT_COLUMNS)
        yield buffer.getvalue()
        buffer.seek(0)
        buffer.truncate(0)
        for record in neo_catalog.iter_filtered(
            db, snapshot, search=search, group=group, pha_only=pha_only,
            class_mismatch=class_mismatch,
            min_diameter=min_diameter, max_diameter=max_diameter,
        ):
            writer.writerow([
                record.spkid, record.pdes, record.name or "", record.orbit_class or "",
                record.orbit_group, record.pha, record.a_au, record.e, record.i_deg,
                record.om_deg, record.w_deg, record.ma_deg, record.q_au, record.ad_au,
                record.period_days, record.period_years, record.epoch_jd, record.h_mag,
                record.diameter_km, record.diameter_source, record.albedo, record.condition_code,
            ])
            yield buffer.getvalue()
            buffer.seek(0)
            buffer.truncate(0)

    return StreamingResponse(
        rows(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="khagolanvesh_neo_catalog.csv"'},
    )


@router.post("/catalog/refresh")
def catalog_refresh():
    """Start a background re-ingestion from JPL and return immediately."""
    state = neo_catalog.start_refresh(SessionLocal)
    if not state.get("started"):
        return {"status": "already_running" if state.get("running") else "not_started", **state}
    return {"status": "started", **state}
