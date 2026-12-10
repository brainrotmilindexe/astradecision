"""Automatic research-data generation.

One function builds the complete numerical evidence bundle for a research
snapshot: population counts, criterion distributions, rank correlations, the
ranking, the Pareto frontier, Monte Carlo frequencies, weight sensitivity and
alternative ranking methods. Every number is computed here — the manuscript
generator only formats values that already exist in the bundle.

The bundle is canonicalised before checksumming, so the same dataset, the same
configuration, the same software and the same seed produce the same checksum.
"""
from __future__ import annotations

import hashlib
import json
import math
import time
from datetime import datetime, timezone

import numpy as np
from sqlalchemy.orm import Session

from app.core.config import APP_VERSION
from app.models import CatalogSnapshot, NeoObject, Snapshot
from app.models.research import ResearchSnapshot
from app.services import analysis, calculations as calc, explore, math_engine as me
from app.services import neo_catalog

DEFAULT_CONFIG: dict = {
    "dataset_kind": "nhats",
    "criteria": ["delta_v", "duration", "diameter"],
    "weights": {"delta_v": 1 / 3, "duration": 1 / 3, "diameter": 1 / 3},
    "normalization": "minmax",
    "filters": {},
    "simulations": 2000,
    "seed": 20261129,
    "top_k": 10,
}

#: Fields that legitimately differ between two identical computations.
VOLATILE_KEYS = {"generated_at", "duration_ms", "computed_at", "elapsed_ms"}


def _r(value, digits: int = 6):
    number = calc.finite(value)
    return None if number is None else round(number, digits)


def canonical(payload) -> str:
    """Stable JSON text with volatile keys removed at any depth."""
    def clean(node):
        if isinstance(node, dict):
            return {k: clean(v) for k, v in node.items() if k not in VOLATILE_KEYS}
        if isinstance(node, list):
            return [clean(v) for v in node]
        if isinstance(node, float):
            return round(node, 10)
        return node

    return json.dumps(clean(payload), sort_keys=True, separators=(",", ":"), default=str)


def checksum(payload) -> str:
    return hashlib.sha256(canonical(payload).encode("utf-8")).hexdigest()


def _distributions(matrix: np.ndarray, criteria: list[str]) -> dict:
    out = {}
    for j, key in enumerate(criteria):
        column = matrix[:, j]
        valid = column[~np.isnan(column)]
        out[key] = {
            "count": int(valid.size),
            "missing": int(matrix.shape[0] - valid.size),
            "min": _r(valid.min()) if valid.size else None,
            "max": _r(valid.max()) if valid.size else None,
            "mean": _r(valid.mean()) if valid.size else None,
            "median": _r(float(np.median(valid))) if valid.size else None,
            "std": _r(valid.std(ddof=1)) if valid.size > 1 else None,
        }
    return out


def _ranking_payload(ranked: dict, criteria: list[str], weights: dict, limit: int = 25) -> dict:
    def row(candidate: dict) -> dict:
        return {
            "rank": candidate["rank"],
            "id": candidate["id"],
            "des": candidate["des"],
            "fullname": candidate["fullname"],
            "score": candidate["score"],
            "pareto": candidate["pareto"],
            "values": {key: _r(candidate.get(analysis._field_for(key))) for key in criteria},
            "breakdown": [
                {"criterion": e["criterion"], "raw": e["raw"], "normalized": e["normalized"],
                 "weight": e["weight"], "contribution": e["contribution"], "unit": e["unit"]}
                for e in candidate["breakdown"]
            ],
        }

    candidates = ranked["candidates"]
    return {
        "top": [row(c) for c in candidates[:limit]],
        "top_10": [c["des"] for c in candidates[:10]],
        "summary": {k: v for k, v in ranked["summary"].items() if k != "histogram"},
        "histogram": ranked["summary"].get("histogram", {"bin_edges": [], "counts": []}),
        "criteria": criteria,
        "weights": weights,
    }


