"""Analysis orchestration: dataset preparation, rankings, Pareto, Monte Carlo,
sensitivity and statistics.

Every public function returns a JSON-serialisable payload that includes the
exact configuration used, the dataset provenance and explicit exclusion counts,
so a result can be reproduced from the response alone.
"""
from __future__ import annotations

import hashlib
import json
import math
import time
from datetime import datetime, timezone

import numpy as np
from sqlalchemy.orm import Session

from app.core.config import (
    APP_VERSION,
    DEFAULT_SEED,
    DEFAULT_SIMULATIONS,
    MONTE_CARLO_MAX_SIMS,
    MONTE_CARLO_MIN_SIMS,
)
from app.models import AnalysisRun, Asteroid, Snapshot
from app.services import math_engine as me

MAX_CANDIDATES = 20000

# Short findings are deliberately cached in-process. They run a seeded Monte
# Carlo over the full eligible population, which is real compute and should not
# repeat on every page view. The key includes the snapshot and full profile, so
# a changed weight, criterion, filter or dataset always computes a new result.
FINDINGS_CACHE_TTL_SECONDS = 900
FINDINGS_CACHE_MAX_ENTRIES = 32
_FINDINGS_CACHE: dict[str, dict] = {}

PRESETS = [
    {
        "key": "balanced",
        "name": "Balanced",
        "description": "Equal weight on delta-v, mission duration and diameter.",
        "criteria": ["delta_v", "duration", "diameter"],
        "weights": {"delta_v": 1 / 3, "duration": 1 / 3, "diameter": 1 / 3},
    },
    {
        "key": "fuel",
        "name": "Fuel priority",
        "description": "Delta-v dominates the decision; time and size are secondary.",
        "criteria": ["delta_v", "duration", "diameter"],
        "weights": {"delta_v": 0.6, "duration": 0.2, "diameter": 0.2},
    },
    {
        "key": "time",
        "name": "Time priority",
        "description": "Mission duration dominates; delta-v and size are secondary.",
        "criteria": ["delta_v", "duration", "diameter"],
        "weights": {"delta_v": 0.2, "duration": 0.6, "diameter": 0.2},
    },
    {
        "key": "science",
        "name": "Science / size priority",
        "description": "Diameter (scientific-potential proxy) dominates.",
        "criteria": ["delta_v", "duration", "diameter"],
        "weights": {"delta_v": 0.2, "duration": 0.2, "diameter": 0.6},
    },
    {
        "key": "orbital",
        "name": "Orbital-information priority (exploratory)",
        "description": (
            "Adds the orbit condition code as a fourth criterion. This profile is "
            "exploratory: OCC measures orbit fit quality, not navigation risk."
        ),
        "criteria": ["delta_v", "duration", "diameter", "occ"],
        "weights": {"delta_v": 0.25, "duration": 0.25, "diameter": 0.25, "occ": 0.25},
    },
]

ANALYSIS_FIELDS = (
    "des", "min_dv_km_s", "min_dv_duration_days", "diameter_km", "occ",
    "h_mag", "albedo", "diameter_source",
)


def r6(value):
    if value is None:
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(v):
        return None
    return round(v, 6)


def criterion_catalog() -> list[dict]:
    return [
        {
            "key": c.key,
            "label": c.label,
            "short_label": c.short_label,
            "unit": c.unit,
            "direction": c.direction,
            "source": c.source,
            "definition": c.definition,
            "color": c.color,
            "exploratory": c.exploratory,
        }
        for c in me.CRITERIA.values()
    ]


def latest_snapshot(db: Session) -> Snapshot | None:
    return (
        db.query(Snapshot)
        .filter(Snapshot.status == "complete")
        .order_by(Snapshot.created_at.desc())
        .first()
    )


def resolve_snapshot(db: Session, uid: str | None) -> Snapshot:
    snapshot = None
    if uid:
        snapshot = db.query(Snapshot).filter(Snapshot.uid == uid).first()
        if snapshot is None:
            raise LookupError(f"dataset snapshot '{uid}' not found")
    else:
        snapshot = latest_snapshot(db)
    if snapshot is None:
        raise LookupError("no completed dataset snapshot exists yet; run the acquisition pipeline first")
    return snapshot


def dataset_meta(db: Session, snapshot: Snapshot) -> dict:
    latest = latest_snapshot(db)
    return {
        "snapshot_uid": snapshot.uid,
        "status": snapshot.status,
        "created_at": snapshot.created_at.isoformat() if snapshot.created_at else None,
        "completed_at": snapshot.completed_at.isoformat() if snapshot.completed_at else None,
        "nhats_count": snapshot.nhats_count,
        "sbdb_count": snapshot.sbdb_count,
        "matched_count": snapshot.matched_count,
        "eligible_count": snapshot.eligible_count,
        "excluded_count": snapshot.excluded_count,
        "duplicate_count": snapshot.duplicate_count,
        "checksum": snapshot.checksum,
        "nhats_version": snapshot.nhats_version,
        "sbdb_version": snapshot.sbdb_version,
        "nhats_endpoint": snapshot.nhats_endpoint,
        "nhats_params": snapshot.nhats_params,
        "sbdb_endpoint": snapshot.sbdb_endpoint,
        "sbdb_params": snapshot.sbdb_params,
        "software_version": snapshot.software_version,
        "is_latest": bool(latest and latest.id == snapshot.id),
        "raw_nhats_path": snapshot.raw_nhats_path,
        "raw_sbdb_path": snapshot.raw_sbdb_path,
    }


