"""Computation provenance: profile assembly, record storage, impact analysis.

The profile is assembled once, from the computation engine, and then read by the
website and by the manuscript generator. ``store_profile`` writes append-only
``CalculationRecord`` rows, reusing an existing current row when the inputs and
calculation version are unchanged and superseding it when they change.
"""
from __future__ import annotations

import math

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import APP_VERSION
from app.models import Asteroid, NeoObject, Snapshot
from app.models.research import CalculationRecord
from app.services import analysis, calculations as calc
from app.services import neo_catalog


def _finite(value):
    return calc.finite(value)


def resolve_object(db: Session, identifier: str) -> tuple[NeoObject | None, Asteroid | None, dict]:
    """Resolve a designation or SPK-ID across both data domains."""
    text = (identifier or "").strip()
    if not text:
        raise LookupError("an asteroid identifier is required")
    catalogue = neo_catalog.latest_catalog(db)
    neo = None
    if catalogue is not None:
        neo = (
            db.query(NeoObject)
            .filter(NeoObject.catalog_id == catalogue.id)
            .filter(or_(
                NeoObject.spkid == text,
                NeoObject.pdes == text,
                NeoObject.name == text,
                NeoObject.full_name == text,
            ))
            .first()
        )
        if neo is None and text.isdigit():
            neo = (
                db.query(NeoObject)
                .filter(NeoObject.catalog_id == catalogue.id)
                .filter(NeoObject.pdes == text.lstrip("0"))
                .first()
            )
        if neo is None:
            neo = (
                db.query(NeoObject)
                .filter(NeoObject.catalog_id == catalogue.id)
                .filter(NeoObject.full_name.ilike(f"%{text}%"))
                .order_by(NeoObject.pdes)
                .first()
            )
    snapshot = analysis.latest_snapshot(db)
    asteroid = None
    if snapshot is not None:
        patterns = [text]
        if neo is not None:
            patterns += [neo.pdes, neo.name or "", neo.full_name]
        patterns = [p for p in patterns if p]
        asteroid = (
            db.query(Asteroid)
            .filter(Asteroid.snapshot_id == snapshot.id)
            .filter(or_(
                Asteroid.des.in_(patterns),
                Asteroid.spkid.in_(patterns),
                Asteroid.fullname.in_(patterns),
            ))
            .first()
        )
    meta = {
        "catalogue_snapshot": neo_catalog.catalog_meta(catalogue) if catalogue is not None else None,
        "nhats_snapshot": (
            {"uid": snapshot.uid, "created_at": snapshot.created_at.isoformat() if snapshot.created_at else None,
             "nhats_params": snapshot.nhats_params}
            if snapshot is not None else None
        ),
    }
    if neo is None and asteroid is None:
        raise LookupError(f"asteroid '{identifier}' is not present in any ingested dataset")
    return neo, asteroid, meta


def _source_items(neo: NeoObject | None) -> list[dict]:
    if neo is None:
        return []
    fields = [
        ("Official designation", neo.pdes, "—"),
        ("Stable identifier (SPK-ID)", neo.spkid, "—"),
        ("Name", neo.name, "—"),
        ("Orbital classification (published)", neo.orbit_class, "—"),
        ("Semi-major axis", neo.a_au, "AU"),
        ("Eccentricity", neo.e, "—"),
        ("Inclination", neo.i_deg, "degrees"),
        ("Longitude of ascending node", neo.om_deg, "degrees"),
        ("Argument of perihelion", neo.w_deg, "degrees"),
        ("Mean anomaly", neo.ma_deg, "degrees"),
        ("Perihelion distance (published)", neo.q_au, "AU"),
        ("Aphelion distance (published)", neo.ad_au, "AU"),
        ("Orbital period (published)", neo.period_days, "days"),
        ("Absolute magnitude H", neo.h_mag, "mag"),
        ("Diameter (published)", neo.diameter_km, "km"),
        ("Geometric albedo (published)", neo.albedo, "—"),
        ("Orbit condition code", neo.condition_code, "code 0-9"),
        ("Planetary hazard flag", neo.pha, "—"),
    ]
    return [
        {
            "calculation_id": f"source.sbdb.{index:02d}",
            "version": calc.CALCULATION_VERSION,
            "equation": "published value (source pass-through)",
            "inputs": {},
            "label": label,
            "value": value,
            "unit": unit,
            "status": calc.STATUS_VERIFIED if value is not None else calc.STATUS_PARTIAL,
            "source": "NASA/JPL SBDB catalogue snapshot" if value is not None else "not published",
            "measured": value is not None,
        }
        for index, (label, value, unit) in enumerate(fields, start=1)
    ]


