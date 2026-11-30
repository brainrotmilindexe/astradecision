"""Candidate profile assembly, including on-demand JPL detail lookups.

Population data comes from the snapshot. Opportunity-level and physical-parameter
detail is requested live from NHATS/SBDB the first time a candidate profile is
opened, cached on disk with its retrieval timestamp, and never merged into the
population criterion values.
"""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sqlalchemy.orm import Session

from app.core.config import DEFAULT_POPULATION_PARAMS, PROCESSED_DIR
from app.models import Asteroid, Snapshot
from app.services import analysis, nhats, sbdb
from app.services.http_client import ApiError

CACHE_DIR = PROCESSED_DIR / "detail"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
CACHE_TTL_SECONDS = 60 * 60 * 24


def _query_signature(params: dict | None) -> str:
    if not params:
        return "default"
    canonical = json.dumps(params, sort_keys=True, separators=(",", ":"))
    return hashlib.sha1(canonical.encode("utf-8")).hexdigest()[:10]


def _cache_path(kind: str, des: str, params: dict | None = None) -> Path:
    safe = "".join(ch if ch.isalnum() else "_" for ch in des)[:80]
    return CACHE_DIR / f"{kind}_{safe}_{_query_signature(params)}.json"


def _load_cache(kind: str, des: str, refresh: bool, params: dict | None = None) -> dict | None:
    path = _cache_path(kind, des, params)
    if refresh or not path.exists():
        return None
    try:
        cached = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    age = time.time() - cached.get("fetched_epoch", 0)
    if age > CACHE_TTL_SECONDS:
        return None
    return cached


def _store_cache(kind: str, des: str, payload: dict, meta: dict,
                 params: dict | None = None) -> dict:
    record = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "fetched_epoch": time.time(),
        "meta": meta,
        "payload": payload,
        "query": params,
    }
    _cache_path(kind, des, params).write_text(json.dumps(record, indent=1, default=str), encoding="utf-8")
    return record


def nhats_detail(des: str, refresh: bool = False, params: dict | None = None) -> dict:
    """Fetch opportunity detail for the same constraints as the active snapshot.

    The cache key includes the query signature: object-detail results are only
    valid for the constraints they were requested under, so a focused and a
    broad snapshot must never share a cache entry.
    """
    query = {**(params or DEFAULT_POPULATION_PARAMS), "des": des}
    cached = _load_cache("nhats", des, refresh, query)
    if cached:
        return {**cached, "cached": True}
    try:
        result = nhats.fetch_object_detail(des, {k: v for k, v in query.items() if k != "des"})
        record = _store_cache("nhats", des, result.payload, result.meta(), query)
        return {**record, "cached": False}
    except (ApiError, ValueError) as exc:
        return {
            "error": str(exc),
            "available": False,
            "des": des,
            "note": (
                "NHATS returned no object-detail record for the recorded query constraints. "
                "Population criteria are still taken from the verified snapshot; no opportunity "
                "detail is substituted."
            ),
        }


def sbdb_detail(des: str, refresh: bool = False) -> dict:
    cached = _load_cache("sbdb", des, refresh)
    if cached:
        return {**cached, "cached": True}
    try:
        result = sbdb.fetch_object(des)
        record = _store_cache("sbdb", des, result.payload, result.meta())
        return {**record, "cached": False}
    except (ApiError, ValueError) as exc:
        return {"error": str(exc), "available": False, "des": des}