def candidate_row(a: Asteroid) -> dict:
    return {
        "id": a.id,
        "des": a.des,
        "fullname": a.fullname,
        "spkid": a.spkid,
        "orbit_class": a.orbit_class,
        "min_dv_km_s": a.min_dv_km_s,
        "min_dv_duration_days": a.min_dv_duration_days,
        "min_duration_days": a.min_duration_days,
        "min_duration_dv_km_s": a.min_duration_dv_km_s,
        "diameter_km": a.diameter_km,
        "diameter_sigma_km": a.diameter_sigma_km,
        "diameter_source": a.diameter_source,
        "diameter_method": a.diameter_method,
        "diameter_min_km": a.diameter_min_km,
        "diameter_max_km": a.diameter_max_km,
        "h_mag": a.h_mag,
        "albedo": a.albedo,
        "occ": a.occ,
        "sbdb_condition_code": a.sbdb_condition_code,
        "n_via_traj": a.n_via_traj,
        "obs_mag": a.obs_mag,
        "obs_flag": a.obs_flag,
        "radar_obs_a": a.radar_obs_a,
        "radar_snr_a": a.radar_snr_a,
        "radar_obs_g": a.radar_obs_g,
        "radar_snr_g": a.radar_snr_g,
        "matched_sbdb": a.matched_sbdb,
        "completeness": a.completeness,
        "missing_fields": a.missing_fields or [],
        "quality_flags": a.quality_flags or [],
        "exclusion_reason": a.exclusion_reason,
    }


def _num(value):
    if value is None:
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def apply_filters(rows: list[dict], filters: dict | None) -> list[dict]:
    f = filters or {}
    out = []
    search = (f.get("search") or "").strip().lower()
    ids = f.get("candidate_ids")
    id_set = {int(i) for i in ids} if ids else None
    for row in rows:
        if id_set is not None and row["id"] not in id_set:
            continue
        if search:
            haystack = f"{row['des']} {row['fullname']} {row.get('spkid') or ''}".lower()
            if search not in haystack:
                continue
        if f.get("orbit_class") and (row.get("orbit_class") or "") != f["orbit_class"]:
            continue
        if f.get("matched_only") and not row.get("matched_sbdb"):
            continue
        for key, row_key, op in (
            ("min_dv", "min_dv_km_s", "min"),
            ("max_dv", "min_dv_km_s", "max"),
            ("min_duration", "min_dv_duration_days", "min"),
            ("max_duration", "min_dv_duration_days", "max"),
            ("min_diameter", "diameter_km", "min"),
            ("max_diameter", "diameter_km", "max"),
            ("occ_max", "occ", "max"),
        ):
            limit = f.get(key)
            if limit is None:
                continue
            value = _num(row.get(row_key))
            if value is None:
                return_value = False
            elif op == "min":
                return_value = value >= float(limit)
            else:
                return_value = value <= float(limit)
            if not return_value:
                break
        else:
            quality = f.get("data_quality")
            if quality == "complete" and (row.get("missing_fields") or []):
                continue
            if quality == "partial" and not (row.get("missing_fields") or []):
                continue
            out.append(row)
    return out


def build_dataset(db: Session, snapshot: Snapshot, criteria: list[str],
                  filters: dict | None, *, require_complete: bool = True) -> dict:
    unknown = [c for c in criteria if c not in me.CRITERIA]
    if unknown:
        raise ValueError(f"unknown criteria: {', '.join(unknown)}")
    if not criteria:
        raise ValueError("at least one criterion must be active")
    rows = [candidate_row(a) for a in
            db.query(Asteroid).filter(Asteroid.snapshot_id == snapshot.id).order_by(Asteroid.des).all()]
    filtered = apply_filters(rows, filters)
    complete, excluded = [], []
    for row in filtered:
        missing = [c for c in criteria if _num(row.get(_field_for(c))) is None]
        if missing and require_complete:
            excluded.append({"id": row["id"], "des": row["des"], "fullname": row["fullname"],
                             "reason": "missing active criterion: " + ", ".join(missing)})
        else:
            complete.append(row)
    if len(complete) > MAX_CANDIDATES:
        raise ValueError(
            f"population of {len(complete)} exceeds the analysis limit of {MAX_CANDIDATES}"
        )
    matrix = np.array(
        [[_num(row.get(_field_for(c))) for c in criteria] for row in complete], dtype=float
    ) if complete else np.empty((0, len(criteria)))
    directions = [me.CRITERIA[c].direction for c in criteria]
    return {
        "rows": complete,
        "matrix": matrix,
        "directions": directions,
        "excluded_missing": excluded,
        "filtered_count": len(filtered),
        "total_in_snapshot": len(rows),
    }


def _field_for(criterion: str) -> str:
    return {
        "delta_v": "min_dv_km_s",
        "duration": "min_dv_duration_days",
        "diameter": "diameter_km",
        "occ": "occ",
    }[criterion]


def resolve_weights(weights: dict | None, criteria: list[str], *, renormalize: bool = False) -> dict:
    if not weights:
        return {c: 1.0 / len(criteria) for c in criteria}
    if renormalize:
        return me.renormalize_weights(weights, criteria)
    return me.validate_weights(weights, criteria)


def _breakdown(row: dict, criteria: list[str], normalized_row: np.ndarray,
               weights: dict, pareto: bool) -> list[dict]:
    out = []
    for j, key in enumerate(criteria):
        criterion = me.CRITERIA[key]
        out.append(
            {
                "criterion": key,
                "label": criterion.label,
                "direction": criterion.direction,
                "unit": criterion.unit,
                "source": criterion.source,
                "raw": _num(row.get(_field_for(key))),
                "normalized": r6(normalized_row[j]),
                "weight": r6(weights[key]),
                "contribution": r6(float(normalized_row[j]) * float(weights[key])),
                "color": criterion.color,
                "exploratory": criterion.exploratory,
            }
        )
    return out