def _source_items_nhats(asteroid: Asteroid | None) -> list[dict]:
    if asteroid is None:
        return []
    fields = [
        ("Designation", asteroid.des, "—"),
        ("Permanent name", asteroid.fullname, "—"),
        ("SPK-ID", asteroid.spkid, "—"),
        ("Orbit class", asteroid.orbit_class, "—"),
        ("Near-Earth object flag", asteroid.neo, "—"),
        ("Potential hazard flag", asteroid.pha, "—"),
        ("Absolute magnitude H", asteroid.h_mag, "mag"),
        ("Albedo", asteroid.albedo, "—"),
        ("Diameter (resolved)", asteroid.diameter_km, "km"),
        ("Diameter minimum", asteroid.diameter_min_km, "km"),
        ("Diameter maximum", asteroid.diameter_max_km, "km"),
        ("Minimum delta-v (NHATS)", asteroid.min_dv_km_s, "km/s"),
        ("Duration of that opportunity", asteroid.min_dv_duration_days, "days"),
        ("Minimum-duration opportunity", asteroid.min_duration_days, "days"),
        ("Delta-v of that opportunity", asteroid.min_duration_dv_km_s, "km/s"),
        ("Trajectory records", asteroid.trajectory_count, "count"),
        ("Orbit condition code", asteroid.occ, "code 0-9"),
        ("Observations used", asteroid.occ, "—"),
        ("Data completeness", asteroid.completeness, "fraction"),
    ]
    return [
        {
            "calculation_id": f"source.nhats.{index:02d}",
            "version": calc.CALCULATION_VERSION,
            "equation": "published value (source pass-through)",
            "inputs": {},
            "label": label,
            "value": value,
            "unit": unit,
            "status": calc.STATUS_VERIFIED if value is not None else calc.STATUS_PARTIAL,
            "source": "NASA/JPL NHATS research snapshot" if value is not None else "unavailable",
            "measured": value is not None,
        }
        for index, (label, value, unit) in enumerate(fields, start=1)
    ]


def _analysis_section(db: Session, asteroid: Asteroid | None) -> dict:
    if asteroid is None:
        return calc._section(
            "Astredecision analysis", "analysis", [],
            note=(
                "No decision score exists for catalogue-only objects. Scores are computed "
                "inside a defined NHATS mission-target population, never for a single object."
            ),
        )
    snapshot = db.query(Snapshot).filter(Snapshot.id == asteroid.snapshot_id).first()
    criteria = list(analysis.me.DEFAULT_CRITERIA)
    weights = analysis.resolve_weights(None, criteria)
    dataset = analysis.build_dataset(db, snapshot, criteria, {"candidate_ids": [asteroid.id]})
    if not dataset["rows"]:
        return calc._section(
            "Astredecision analysis", "analysis", [],
            note="The object is not eligible for the default criteria configuration, so no score is reported.",
        )
    full = analysis.build_dataset(db, snapshot, criteria, None)
    ranked = analysis.compute_ranking(full["rows"], full["matrix"], criteria, weights, "minmax")
    candidate = next((c for c in ranked["candidates"] if c["id"] == asteroid.id), None)
    if candidate is None:
        return calc._section(
            "Astredecision analysis", "analysis", [],
            note="The object is excluded from the complete default ranking; no score is reported.",
        )
    items = []
    for entry in candidate["breakdown"]:
        items.append({
            "calculation_id": f"analysis.criterion.{entry['criterion']}",
            "name": entry["label"],
            "category": "Analysis input",
            "version": calc.CALCULATION_VERSION,
            "equation": "z_j = normalise(x_j, direction); contribution = w_j * z_j",
            "unit": entry["unit"],
            "inputs": {"raw": entry["raw"], "weight": entry["weight"]},
            "value": entry["normalized"],
            "status": calc.STATUS_CALCULATED,
            "source": entry["source"],
            "reason": None,
            "notes": [f"weighted contribution {entry['contribution']}"],
            "assumptions": [
                "Normalisation is computed within the analysed population.",
                "A high score is a preference ordering, not mission feasibility.",
            ],
            "implementation": "math_engine.composite_scores",
            "computed_at": calc._utcnow(),
        })
    items.append({
        "calculation_id": "analysis.weighted_score",
        "name": "Composite score",
        "category": "Analytical",
        "version": calc.CALCULATION_VERSION,
        "equation": "S_i = sum_j w_j z_ij",
        "unit": "dimensionless (0-1)",
        "inputs": {"weights": weights, "criteria": criteria},
        "value": candidate["score"],
        "status": calc.STATUS_CALCULATED,
        "source": "ASTRADECISION decision engine",
        "reason": None,
        "notes": [
            f"rank {candidate['rank']} of {ranked['summary']['ranked']}",
            f"Pareto-efficient: {'yes' if candidate['pareto'] else 'no'}",
            f"Pareto frontier size: {ranked['summary']['pareto_count']}",
        ],
        "assumptions": list(calc.REGISTRY["analysis.weighted_score"].assumptions),
        "implementation": "math_engine.composite_scores",
        "computed_at": calc._utcnow(),
    })
    return calc._section("Astredecision analysis", "analysis", items)