def candidate_detail(db: Session, asteroid_id: int, criteria: list[str] | None = None,
                     weights: dict | None = None, normalization: str = "minmax",
                     refresh: bool = False) -> dict:
    asteroid = db.query(Asteroid).filter(Asteroid.id == asteroid_id).first()
    if asteroid is None:
        raise LookupError(f"candidate {asteroid_id} not found")
    snapshot = db.query(Snapshot).filter(Snapshot.id == asteroid.snapshot_id).first()
    criteria = criteria or analysis.me.DEFAULT_CRITERIA
    row = analysis.candidate_row(asteroid)

    weights = analysis.resolve_weights(weights, criteria, renormalize=True)
    dataset = analysis.build_dataset(db, snapshot, criteria, None)
    index = next((i for i, r in enumerate(dataset["rows"]) if r["id"] == asteroid_id), None)
    context = None
    if index is not None:
        ranked = analysis.compute_ranking(dataset["rows"], dataset["matrix"], criteria,
                                          weights, normalization)
        candidate = next(c for c in ranked["candidates"] if c["id"] == asteroid_id)
        dominated_by = candidate.get("dominated_by_count")
        dominates = candidate.get("dominates_count")
        if dominated_by is None or dominates is None:
            # Large populations skip the O(N^2) count matrix; compute it for the
            # single inspected candidate directly.
            z = analysis.me.normalize_matrix(dataset["matrix"], dataset["directions"], normalization)
            target = z[index]
            ge = np.all(z >= target, axis=1)
            gt = np.any(z > target, axis=1)
            dominated_by = int(np.count_nonzero(ge & gt))
            dominates = int(np.count_nonzero(np.all(target >= z, axis=1) & np.any(target > z, axis=1)))
        context = {
            "rank": candidate["rank"],
            "score": candidate["score"],
            "pareto": candidate["pareto"],
            "dominated_by_count": dominated_by,
            "dominates_count": dominates,
            "breakdown": candidate["breakdown"],
            "ranked_population": ranked["summary"]["ranked"],
            "pareto_count": ranked["summary"]["pareto_count"],
        }
    else:
        missing = [c for c in criteria if row.get(analysis._field_for(c)) is None]
        context = {
            "rank": None,
            "score": None,
            "pareto": None,
            "breakdown": [],
            "excluded_reason": "not ranked: missing active criteria " + ", ".join(missing)
            if missing else "not part of the complete analysis population",
        }

    query_params = dict(snapshot.nhats_params or DEFAULT_POPULATION_PARAMS)
    nhats_record = nhats_detail(asteroid.des, refresh=refresh, params=query_params)
    detail_payload = nhats_record.get("payload") or {}
    opportunities = nhats.normalise_opportunities(detail_payload) if detail_payload else []
    sbdb_record = sbdb_detail(asteroid.des, refresh=refresh)
    sbdb_payload = sbdb_record.get("payload") or {}
    phys = sbdb.physical_parameters(sbdb_payload) if sbdb_payload else None

    history = []
    for other in (db.query(Asteroid).filter(Asteroid.des == asteroid.des)
                  .order_by(Asteroid.snapshot_id.desc()).all()):
        snap = db.query(Snapshot).filter(Snapshot.id == other.snapshot_id).first()
        history.append({
            "snapshot_uid": snap.uid if snap else None,
            "snapshot_created_at": snap.created_at.isoformat() if snap and snap.created_at else None,
            "min_dv_km_s": other.min_dv_km_s,
            "min_dv_duration_days": other.min_dv_duration_days,
            "diameter_km": other.diameter_km,
            "diameter_source": other.diameter_source,
            "occ": other.occ,
        })

    return {
        "candidate": row,
        "analysis_context": context,
        "criteria": [{**c, "active": c["key"] in criteria} for c in analysis.criterion_catalog()],
        "weights": weights,
        "normalization": normalization,
        "dataset": analysis.dataset_meta(db, snapshot),
        "opportunities": {
            "available": bool(opportunities),
            "records": opportunities,
            "retrieved_at": nhats_record.get("fetched_at"),
            "cached": nhats_record.get("cached"),
            "source": "NASA/JPL NHATS object-detail query",
            "query": {**query_params, "des": asteroid.des},
            "note": (
                "Two distinct opportunities are reported: the minimum-delta-v trajectory and the "
                "minimum-duration trajectory. Their delta-v and duration values belong to different "
                "trajectories and must not be combined into one mission profile."
            ),
            "error": nhats_record.get("error"),
        },
        "physical_parameters": {
            "available": bool(phys),
            "records": phys,
            "retrieved_at": sbdb_record.get("fetched_at"),
            "cached": sbdb_record.get("cached"),
            "source": "NASA/JPL SBDB object query (phys-par=1)",
            "error": sbdb_record.get("error"),
        },
        "snapshot_history": history,
        "raw": {
            "nhats_summary_record": asteroid.raw_nhats,
            "sbdb_bulk_record": asteroid.raw_sbdb,
        },
    }