def compute_ranking(rows: list[dict], matrix: np.ndarray, criteria: list[str],
                    weights: dict, normalization: str, *, pareto: bool = True,
                    count_dominance: bool | None = None) -> dict:
    z = me.normalize_matrix(matrix, [me.CRITERIA[c].direction for c in criteria], normalization)
    w = me.weight_vector(weights, criteria)
    scores = me.composite_scores(z, w)
    ranks = me.ranking_from_scores(scores)
    # z is already direction-corrected, so every column is a benefit here.
    benefit_dirs = ["benefit"] * len(criteria)
    front = me.pareto_dominance(z, benefit_dirs) if pareto and len(rows) else np.zeros(len(rows), dtype=bool)

    if count_dominance is None:
        # Dominance counts are O(N^2); skip them for very large populations and
        # let the candidate profile compute them for its single target.
        count_dominance = len(rows) <= 2000
    dominated_by = np.zeros(len(rows), dtype=int)
    dominates = np.zeros(len(rows), dtype=int)
    if pareto and count_dominance and len(rows):
        oriented = z
        for i in range(len(rows)):
            ge = np.all(oriented >= oriented[i], axis=1)
            gt = np.any(oriented > oriented[i], axis=1)
            dominated_by[i] = int(np.count_nonzero(ge & gt))
            dominates[i] = int(np.count_nonzero(np.all(oriented[i] >= oriented, axis=1)
                                                & np.any(oriented[i] > oriented, axis=1)))

    candidates = []
    for i, row in enumerate(rows):
        candidates.append(
            {
                **row,
                "rank": int(ranks[i]),
                "score": r6(scores[i]),
                "pareto": bool(front[i]),
                "dominated_by_count": int(dominated_by[i]) if count_dominance else None,
                "dominates_count": int(dominates[i]) if count_dominance else None,
                "breakdown": _breakdown(row, criteria, z[i], weights, bool(front[i])),
            }
        )
    candidates.sort(key=lambda c: (c["rank"], c["des"]))
    histogram_counts, histogram_edges = np.histogram(scores, bins=20, range=(0.0, 1.0)) if len(scores) else (np.zeros(20), np.linspace(0, 1, 21))
    return {
        "candidates": candidates,
        "scores": scores,
        "ranks": ranks,
        "pareto_mask": front,
        "summary": {
            "ranked": len(rows),
            "pareto_count": int(front.sum()),
            "score_min": r6(scores.min()) if len(scores) else None,
            "score_max": r6(scores.max()) if len(scores) else None,
            "score_mean": r6(scores.mean()) if len(scores) else None,
            "score_median": r6(float(np.median(scores))) if len(scores) else None,
            "score_std": r6(scores.std()) if len(scores) else None,
            "histogram": {
                "bin_edges": [r6(e) for e in histogram_edges],
                "counts": [int(c) for c in histogram_counts],
            },
        },
    }


def _input_digest(rows: list[dict]) -> str:
    return me.dataset_digest(rows, ANALYSIS_FIELDS)