def build_profile(db: Session, identifier: str, assumed_albedo: float | None = None,
                  include_analysis: bool = True) -> dict:
    neo, asteroid, meta = resolve_object(db, identifier)
    if assumed_albedo is not None and not (0.0 < assumed_albedo <= 1.0):
        raise ValueError("assumed_albedo must lie in (0, 1]")

    if neo is not None:
        orbital = calc.compute_orbital(neo.a_au, neo.e, neo.q_au, neo.ad_au, neo.i_deg)
        physical = calc.compute_physical(neo.h_mag, neo.albedo, neo.diameter_km,
                                         neo.diameter_source, assumed_albedo=assumed_albedo)
    else:
        orbital = [
            calc._result(spec_id, inputs={}, value=None, status=calc.STATUS_NOT_CALCULABLE,
                         source="SBDB catalogue",
                         reason="orbital elements are not stored in the NHATS population table")
            for spec_id in ("orbital.perihelion", "orbital.aphelion", "orbital.period",
                            "orbital.mean_motion", "orbital.specific_energy", "orbital.group_check")
        ]
        physical = calc.compute_physical(None, None, None)

    accessibility = calc.compute_accessibility(
        asteroid.min_dv_km_s if asteroid else None,
        asteroid.min_dv_duration_days if asteroid else None,
        asteroid.min_duration_days if asteroid else None,
        asteroid.min_duration_dv_km_s if asteroid else None,
    )
    analysis_section = (
        _analysis_section(db, asteroid) if include_analysis else
        calc._section("Astredecision analysis", "analysis", [],
                      note="Analysis disabled for this request.")
    )

    designation = (neo.pdes if neo else asteroid.des)
    full_name = (neo.full_name if neo else asteroid.fullname)
    source_values = _source_items(neo) + _source_items_nhats(asteroid)
    warnings = list(meta["catalogue_snapshot"].get("statistics", {}).get("warnings", [])) if meta["catalogue_snapshot"] else []
    problems = calc.validate_elements(
        _finite(neo.a_au) if neo else None, _finite(neo.e) if neo else None,
        _finite(neo.i_deg) if neo else None, _finite(neo.q_au) if neo else None,
        _finite(neo.ad_au) if neo else None,
    )
    mismatches = []
    if neo is not None and neo.class_mismatch:
        mismatches.append(
            f"published class {neo.orbit_class} disagrees with the derived group {neo.orbit_group}"
        )
    missing = []
    if neo is not None:
        missing += list(neo.missing_fields or [])
    if asteroid is not None:
        missing += [f"nhats:{field}" for field in (asteroid.missing_fields or [])]

    profile = {
        "identity": {
            "designation": designation,
            "full_name": full_name,
            "stable_id": (neo.spkid if neo else asteroid.spkid),
            "domains": (["SBDB catalogue"] if neo else []) + (["NHATS research population"] if asteroid else []),
            "classification": (neo.orbit_class if neo else asteroid.orbit_class),
            "group": (neo.orbit_group if neo else None),
            "pha": (neo.pha if neo else asteroid.pha),
            "calculation_version": calc.CALCULATION_VERSION,
            "software_version": APP_VERSION,
            "computed_at": calc._utcnow(),
        },
        "sections": [
            calc._section(
                "Original observations and properties", "source", source_values,
                note="Published values are stored verbatim. They are never overwritten by derived values.",
            ),
            calc._section("Calculated orbital properties", "orbital", orbital),
            calc._section("Physical-property analysis", "physical", physical),
            calc._section(
                "Mission accessibility", "accessibility", accessibility,
                note=(
                    "Trajectory-specific values from NHATS. They are not inferred from "
                    "orbital elements. Delta-v and duration are reported only for the same opportunity."
                ),
            ),
            analysis_section,
        ],
        "reliability": {
            "missing_inputs": sorted(set(missing)),
            "source_conflicts": mismatches,
            "validation_warnings": problems,
            "calculations_without_inputs": [
                item["calculation_id"]
                for section in (calc._section("x", "x", orbital), calc._section("y", "y", physical))
                for item in section["items"] if item["status"] == calc.STATUS_NOT_CALCULABLE
            ],
            "dataset": meta,
        },
        "assumed_albedo": assumed_albedo,
        "nhats_candidate_id": asteroid.id if asteroid else None,
        "catalogue_spkid": neo.spkid if neo else None,
    }
    profile["status_summary"] = {s["key"]: s["status"] for s in profile["sections"]}
    profile["input_digest"] = calc.digest({
        "designation": designation,
        "version": calc.CALCULATION_VERSION,
        "sections": [
            (s["key"], [(i["calculation_id"], i["value"], i["status"]) for i in s["items"]])
            for s in profile["sections"]
        ],
        "assumed_albedo": assumed_albedo,
    })
    return profile