def _alternatives(ranked: dict, normalized: np.ndarray, criteria: list[str],
                  weights: dict, top_k: int = 10) -> dict:
    base_scores = np.array([c["score"] for c in ranked["candidates"]], dtype=float)
    base_ranks = np.array([c["rank"] for c in ranked["candidates"]], dtype=float)
    rows = []
    for j, key in enumerate(criteria):
        scores = normalized[:, j]
        ranks = me.ranking_from_scores(scores)
        rows.append({
            "method": f"single criterion: {key}",
            "criterion": key,
            "spearman_vs_base": _r(me.spearman_rank_correlation(base_scores, scores)),
            "top_k_overlap": _r(me.top_k_overlap(base_ranks, ranks, top_k)),
            "top": [ranked["candidates"][i]["des"] for i in np.argsort(-scores, kind="mergesort")[:5]],
        })
    # Equal weights are an alternative only when the base weights are unequal.
    if len(set(round(v, 9) for v in weights.values())) > 1:
        equal = {key: 1 / len(criteria) for key in criteria}
        scores = me.composite_scores(normalized, me.weight_vector(equal, criteria))
        ranks = me.ranking_from_scores(scores)
        rows.append({
            "method": "equal weights",
            "criterion": None,
            "spearman_vs_base": _r(me.spearman_rank_correlation(base_scores, scores)),
            "top_k_overlap": _r(me.top_k_overlap(base_ranks, ranks, top_k)),
            "top": [ranked["candidates"][i]["des"] for i in np.argsort(-scores, kind="mergesort")[:5]],
            "weights": equal,
        })
    return {"top_k": top_k, "methods": rows}