def persist_run(db: Session, snapshot: Snapshot, kind: str, config: dict, result: dict,
                *, seed: int | None, duration_ms: int, input_digest: str | None) -> AnalysisRun:
    run = AnalysisRun(
        snapshot_id=snapshot.id,
        kind=kind,
        config=config,
        result=result,
        seed=seed,
        software_version=APP_VERSION,
        model_version=me.MODEL_VERSION,
        input_digest=input_digest,
        duration_ms=duration_ms,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def run_ranking(db: Session, req: dict) -> dict:
    started = time.perf_counter()
    snapshot = resolve_snapshot(db, req.get("snapshot_uid"))
    criteria = req.get("criteria") or me.DEFAULT_CRITERIA
    criteria = [c for c in criteria if c in me.CRITERIA]
    if not criteria:
        raise ValueError("no valid criteria selected")
    normalization = req.get("normalization") or "minmax"
    if normalization not in ("minmax", "percentile"):
        raise ValueError("normalization must be 'minmax' or 'percentile'")
    weights = resolve_weights(req.get("weights"), criteria, renormalize=bool(req.get("renormalize_weights")))
    dataset = build_dataset(db, snapshot, criteria, req.get("filters"))
    if not dataset["rows"]:
        raise ValueError("no candidates satisfy the active criteria and filters")

    ranked = compute_ranking(dataset["rows"], dataset["matrix"], criteria, weights, normalization)
    baseline_ranks = None
    if req.get("include_baseline", True):
        equal = {c: 1.0 / len(criteria) for c in criteria}
        baseline = compute_ranking(dataset["rows"], dataset["matrix"], criteria, equal,
                                   normalization, pareto=False)
        baseline_map = {c["id"]: c["rank"] for c in baseline["candidates"]}
        baseline_ranks = baseline_map
        for c in ranked["candidates"]:
            base = baseline_map.get(c["id"])
            c["baseline_rank"] = base
            c["rank_delta"] = (base - c["rank"]) if base is not None else None
    else:
        for c in ranked["candidates"]:
            c["baseline_rank"] = None
            c["rank_delta"] = None

    filtered = dataset["rows"]
    if req.get("pareto_only"):
        ranked["candidates"] = [c for c in ranked["candidates"] if c["pareto"]]
    limit = int(req.get("limit") or len(ranked["candidates"]))
    offset = int(req.get("offset") or 0)
    page = ranked["candidates"][offset: offset + limit]

    duration_ms = int((time.perf_counter() - started) * 1000)
    config = {
        "criteria": criteria,
        "weights": weights,
        "normalization": normalization,
        "filters": req.get("filters") or {},
        "snapshot_uid": snapshot.uid,
        "include_baseline": bool(req.get("include_baseline", True)),
        "seed": None,
        "software_version": APP_VERSION,
        "model_version": me.MODEL_VERSION,
    }
    result_slim = {
        "summary": ranked["summary"],
        "top": [
            {"id": c["id"], "des": c["des"], "fullname": c["fullname"], "score": c["score"],
             "rank": c["rank"], "pareto": c["pareto"]}
            for c in ranked["candidates"][:25]
        ],
        "candidate_count": len(ranked["candidates"]),
    }
    run = None
    if req.get("persist", False):
        run = persist_run(db, snapshot, "ranking", config, result_slim, seed=None,
                          duration_ms=duration_ms, input_digest=_input_digest(filtered))

    return {
        "kind": "ranking",
        "analysis_uid": run.uid if run else None,
        "created_at": (run.created_at.isoformat() if run else datetime.now(timezone.utc).isoformat()),
        "duration_ms": duration_ms,
        "dataset": dataset_meta(db, snapshot),
        "criteria": [{**c, "active": c["key"] in criteria} for c in criterion_catalog()],
        "active_criteria": criteria,
        "weights": weights,
        "normalization": normalization,
        "filters": req.get("filters") or {},
        "population": {
            "total_in_snapshot": dataset["total_in_snapshot"],
            "after_filters": dataset["filtered_count"],
            "ranked": len(dataset["rows"]),
            "excluded_missing_active_criteria": len(dataset["excluded_missing"]),
            "pareto_count": ranked["summary"]["pareto_count"],
            "returned": len(page),
        },
        "exclusions": dataset["excluded_missing"][:100],
        "summary": ranked["summary"],
        "top": result_slim["top"],
        "candidates": page,
        "model": {
            "score_equation": "S_i = sum_j w_j * z_ij",
            "normalization": normalization,
            "missing_policy": me.MISSING_POLICY,
            "model_version": me.MODEL_VERSION,
            "software_version": APP_VERSION,
            "input_digest": _input_digest(filtered),
        },
    }


def run_pareto(db: Session, req: dict) -> dict:
    started = time.perf_counter()
    snapshot = resolve_snapshot(db, req.get("snapshot_uid"))
    criteria = [c for c in (req.get("criteria") or ["delta_v", "duration", "diameter"]) if c in me.CRITERIA]
    dataset = build_dataset(db, snapshot, criteria, req.get("filters"))
    if not dataset["rows"]:
        raise ValueError("no candidates satisfy the active criteria and filters")
    weights = resolve_weights(req.get("weights"), criteria, renormalize=bool(req.get("renormalize_weights")))
    normalized = me.normalize_matrix(dataset["matrix"], dataset["directions"],
                                     req.get("normalization") or "minmax")
    # Normalised columns are direction-corrected, so Pareto works in benefit space.
    front = me.pareto_dominance(normalized, ["benefit"] * len(criteria))
    oriented = normalized
    # Dominance counts are O(N^2); for very large populations they are omitted
    # from the bulk payload (the candidate profile computes them on demand).
    count_dominance = len(dataset["rows"]) <= 2000
    counts: list[tuple[int | None, int | None]] = []
    if count_dominance:
        for i in range(len(dataset["rows"])):
            ge = np.all(oriented >= oriented[i], axis=1)
            gt = np.any(oriented > oriented[i], axis=1)
            counts.append((int(np.count_nonzero(ge & gt)), int(np.count_nonzero(
                np.all(oriented[i] >= oriented, axis=1) & np.any(oriented[i] > oriented, axis=1)))))
    else:
        # Keep the frontier table meaningful without an O(N^2) matrix: dominance
        # counts are computed only for the non-dominated candidates themselves.
        counts = [(None, None)] * len(dataset["rows"])
        for i in np.flatnonzero(front):
            ge = np.all(oriented >= oriented[i], axis=1)
            gt = np.any(oriented > oriented[i], axis=1)
            counts[int(i)] = (int(np.count_nonzero(ge & gt)), int(np.count_nonzero(
                np.all(oriented[i] >= oriented, axis=1) & np.any(oriented[i] > oriented, axis=1))))
    scored = me.composite_scores(normalized, me.weight_vector(weights, criteria))
    ranks = me.ranking_from_scores(scored)
    candidates = []
    for i, row in enumerate(dataset["rows"]):
        candidates.append({
            **row,
            "pareto": bool(front[i]),
            "dominated_by_count": counts[i][0] if count_dominance else None,
            "dominates_count": counts[i][1] if count_dominance else None,
            "score": r6(scored[i]),
            "rank": int(ranks[i]),
            "normalized": {c: r6(normalized[i, j]) for j, c in enumerate(criteria)},
        })
    candidates.sort(key=lambda c: (-c["score"], c["des"]))
    frontier = [c for c in candidates if c["pareto"]]
    duration_ms = int((time.perf_counter() - started) * 1000)
    config = {
        "criteria": criteria,
        "weights": weights,
        "normalization": req.get("normalization") or "minmax",
        "filters": req.get("filters") or {},
        "snapshot_uid": snapshot.uid,
    }
    summary = {
        "criteria": criteria,
        "population": len(candidates),
        "pareto_count": len(frontier),
        "dominated_count": len(candidates) - len(frontier),
        "frontier_share": round(len(frontier) / len(candidates), 6) if candidates else 0.0,
        "directions": {c: me.CRITERIA[c].direction for c in criteria},
        "interpretation": (
            "A candidate is Pareto-efficient when no other candidate is at least as good on "
            "every active criterion and strictly better on at least one. Pareto efficiency is "
            "not a mission recommendation: it only states that the trade-off cannot be improved "
            "on all criteria simultaneously within this dataset."
        ),
    }
    run = persist_run(db, snapshot, "pareto", config,
                      {"summary": summary, "candidate_count": len(candidates)},
                      seed=None, duration_ms=duration_ms,
                      input_digest=_input_digest(dataset["rows"]))
    return {
        "kind": "pareto",
        "analysis_uid": run.uid,
        "created_at": run.created_at.isoformat(),
        "duration_ms": duration_ms,
        "dataset": dataset_meta(db, snapshot),
        "criteria": [{**c, "active": c["key"] in criteria} for c in criterion_catalog()],
        "active_criteria": criteria,
        "weights": weights,
        "normalization": config["normalization"],
        "population": {
            "total_in_snapshot": dataset["total_in_snapshot"],
            "ranked": len(candidates),
            "excluded_missing_active_criteria": len(dataset["excluded_missing"]),
        },
        "summary": summary,
        "frontier": frontier[:150],
        "candidates": candidates,
        "model": {
            "model_version": me.MODEL_VERSION,
            "missing_policy": me.MISSING_POLICY,
            "input_digest": _input_digest(dataset["rows"]),
        },
    }


def run_monte_carlo(db: Session, req: dict) -> dict:
    started = time.perf_counter()
    snapshot = resolve_snapshot(db, req.get("snapshot_uid"))
    criteria = [c for c in (req.get("criteria") or ["delta_v", "duration", "diameter"]) if c in me.CRITERIA]
    if not criteria:
        raise ValueError("no valid criteria selected")
    normalization = req.get("normalization") or "minmax"
    if normalization not in ("minmax", "percentile"):
        raise ValueError("normalization must be 'minmax' or 'percentile'")
    simulations = int(req.get("simulations") or DEFAULT_SIMULATIONS)
    if not (MONTE_CARLO_MIN_SIMS <= simulations <= MONTE_CARLO_MAX_SIMS):
        raise ValueError(f"simulations must be between {MONTE_CARLO_MIN_SIMS} and {MONTE_CARLO_MAX_SIMS}")
    seed = int(req.get("seed") if req.get("seed") is not None else DEFAULT_SEED)
    alpha_in = req.get("alpha") or {}
    alpha = {}
    for c in criteria:
        try:
            value = float(alpha_in.get(c, 1.0))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Dirichlet parameter for {c} must be numeric") from exc
        if value <= 0 or not math.isfinite(value):
            raise ValueError(f"Dirichlet parameter for {c} must be a positive finite number")
        alpha[c] = value
    top_k = int(req.get("top_k") or 10)
    base_weights = resolve_weights(req.get("weights"), criteria, renormalize=bool(req.get("renormalize_weights")))
    dataset = build_dataset(db, snapshot, criteria, req.get("filters"))
    if len(dataset["rows"]) < 2:
        raise ValueError("Monte Carlo analysis requires at least two eligible candidates")

    normalized = me.normalize_matrix(dataset["matrix"], dataset["directions"], normalization)
    meta = [
        {"id": row["id"], "des": row["des"], "des_full": row["fullname"],
         "diameter_km": row["diameter_km"], "occ": row["occ"]}
        for row in dataset["rows"]
    ]
    mc = me.monte_carlo_weights(normalized, meta, criteria, alpha, simulations, seed, top_k)
    mc["weights_summary"] = mc["weights_summary"]
    mc["base_weights"] = base_weights
    mc["normalization"] = normalization
    mc["dataset_uid"] = snapshot.uid
    mc["generated_at"] = datetime.now(timezone.utc).isoformat()
    duration_ms = int((time.perf_counter() - started) * 1000)
    mc["duration_ms"] = duration_ms
    config = {
        "criteria": criteria,
        "alpha": alpha,
        "simulations": simulations,
        "seed": seed,
        "top_k": top_k,
        "normalization": normalization,
        "base_weights": base_weights,
        "filters": req.get("filters") or {},
        "snapshot_uid": snapshot.uid,
        "sampler": "Dirichlet via normalised Gamma variates",
        "software_version": APP_VERSION,
        "model_version": me.MODEL_VERSION,
    }
    run = persist_run(db, snapshot, "monte_carlo", config, mc, seed=seed,
                      duration_ms=duration_ms, input_digest=_input_digest(dataset["rows"]))
    return {
        "kind": "monte_carlo",
        "analysis_uid": run.uid,
        "created_at": run.created_at.isoformat(),
        "dataset": dataset_meta(db, snapshot),
        "criteria": [{**c, "active": c["key"] in criteria} for c in criterion_catalog()],
        "active_criteria": criteria,
        "config": config,
        "population": {
            "total_in_snapshot": dataset["total_in_snapshot"],
            "ranked": len(dataset["rows"]),
            "excluded_missing_active_criteria": len(dataset["excluded_missing"]),
        },
        "result": mc,
        "caveat": (
            "Robustness statistics are conditional on the chosen weight distribution "
            f"(Dirichlet{tuple(alpha[c] for c in criteria)}), normalization method and the "
            "eligible candidate population. They describe preference sensitivity, not "
            "physical mission probability."
        ),
    }


def run_findings(db: Session, req: dict) -> dict:
    """Rank the population and attach seeded Monte Carlo and Pareto evidence.

    The ranking and the simulation use the same snapshot, active criteria,
    normalisation and filters. Pareto status comes from the ranking engine;
    top-1 and top-3 frequencies come from the seeded Dirichlet draws. Nothing
    is estimated in the browser or copied from an unrelated stored run.
    """
    started = time.perf_counter()
    snapshot = resolve_snapshot(db, req.get("snapshot_uid"))
    criteria = [c for c in (req.get("criteria") or me.DEFAULT_CRITERIA) if c in me.CRITERIA]
    if not criteria:
        raise ValueError("no valid criteria selected")
    normalization = req.get("normalization") or "minmax"
    if normalization not in ("minmax", "percentile"):
        raise ValueError("normalization must be 'minmax' or 'percentile'")
    weights = resolve_weights(req.get("weights"), criteria,
                              renormalize=bool(req.get("renormalize_weights")))
    simulations = int(req.get("simulations") or 1000)
    if not (MONTE_CARLO_MIN_SIMS <= simulations <= 5000):
        raise ValueError("findings simulations must be between 100 and 5000")
    seed = int(req.get("seed") if req.get("seed") is not None else DEFAULT_SEED)
    top_n = int(req.get("top_n") or 5)
    if not (3 <= top_n <= 10):
        raise ValueError("findings top_n must be between 3 and 10")
    filters = req.get("filters") or {}

    cache_config = {
        "snapshot_uid": snapshot.uid,
        "criteria": criteria,
        "weights": weights,
        "normalization": normalization,
        "filters": filters,
        "simulations": simulations,
        "seed": seed,
        "top_n": top_n,
    }
    cache_key = hashlib.sha256(
        json.dumps(cache_config, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()
    now = time.monotonic()
    hit = _FINDINGS_CACHE.get(cache_key)
    if hit and now - hit["created_monotonic"] < FINDINGS_CACHE_TTL_SECONDS:
        return {**hit["payload"], "cached": True,
                "cache_age_seconds": round(now - hit["created_monotonic"], 1)}

    dataset = build_dataset(db, snapshot, criteria, filters)
    if len(dataset["rows"]) < 2:
        raise ValueError("findings require at least two eligible candidates")
    ranked = compute_ranking(dataset["rows"], dataset["matrix"], criteria,
                             weights, normalization)
    normalized = me.normalize_matrix(dataset["matrix"], dataset["directions"], normalization)
    meta = [
        {"id": row["id"], "des": row["des"], "des_full": row["fullname"],
         "diameter_km": row["diameter_km"], "occ": row["occ"]}
        for row in dataset["rows"]
    ]
    alpha = {c: 1.0 for c in criteria}
    mc = me.monte_carlo_weights(normalized, meta, criteria, alpha, simulations, seed,
                                max(top_n, 5))
    robustness = {c["id"]: c for c in mc["candidates"]}
    findings = []
    for candidate in ranked["candidates"][:top_n]:
        evidence = robustness.get(candidate["id"], {})
        findings.append({
            "id": candidate["id"],
            "des": candidate["des"],
            "fullname": candidate["fullname"],
            "rank": candidate["rank"],
            "score": candidate["score"],
            "pareto": candidate["pareto"],
            "dominated_by_count": candidate.get("dominated_by_count"),
            "top1_freq": evidence.get("top1_freq"),
            "top3_freq": evidence.get("top3_freq"),
            "mean_rank": evidence.get("mean_rank"),
            "rank_std": evidence.get("rank_std"),
        })
    duration_ms = int((time.perf_counter() - started) * 1000)
    payload = {
        "kind": "findings",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "cached": False,
        "duration_ms": duration_ms,
        "dataset": dataset_meta(db, snapshot),
        "criteria": [{**c, "active": c["key"] in criteria} for c in criterion_catalog()],
        "active_criteria": criteria,
        "weights": weights,
        "normalization": normalization,
        "filters": filters,
        "population": {
            "total_in_snapshot": dataset["total_in_snapshot"],
            "after_filters": dataset["filtered_count"],
            "ranked": len(dataset["rows"]),
            "excluded_missing_active_criteria": len(dataset["excluded_missing"]),
            "pareto_count": ranked["summary"]["pareto_count"],
        },
        "simulation": {
            "simulations": simulations,
            "seed": seed,
            "alpha": alpha,
            "sampler": "Dirichlet via normalised Gamma variates",
            "caveat": (
                "Top-1 and top-3 values are observed frequencies across seeded weight "
                "draws. They describe sensitivity to stated preferences, not the physical "
                "probability that a mission succeeds."
            ),
        },
        "findings": findings,
    }
    if len(_FINDINGS_CACHE) >= FINDINGS_CACHE_MAX_ENTRIES:
        oldest = min(_FINDINGS_CACHE, key=lambda k: _FINDINGS_CACHE[k]["created_monotonic"])
        _FINDINGS_CACHE.pop(oldest, None)
    _FINDINGS_CACHE[cache_key] = {"created_monotonic": now, "payload": payload}
    return payload


def run_sensitivity(db: Session, req: dict) -> dict:
    started = time.perf_counter()
    snapshot = resolve_snapshot(db, req.get("snapshot_uid"))
    criteria = [c for c in (req.get("criteria") or ["delta_v", "duration", "diameter"]) if c in me.CRITERIA]
    normalization = req.get("normalization") or "minmax"
    weights = resolve_weights(req.get("weights"), criteria, renormalize=bool(req.get("renormalize_weights")))
    top_k = int(req.get("top_k") or 10)
    dataset = build_dataset(db, snapshot, criteria, req.get("filters"))
    if len(dataset["rows"]) < 3:
        raise ValueError("sensitivity analysis requires at least three eligible candidates")
    normalized = me.normalize_matrix(dataset["matrix"], dataset["directions"], normalization)
    sweeps = me.weight_sensitivity(normalized, criteria, weights, steps=int(req.get("steps") or 11), top_k=top_k)
    comparison = me.normalization_comparison(dataset["matrix"], dataset["directions"], criteria, weights, top_k)
    correlations = me.criterion_correlation(dataset["matrix"], criteria)

    base_norm = me.normalize_matrix(dataset["matrix"], dataset["directions"], normalization)
    base_scores = me.composite_scores(base_norm, me.weight_vector(weights, criteria))
    base_top = set(np.argsort(-base_scores, kind="mergesort")[:top_k].tolist())

    diameter_median = float(np.nanmedian(dataset["matrix"][:, criteria.index("diameter")])) if "diameter" in criteria else None
    dv_median = float(np.nanmedian(dataset["matrix"][:, criteria.index("delta_v")])) if "delta_v" in criteria else None
    subsets = []
    definitions = [("all_eligible", np.ones(len(dataset["rows"]), dtype=bool), "All eligible candidates")]
    if diameter_median is not None:
        mask = dataset["matrix"][:, criteria.index("diameter")] >= diameter_median
        definitions.append(("diameter_above_median", mask,
                            f"Diameter >= median ({round(diameter_median, 4)} km)"))
    if dv_median is not None:
        mask = dataset["matrix"][:, criteria.index("delta_v")] <= dv_median
        definitions.append(("dv_below_median", mask,
                            f"Delta-v <= median ({round(dv_median, 3)} km/s)"))
    matched_mask = np.array([bool(r.get("matched_sbdb")) for r in dataset["rows"]], dtype=bool)
    if matched_mask.sum() >= top_k:
        definitions.append(("sbdb_matched_only", matched_mask, "Candidates matched to an SBDB record"))
    for key, mask, label in definitions:
        if mask.sum() < max(3, top_k):
            continue
        sub_matrix = dataset["matrix"][mask]
        sub_z = me.normalize_matrix(sub_matrix, dataset["directions"], normalization)
        sub_scores = me.composite_scores(sub_z, me.weight_vector(weights, criteria))
        sub_top = set(np.argsort(-sub_scores, kind="mergesort")[:top_k].tolist())
        global_indices = np.flatnonzero(mask)
        sub_top_global = {int(global_indices[i]) for i in sub_top}
        subsets.append({
            "key": key,
            "label": label,
            "population": int(mask.sum()),
            "top_k_overlap_with_base": round(len(sub_top_global & base_top) / top_k, 6),
            "top_candidate": dataset["rows"][int(global_indices[int(np.argmax(sub_scores))])]["des"],
            "excluded": int(mask.size - mask.sum()),
        })

    duration_ms = int((time.perf_counter() - started) * 1000)
    payload = {
        "criteria": criteria,
        "weights": weights,
        "normalization": normalization,
        "top_k": top_k,
        "population": len(dataset["rows"]),
        "weight_sensitivity": sweeps,
        "normalization_comparison": comparison,
        "criterion_correlations": correlations,
        "filter_sensitivity": subsets,
        "rank_dispersion": {
            "criteria": criteria,
            "note": "Rank dispersion is estimated from one-at-a-time weight sweeps; see Monte Carlo for sampling-based dispersion.",
        },
    }
    config = {"criteria": criteria, "weights": weights, "normalization": normalization,
              "top_k": top_k, "snapshot_uid": snapshot.uid, "filters": req.get("filters") or {}}
    run = persist_run(db, snapshot, "sensitivity", config,
                      {"filter_sensitivity": subsets,
                       "normalization_spearman": comparison["spearman_between_methods"],
                       "max_rank_shift": comparison["max_rank_shift"]},
                      seed=None, duration_ms=duration_ms,
                      input_digest=_input_digest(dataset["rows"]))
    return {
        "kind": "sensitivity",
        "analysis_uid": run.uid,
        "created_at": run.created_at.isoformat(),
        "duration_ms": duration_ms,
        "dataset": dataset_meta(db, snapshot),
        "criteria": [{**c, "active": c["key"] in criteria} for c in criterion_catalog()],
        "active_criteria": criteria,
        "population": {
            "total_in_snapshot": dataset["total_in_snapshot"],
            "ranked": len(dataset["rows"]),
            "excluded_missing_active_criteria": len(dataset["excluded_missing"]),
        },
        "result": payload,
        "model": {"model_version": me.MODEL_VERSION, "missing_policy": me.MISSING_POLICY},
    }


def run_statistics(db: Session, req: dict) -> dict:
    snapshot = resolve_snapshot(db, req.get("snapshot_uid"))
    criteria = [c for c in (req.get("criteria") or ["delta_v", "duration", "diameter"]) if c in me.CRITERIA]
    dataset = build_dataset(db, snapshot, criteria, req.get("filters"))
    if len(dataset["rows"]) < 3:
        raise ValueError("statistics require at least three eligible candidates")
    weights = resolve_weights(req.get("weights"), criteria, renormalize=bool(req.get("renormalize_weights")))
    normalization = req.get("normalization") or "minmax"
    comparison = me.normalization_comparison(dataset["matrix"], dataset["directions"], criteria, weights, 10)
    correlations = me.criterion_correlation(dataset["matrix"], criteria)
    stats = {
        "n": len(dataset["rows"]),
        "descriptive": [],
        "correlations": correlations,
        "normalization_comparison": {
            "spearman": comparison["spearman_between_methods"],
            "kendall": comparison["kendall_between_methods"],
            "max_rank_shift": comparison["max_rank_shift"],
            "mean_rank_shift": comparison["mean_rank_shift"],
            "top_k_overlap": comparison["top_k_overlap"],
            "changed_candidates": comparison["changed_candidates"],
        },
    }
    for j, key in enumerate(criteria):
        col = dataset["matrix"][:, j]
        stats["descriptive"].append({
            "criterion": key,
            "label": me.CRITERIA[key].label,
            "unit": me.CRITERIA[key].unit,
            "direction": me.CRITERIA[key].direction,
            "n": int(np.count_nonzero(~np.isnan(col))),
            "missing": int(np.count_nonzero(np.isnan(col))),
            "min": r6(np.nanmin(col)),
            "p25": r6(np.nanpercentile(col, 25)),
            "median": r6(np.nanmedian(col)),
            "p75": r6(np.nanpercentile(col, 75)),
            "max": r6(np.nanmax(col)),
            "mean": r6(np.nanmean(col)),
            "std": r6(np.nanstd(col)),
        })
    return {
        "kind": "statistics",
        "dataset": dataset_meta(db, snapshot),
        "criteria": [{**c, "active": c["key"] in criteria} for c in criterion_catalog()],
        "active_criteria": criteria,
        "weights": weights,
        "normalization": normalization,
        "result": stats,
    }


def methodology_example(db: Session, asteroid_id: int, criteria: list[str],
                        weights: dict | None, normalization: str = "minmax") -> dict:
    snapshot = resolve_snapshot(db, None)
    dataset = build_dataset(db, snapshot, criteria, None)
    target_index = next((i for i, r in enumerate(dataset["rows"]) if r["id"] == asteroid_id), None)
    if target_index is None:
        raise LookupError("candidate is not part of the complete analysis population")
    weights = resolve_weights(weights, criteria, renormalize=True)
    directions = [me.CRITERIA[c].direction for c in criteria]
    z = me.normalize_matrix(dataset["matrix"], directions, normalization)
    w = me.weight_vector(weights, criteria)
    scores = me.composite_scores(z, w)
    ranks = me.ranking_from_scores(scores)
    row = dataset["rows"][target_index]
    steps = []
    for j, key in enumerate(criteria):
        criterion = me.CRITERIA[key]
        column = dataset["matrix"][:, j]
        lo = r6(np.nanmin(column))
        hi = r6(np.nanmax(column))
        raw = _num(row.get(_field_for(key)))
        if criterion.direction == "benefit":
            formula = f"({raw} - {lo}) / ({hi} - {lo})"
        else:
            formula = f"({hi} - {raw}) / ({hi} - {lo})"
        steps.append({
            "criterion": key,
            "label": criterion.label,
            "direction": criterion.direction,
            "unit": criterion.unit,
            "raw": raw,
            "population_min": lo,
            "population_max": hi,
            "normalized": r6(z[target_index, j]),
            "weight": r6(weights[key]),
            "contribution": r6(z[target_index, j] * w[j]),
            "formula": formula,
            "source": criterion.source,
        })
    return {
        "dataset": dataset_meta(db, snapshot),
        "criterion": "diameter",
        "candidate": {**row, "rank": int(ranks[target_index]), "score": r6(scores[target_index])},
        "criteria": criteria,
        "normalization": normalization,
        "weights": weights,
        "steps": steps,
        "score": r6(scores[target_index]),
        "score_equation": " + ".join(f"{r6(s['normalized'])} x {r6(s['weight'])}" for s in steps)
        + f" = {r6(scores[target_index])}",
        "population_size": len(dataset["rows"]),
    }


def run_compare(db: Session, req: dict) -> dict:
    """Rank within the full population, then return the selected candidates."""
    ids = [int(i) for i in req.get("candidate_ids") or []]
    if len(ids) < 2:
        raise ValueError("comparison requires at least two candidates")
    if len(ids) > 6:
        raise ValueError("comparison supports at most six candidates")
    filters = dict(req.get("filters") or {})
    filters.pop("candidate_ids", None)
    payload = run_ranking(db, {
        "snapshot_uid": req.get("snapshot_uid"),
        "criteria": req.get("criteria"),
        "weights": req.get("weights"),
        "renormalize_weights": req.get("renormalize_weights", False),
        "normalization": req.get("normalization"),
        "filters": filters,
        "include_baseline": True,
        "persist": False,
        "limit": MAX_CANDIDATES,
    })
    index = {c["id"]: c for c in payload["candidates"]}
    missing = [i for i in ids if i not in index]
    if missing:
        raise LookupError(f"candidates not in the ranked population: {missing}")
    picked = [index[i] for i in ids]
    snapshot = resolve_snapshot(db, req.get("snapshot_uid"))
    mc_run = (db.query(AnalysisRun)
              .filter(AnalysisRun.snapshot_id == snapshot.id, AnalysisRun.kind == "monte_carlo")
              .order_by(AnalysisRun.created_at.desc()).first())
    robustness = {}
    if mc_run and mc_run.result:
        for candidate in mc_run.result.get("candidates", []):
            if candidate.get("id") in ids:
                robustness[candidate["id"]] = {
                    "top1_freq": candidate.get("top1_freq"),
                    "top3_freq": candidate.get("top3_freq"),
                    "mean_rank": candidate.get("mean_rank"),
                    "median_rank": candidate.get("median_rank"),
                    "rank_std": candidate.get("rank_std"),
                    "best_rank": candidate.get("best_rank"),
                    "worst_rank": candidate.get("worst_rank"),
                    "simulations": mc_run.result.get("simulations"),
                    "seed": mc_run.result.get("seed"),
                }
    return {
        "kind": "comparison",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": payload["dataset"],
        "criteria": payload["criteria"],
        "active_criteria": payload["active_criteria"],
        "weights": payload["weights"],
        "normalization": payload["normalization"],
        "population": payload["population"],
        "candidates": picked,
        "robustness": robustness,
        "robustness_run": mc_run.uid if mc_run else None,
        "model": payload["model"],
    }


def data_audit(db: Session, snapshot_uid: str | None = None) -> dict:
    snapshot = resolve_snapshot(db, snapshot_uid)
    asteroids = db.query(Asteroid).filter(Asteroid.snapshot_id == snapshot.id).all()
    rows = [candidate_row(a) for a in asteroids]
    report = dict(snapshot.validation_report or {})
    occ_disagreements = [
        {"des": r["des"], "nhats_occ": r["occ"], "sbdb_condition_code": r["sbdb_condition_code"]}
        for r in rows
        if r["occ"] is not None and r["sbdb_condition_code"] is not None and r["occ"] != r["sbdb_condition_code"]
    ]
    derived = [r for r in rows if r["diameter_source"] in ("estimated_h_albedo", "nhats_size_range_midpoint")]
    return {
        "dataset": dataset_meta(db, snapshot),
        "source_health": snapshot.source_health,
        "validation_report": report,
        "transformation_log": snapshot.transformation_log,
        "exclusion_log": snapshot.exclusion_log,
        "counts": {
            "nhats_records": snapshot.nhats_count,
            "sbdb_records": snapshot.sbdb_count,
            "matched": snapshot.matched_count,
            "eligible": snapshot.eligible_count,
            "excluded": snapshot.excluded_count,
            "duplicates": snapshot.duplicate_count,
            "match_rate": round(snapshot.matched_count / snapshot.nhats_count, 6) if snapshot.nhats_count else 0.0,
        },
        "missing_by_criterion": report.get("missing_by_criterion", {}),
        "diameter_sources": report.get("diameter_sources", {}),
        "quality_flags": report.get("quality_flag_counts", {}),
        "occ_cross_check": {
            "compared": sum(1 for r in rows if r["occ"] is not None and r["sbdb_condition_code"] is not None),
            "disagreements": len(occ_disagreements),
            "examples": occ_disagreements[:25],
            "note": (
                "NHATS OCC and SBDB condition code describe the same orbit-fit quality scale but "
                "can be computed from different orbit solutions and epochs, so occasional "
                "disagreement is expected and does not by itself indicate an error."
            ),
        },
        "derived_diameters": {
            "count": len(derived),
            "share": round(len(derived) / len(rows), 6) if rows else 0.0,
            "note": (
                "Derived diameters are flagged individually. A published SBDB diameter is always "
                "preferred; H+albedo estimates require both values; otherwise the NHATS size "
                "interval midpoint is used and carries its half-range as an uncertainty bound."
            ),
        },
        "input_digest": _input_digest(rows),
        "software_version": APP_VERSION,
        "model_version": me.MODEL_VERSION,
    }