def store_profile(db: Session, profile: dict, dataset_uid: str | None = None) -> dict:
    """Persist every calculation in the profile, append-only."""
    subject_type = "catalogue" if profile.get("catalogue_spkid") else "nhats"
    subject_id = profile["identity"]["stable_id"] or profile["identity"]["designation"]
    created, reused, superseded = 0, 0, 0
    for section in profile["sections"]:
        for item in section["items"]:
            item_digest = item.get("input_digest") or calc.digest({
                "calc": item.get("calculation_id"),
                "version": item.get("version") or calc.CALCULATION_VERSION,
                "inputs": item.get("inputs") or {},
                "value": item.get("value"),
            })
            existing = (
                db.query(CalculationRecord)
                .filter(
                    CalculationRecord.subject_id == subject_id,
                    CalculationRecord.calculation_id == item["calculation_id"],
                    CalculationRecord.is_current.is_(True),
                )
                .order_by(CalculationRecord.created_at.desc())
                .first()
            )
            if existing is not None and existing.input_digest == item_digest:
                reused += 1
                continue
            value = item.get("value")
            record = CalculationRecord(
                subject_type=subject_type,
                subject_id=subject_id,
                designation=profile["identity"]["designation"] or "",
                calculation_id=item["calculation_id"],
                calculation_version=item.get("version") or calc.CALCULATION_VERSION,
                inputs=item.get("inputs") or {},
                value=float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None,
                text_value=str(value) if isinstance(value, str) else None,
                unit=item.get("unit") or "",
                status=item.get("status") or calc.STATUS_NOT_CALCULABLE,
                source=item.get("source") or "",
                assumptions=item.get("assumptions") or [],
                input_digest=item_digest,
                dataset_uid=dataset_uid,
                is_current=True,
                software_version=APP_VERSION,
            )
            db.add(record)
            db.flush()
            if existing is not None:
                existing.is_current = False
                existing.superseded_by = record.uid
                superseded += 1
            created += 1
    db.commit()
    return {"created": created, "reused": reused, "superseded": superseded}


def history(db: Session, identifier: str, limit: int = 200) -> dict:
    records = (
        db.query(CalculationRecord)
        .filter(CalculationRecord.subject_id == identifier)
        .order_by(CalculationRecord.created_at.desc())
        .limit(limit)
        .all()
    )
    return {
        "subject": identifier,
        "records": [
            {
                "uid": r.uid,
                "calculation_id": r.calculation_id,
                "calculation_version": r.calculation_version,
                "inputs": r.inputs,
                "value": r.value if r.value is not None else r.text_value,
                "unit": r.unit,
                "status": r.status,
                "source": r.source,
                "input_digest": r.input_digest,
                "dataset_uid": r.dataset_uid,
                "is_current": r.is_current,
                "superseded_by": r.superseded_by,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in records
        ],
    }


def affected_by_dataset(db: Session, dataset_uid: str) -> dict:
    """Identify stored calculations and research snapshots tied to a dataset."""
    from app.models.research import ResearchSnapshot, PaperDocument

    records = (
        db.query(CalculationRecord)
        .filter(CalculationRecord.dataset_uid == dataset_uid,
                CalculationRecord.is_current.is_(True))
        .all()
    )
    snapshots = (
        db.query(ResearchSnapshot)
        .filter(ResearchSnapshot.dataset_uid == dataset_uid)
        .all()
    )
    papers = (
        db.query(PaperDocument)
        .filter(PaperDocument.snapshot_uid.in_([s.uid for s in snapshots]))
        .all()
    ) if snapshots else []
    return {
        "dataset_uid": dataset_uid,
        "calculated_objects": sorted({r.subject_id for r in records}),
        "calculation_records": len(records),
        "research_snapshots": [
            {"uid": s.uid, "name": s.name, "checksum": s.checksum,
             "created_at": s.created_at.isoformat() if s.created_at else None}
            for s in snapshots
        ],
        "papers_requiring_regeneration": [
            {"uid": p.uid, "snapshot_uid": p.snapshot_uid, "version": p.version}
            for p in papers
        ],
        "note": (
            "A dataset change affects re-derivable values for the named fields. Stored "
            "calculation records and research snapshots are not overwritten; regenerate "
            "them to obtain a new version."
        ),
    }