def _nhats_outputs(db: Session, config: dict) -> dict:
    started = time.perf_counter()
    snapshot = analysis.resolve_snapshot(db, config.get("snapshot_uid"))
    criteria = [c for c in (config.get("criteria") or me.DEFAULT_CRITERIA) if c in me.CRITERIA]
    if not criteria:
        raise ValueError("no valid criteria selected")
    normalization = config.get("normalization") or "minmax"
    if normalization not in ("minmax", "percentile"):
        raise ValueError("normalization must be 'minmax' or 'percentile'")
    weights = analysis.resolve_weights(config.get("weights"), criteria, renormalize=True)
    simulations = int(config.get("simulations") or DEFAULT_CONFIG["simulations"])
    seed = int(config.get("seed") if config.get("seed") is not None else DEFAULT_CONFIG["seed"])
    top_k = int(config.get("top_k") or 10)

    dataset = analysis.build_dataset(db, snapshot, criteria, config.get("filters"))
    if len(dataset["rows"]) < 3:
        raise ValueError("the selected configuration leaves fewer than three eligible candidates")
    ranked = analysis.compute_ranking(dataset["rows"], dataset["matrix"], criteria, weights,
                                      normalization)
    normalized = me.normalize_matrix(dataset["matrix"], dataset["directions"], normalization)

    meta = [
        {"id": row["id"], "des": row["des"], "des_full": row["fullname"],
         "diameter_km": row["diameter_km"], "occ": row["occ"]}
        for row in dataset["rows"]
    ]
    mc = me.monte_carlo_weights(
        normalized, meta, criteria,
        {c: 1.0 for c in criteria}, simulations, seed, top_k,
    )
    sensitivity = me.weight_sensitivity(normalized, criteria, weights, steps=11, top_k=top_k)
    comparison = me.normalization_comparison(dataset["matrix"], dataset["directions"],
                                             criteria, weights, top_k=top_k)
    correlations = me.criterion_correlation(dataset["matrix"], criteria)

    by_rank = ranked["candidates"]
    pareto_rows = [c for c in by_rank if c["pareto"]]
    figure_sample = by_rank[:: max(1, len(by_rank) // 250)][:250]

    outputs = {
        "dataset": {
            "kind": "nhats",
            "uid": snapshot.uid,
            "created_at": snapshot.created_at.isoformat() if snapshot.created_at else None,
            "checksum": snapshot.checksum,
            "nhats_params": snapshot.nhats_params,
            "nhats_version": snapshot.nhats_version,
            "sbdb_version": snapshot.sbdb_version,
            "software_version": APP_VERSION,
            "calculation_version": calc.CALCULATION_VERSION,
        },
        "config": {
            "dataset_kind": "nhats",
            "criteria": criteria,
            "weights": weights,
            "normalization": normalization,
            "filters": config.get("filters") or {},
            "simulations": simulations,
            "seed": seed,
            "top_k": top_k,
        },
        "criteria": [
            {
                "key": key,
                "label": me.CRITERIA[key].label,
                "short_label": me.CRITERIA[key].short_label,
                "unit": me.CRITERIA[key].unit,
                "direction": me.CRITERIA[key].direction,
                "source": me.CRITERIA[key].source,
                "definition": me.CRITERIA[key].definition,
                "weight": _r(weights[key]),
            }
            for key in criteria
        ],
        "population": {
            "total_in_snapshot": dataset["total_in_snapshot"],
            "after_filters": dataset["filtered_count"],
            "ranked": len(dataset["rows"]),
            "excluded_missing_active_criteria": len(dataset["excluded_missing"]),
            "excluded_examples": dataset["excluded_missing"][:10],
            "pareto_count": ranked["summary"]["pareto_count"],
            "pareto_share": _r(ranked["summary"]["pareto_count"] / len(dataset["rows"])),
        },
        "distributions": _distributions(dataset["matrix"], criteria),
        "correlation": correlations,
        "ranking": _ranking_payload(ranked, criteria, weights),
        "pareto": {
            "count": len(pareto_rows),
            "share": _r(len(pareto_rows) / len(by_rank)),
            "top": [
                {"des": c["des"], "fullname": c["fullname"], "score": c["score"]}
                for c in pareto_rows[:15]
            ],
        },
        "monte_carlo": {
            "simulations": mc["simulations"],
            "seed": mc["seed"],
            "alpha": mc["alpha"],
            "candidate_count": mc["candidate_count"],
            "stability": mc["stability"],
            "winners": mc["scenario_winners"],
            "reproducibility": mc["reproducibility"],
        },
        "sensitivity": {
            "weight_sweeps": sensitivity,
            "normalization_comparison": {
                k: v for k, v in comparison.items() if k != "methods"
            },
        },
        "alternative_methods": _alternatives(ranked, normalized, criteria, weights, top_k),
        "figures": {
            "score_histogram": ranked["summary"].get("histogram", {}),
            "score_vs_delta_v": [
                {"x": c["min_dv_km_s"], "y": c["score"], "pareto": c["pareto"], "des": c["des"]}
                for c in figure_sample if c["min_dv_km_s"] is not None
            ],
            "pareto_by_rank": [
                {"rank": c["rank"], "pareto": c["pareto"]} for c in figure_sample
            ],
            "monte_carlo_winners": mc["scenario_winners"][:10],
            "weight_sweeps": {
                key: [{"weight": r["weight"], "spearman": r["spearman_vs_base"],
                       "overlap": r["top_k_overlap"]} for r in rows]
                for key, rows in sensitivity["sweeps"].items()
            },
        },
    }
    outputs["duration_ms"] = int((time.perf_counter() - started) * 1000)
    outputs["generated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return outputs


def _catalogue_outputs(db: Session, config: dict) -> dict:
    started = time.perf_counter()
    snapshot = neo_catalog.latest_catalog(db)
    if snapshot is None:
        raise LookupError("no near-Earth object catalogue has been ingested yet")

    variables = ["a_au", "e", "i_deg", "h_mag", "diameter_km"]
    rows = (
        db.query(NeoObject.spkid, NeoObject.pdes, NeoObject.full_name, NeoObject.orbit_group,
                 *(getattr(NeoObject, key) for key in variables))
        .filter(NeoObject.catalog_id == snapshot.id)
        .all()
    )
    matrix = np.array([[calc.finite(row[i + 4]) for i in range(len(variables))] for row in rows],
                      dtype=float)
    population = explore.population(db, snapshot)
    largest = (
        db.query(NeoObject)
        .filter(NeoObject.catalog_id == snapshot.id, NeoObject.diameter_km.isnot(None))
        .order_by(NeoObject.diameter_km.desc())
        .limit(10)
        .all()
    )
    outputs = {
        "dataset": {
            "kind": "catalogue",
            "uid": snapshot.uid,
            "created_at": snapshot.created_at.isoformat() if snapshot.created_at else None,
            "checksum": snapshot.checksum,
            "object_count": snapshot.object_count,
            "source_name": snapshot.source_name,
            "software_version": APP_VERSION,
            "calculation_version": calc.CALCULATION_VERSION,
        },
        "config": {
            "dataset_kind": "catalogue",
            "criteria": variables,
            "filters": config.get("filters") or {},
        },
        "criteria": [
            {"key": key, **{k: explore.VARIABLES[key][k] for k in ("label", "unit", "kind")}}
            for key in variables
        ],
        "population": {
            "total_in_snapshot": len(rows),
            "ranked": len(rows),
            "object_count": population.get("object_count"),
            "groups": population.get("groups"),
            "diameter_coverage": population.get("diameter_coverage"),
            "median_diameter_km": population.get("median_diameter_km"),
            "median_a_au": population.get("median_a_au"),
            "note": population.get("note"),
        },
        "distributions": _distributions(matrix, variables),
        "correlation": me.criterion_correlation(matrix, variables),
        "ranking": {
            "top": [
                {"rank": i + 1, "des": o.pdes, "fullname": o.full_name,
                 "diameter_km": o.diameter_km, "orbit_group": o.orbit_group}
                for i, o in enumerate(largest)
            ],
            "summary": {"ranked": len(rows), "pareto_count": 0},
            "criteria": variables,
            "weights": {},
        },
        "pareto": {"count": 0, "share": None, "top": []},
        "monte_carlo": None,
        "sensitivity": None,
        "alternative_methods": {"top_k": 0, "methods": []},
        "figures": {},
    }
    outputs["duration_ms"] = int((time.perf_counter() - started) * 1000)
    outputs["generated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return outputs


def build_outputs(db: Session, config: dict) -> dict:
    merged = {**DEFAULT_CONFIG, **(config or {})}
    kind = merged.get("dataset_kind") or "nhats"
    if kind == "nhats":
        return _nhats_outputs(db, merged)
    if kind == "catalogue":
        return _catalogue_outputs(db, merged)
    raise ValueError("dataset_kind must be 'nhats' or 'catalogue'")


def dataset_version(outputs: dict) -> str:
    dataset = outputs["dataset"]
    basis = {
        "kind": dataset.get("kind"),
        "uid": dataset.get("uid"),
        "checksum": dataset.get("checksum"),
        "calculation_version": dataset.get("calculation_version"),
    }
    return hashlib.sha256(canonical(basis).encode("utf-8")).hexdigest()[:24]


def create_snapshot(db: Session, name: str, description: str = "", config: dict | None = None,
                    frozen: bool = False) -> ResearchSnapshot:
    outputs = build_outputs(db, config or {})
    record = ResearchSnapshot(
        name=name,
        description=description,
        dataset_kind=outputs["dataset"]["kind"],
        dataset_uid=outputs["dataset"]["uid"],
        dataset_version=dataset_version(outputs),
        calculation_version=calc.CALCULATION_VERSION,
        config=outputs["config"],
        seed=(outputs["config"].get("seed") if isinstance(outputs["config"], dict) else None),
        outputs=outputs,
        checksum=checksum(outputs),
        frozen=frozen,
        software_version=APP_VERSION,
        duration_ms=int(outputs.get("duration_ms") or 0),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def reproduce(db: Session, snapshot: ResearchSnapshot) -> dict:
    """Recompute the snapshot with its stored configuration and compare."""
    started = time.perf_counter()
    fresh = build_outputs(db, snapshot.config or {})
    fresh_checksum = checksum(fresh)
    return {
        "snapshot_uid": snapshot.uid,
        "stored_checksum": snapshot.checksum,
        "recomputed_checksum": fresh_checksum,
        "identical": fresh_checksum == snapshot.checksum,
        "config": snapshot.config,
        "seed": snapshot.seed,
        "duration_ms": int((time.perf_counter() - started) * 1000),
        "note": (
            "Identical means every canonical numerical output matches. Timestamps and "
            "computation durations are excluded from the checksum by design."
        ),
    }


def serialize(snapshot: ResearchSnapshot, include_outputs: bool = False) -> dict:
    payload = {
        "uid": snapshot.uid,
        "name": snapshot.name,
        "description": snapshot.description,
        "dataset_kind": snapshot.dataset_kind,
        "dataset_uid": snapshot.dataset_uid,
        "dataset_version": snapshot.dataset_version,
        "calculation_version": snapshot.calculation_version,
        "config": snapshot.config,
        "seed": snapshot.seed,
        "checksum": snapshot.checksum,
        "frozen": snapshot.frozen,
        "software_version": snapshot.software_version,
        "duration_ms": snapshot.duration_ms,
        "created_at": snapshot.created_at.isoformat() if snapshot.created_at else None,
    }
    if include_outputs:
        payload["outputs"] = snapshot.outputs
    else:
        population = (snapshot.outputs or {}).get("population") or {}
        payload["summary"] = {
            "ranked": population.get("ranked"),
            "pareto_count": population.get("pareto_count"),
        }
    return payload
