"""Cross-snapshot comparison of rankings and Pareto frontiers.

Two effects must be separated:

1. **Population effect** — a broader NHATS query admits candidates that were
   absent before, so leaders and frontier membership can change even if every
   shared candidate kept identical data.
2. **Normalisation effect** — min-max normalisation is population-dependent, so
   the same candidate can receive a different score when the population changes.

Both views are reported:

* ``own_population`` — what each snapshot's workspace displays, each normalised
  within its own population.
* ``common_population`` — shared designations only, re-normalised and re-ranked
  together, which removes population-size effects.

A further caveat is measured explicitly: widening NHATS constraints can change
which opportunity NHATS reports for an object (a lower delta-v trajectory with a
longer duration may now fit inside the query). Criterion values can therefore
differ for shared designations. The value-stable subset isolates genuine ranking
effects from that opportunity re-selection.
"""
from __future__ import annotations

import math
import time
from datetime import datetime, timezone

import numpy as np
from sqlalchemy.orm import Session

from app.models import Asteroid, Snapshot
from app.services import analysis
from app.services import math_engine as me


def _snapshot_by_uid(db: Session, uid: str) -> Snapshot:
    snapshot = db.query(Snapshot).filter(Snapshot.uid == uid, Snapshot.status == "complete").first()
    if snapshot is None:
        raise LookupError(f"completed snapshot '{uid}' not found")
    return snapshot


def _top_des(rows: list[dict], ranked: dict, k: int) -> list[str]:
    ordered = sorted(ranked["candidates"], key=lambda c: c["rank"])[:k]
    return [c["des"] for c in ordered]


def _rank_map(ranked: dict) -> dict[str, int]:
    return {c["des"]: c["rank"] for c in ranked["candidates"]}


def _frontier_set(ranked: dict) -> set[str]:
    return {c["des"] for c in ranked["candidates"] if c["pareto"]}


def _values_by_des(rows: list[dict]) -> dict[str, dict]:
    return {row["des"]: row for row in rows}


def compare_snapshots(db: Session, request: dict) -> dict:
    started = time.perf_counter()
    base = _snapshot_by_uid(db, request["base_snapshot_uid"])
    target = _snapshot_by_uid(db, request["target_snapshot_uid"])
    criteria = [c for c in (request.get("criteria") or list(me.DEFAULT_CRITERIA)) if c in me.CRITERIA]
    if not criteria:
        raise ValueError("at least one valid criterion is required")
    normalization = request.get("normalization") or "minmax"
    weights = analysis.resolve_weights(request.get("weights"), criteria, renormalize=True)
    top_k = int(request.get("top_k") or 10)

    dataset_a = analysis.build_dataset(db, base, criteria, None)
    dataset_b = analysis.build_dataset(db, target, criteria, None)
    if not dataset_a["rows"] or not dataset_b["rows"]:
        raise ValueError("both snapshots must contain candidates complete on the active criteria")

    ranked_a = analysis.compute_ranking(dataset_a["rows"], dataset_a["matrix"], criteria,
                                        weights, normalization, count_dominance=False)
    ranked_b = analysis.compute_ranking(dataset_b["rows"], dataset_b["matrix"], criteria,
                                        weights, normalization, count_dominance=False)

    values_a = _values_by_des(dataset_a["rows"])
    values_b = _values_by_des(dataset_b["rows"])
    des_a, des_b = set(values_a), set(values_b)
    common = sorted(des_a & des_b)
    if len(common) < 3:
        raise ValueError("snapshots share fewer than three candidates; comparison is not meaningful")

    # --- common-population re-ranking (apples to apples) --------------------
    common_rows = [values_a[des] for des in common]
    matrix_common_a = np.array([[analysis._num(values_a[d].get(analysis._field_for(c)))
                                for c in criteria] for d in common], dtype=float)
    matrix_common_b = np.array([[analysis._num(values_b[d].get(analysis._field_for(c)))
                                for c in criteria] for d in common], dtype=float)
    common_ranked_a = analysis.compute_ranking(common_rows, matrix_common_a, criteria, weights,
                                               normalization, pareto=False, count_dominance=False)
    common_ranked_b = analysis.compute_ranking(common_rows, matrix_common_b, criteria, weights,
                                               normalization, pareto=False, count_dominance=False)
    rank_common_a = _rank_map(common_ranked_a)
    rank_common_b = _rank_map(common_ranked_b)
    rank_own_a = _rank_map(ranked_a)
    rank_own_b = _rank_map(ranked_b)

    common_a = np.array([rank_common_a[d] for d in common])
    common_b = np.array([rank_common_b[d] for d in common])
    own_a = np.array([rank_own_a[d] for d in common])
    own_b = np.array([rank_own_b[d] for d in common])

    # --- Pareto on each own population and on the common population ---------
    front_own_a = _frontier_set(ranked_a)
    front_own_b = _frontier_set(ranked_b)
    normalized_common_a = me.normalize_matrix(matrix_common_a, dataset_a["directions"], normalization)
    normalized_common_b = me.normalize_matrix(matrix_common_b, dataset_b["directions"], normalization)
    front_common_a = {des for des, keep in zip(common, me.pareto_dominance(
        normalized_common_a, ["benefit"] * len(criteria))) if keep}
    front_common_b = {des for des, keep in zip(common, me.pareto_dominance(
        normalized_common_b, ["benefit"] * len(criteria))) if keep}

    # --- Did the underlying criterion values change for shared objects? -----
    def _criterion_values(row: dict) -> tuple:
        return tuple(float(row.get(analysis._field_for(c)) or 0.0) for c in criteria)

    changed = {c: 0 for c in criteria}
    value_stable: list[str] = []
    changed_examples = []
    for des in common:
        before, after = _criterion_values(values_a[des]), _criterion_values(values_b[des])
        fields_changed = [c for j, c in enumerate(criteria) if abs(before[j] - after[j]) > 1e-9]
        for c in fields_changed:
            changed[c] += 1
        if not fields_changed:
            value_stable.append(des)
        elif len(changed_examples) < 5:
            changed_examples.append({
                "des": des,
                "changed": fields_changed,
                "before": {c: values_a[des].get(analysis._field_for(c)) for c in criteria},
                "after": {c: values_b[des].get(analysis._field_for(c)) for c in criteria},
            })

    criterion_changes = {
        "shared_candidates": len(common),
        "value_stable_count": len(value_stable),
        "values_changed_count": len(common) - len(value_stable),
        "changed_by_criterion": changed,
        "examples": changed_examples,
        "explanation": (
            "NHATS reports the best opportunity inside the submitted constraints. Widening the "
            "delta-v or duration cap can therefore change the reported minimum for the same "
            "asteroid (for example a slower but lower-delta-v trajectory becomes admissible). "
            "These are real data changes for this decision problem, not measurement revisions."
        ),
    }

    # --- Movers on the common population ------------------------------------
    movers = []
    for des in common:
        delta = rank_common_a[des] - rank_common_b[des]
        row_a, row_b = values_a[des], values_b[des]
        movers.append({
            "des": des,
            "fullname": row_b.get("fullname"),
            "rank_before": rank_common_a[des],
            "rank_after": rank_common_b[des],
            "rank_change": delta,
            "rank_before_own_population": rank_own_a[des],
            "rank_after_own_population": rank_own_b[des],
            "delta_v_before": row_a.get("min_dv_km_s"),
            "delta_v_after": row_b.get("min_dv_km_s"),
            "duration_before": row_a.get("min_dv_duration_days"),
            "duration_after": row_b.get("min_dv_duration_days"),
            "diameter_before": row_a.get("diameter_km"),
            "diameter_after": row_b.get("diameter_km"),
            "diameter_source_before": row_a.get("diameter_source"),
            "diameter_source_after": row_b.get("diameter_source"),
            "frontier_before": des in front_common_a,
            "frontier_after": des in front_common_b,
        })
    movers.sort(key=lambda m: (-abs(m["rank_change"]), m["des"]))

    # --- Leaderboard changes on each own population -------------------------
    top_a = _top_des(dataset_a["rows"], ranked_a, top_k)
    top_b = _top_des(dataset_b["rows"], ranked_b, top_k)
    entrants = [des for des in top_b if des not in top_a]
    leavers = [des for des in top_a if des not in top_b]
    new_objects = sorted(des_b - des_a)
    removed_objects = sorted(des_a - des_b)

    pareto_new = sorted(front_own_b - front_own_a)
    pareto_lost = sorted(front_own_a - front_own_b)
    pareto_retained = sorted(front_own_a & front_own_b)

    def _scalar(value):
        if value is None:
            return None
        if isinstance(value, float) and not math.isfinite(value):
            return None
        return value

    duration_ms = int((time.perf_counter() - started) * 1000)
    config = {
        "base_snapshot_uid": base.uid,
        "target_snapshot_uid": target.uid,
        "criteria": criteria,
        "weights": weights,
        "normalization": normalization,
        "top_k": top_k,
        "software_version": analysis.APP_VERSION,
        "model_version": me.MODEL_VERSION,
    }
    summary = {
        "base": {
            "uid": base.uid,
            "created_at": base.created_at.isoformat() if base.created_at else None,
            "nhats_params": base.nhats_params,
            "nhats_records": base.nhats_count,
            "matched": base.matched_count,
            "ranked": len(dataset_a["rows"]),
            "excluded_missing_active": len(dataset_a["excluded_missing"]),
            "pareto_count": ranked_a["summary"]["pareto_count"],
            "top": [{"des": c["des"], "score": c["score"], "rank": c["rank"], "pareto": c["pareto"]}
                    for c in ranked_a["candidates"][:top_k]],
        },
        "target": {
            "uid": target.uid,
            "created_at": target.created_at.isoformat() if target.created_at else None,
            "nhats_params": target.nhats_params,
            "nhats_records": target.nhats_count,
            "matched": target.matched_count,
            "ranked": len(dataset_b["rows"]),
            "excluded_missing_active": len(dataset_b["excluded_missing"]),
            "pareto_count": ranked_b["summary"]["pareto_count"],
            "top": [{"des": c["des"], "score": c["score"], "rank": c["rank"], "pareto": c["pareto"]}
                    for c in ranked_b["candidates"][:top_k]],
        },
        "common_population": {
            "count": len(common),
            "added_candidates": len(new_objects),
            "removed_candidates": len(removed_objects),
            "added_examples": new_objects[:25],
            "removed_examples": removed_objects[:25],
        },
        "rankings": {
            "own_population": {
                "top_k": top_k,
                "top_before": top_a,
                "top_after": top_b,
                "top_k_overlap": round(len(set(top_a) & set(top_b)) / top_k, 6),
                "entrants": entrants,
                "leavers": leavers,
                "note": (
                    "Each ranking is normalised within its own population, which is what the "
                    "workspaces display. Differences therefore combine population growth and "
                    "normalisation effects."
                ),
            },
            "common_population": {
                "top_k": top_k,
                "spearman": round(float(me.spearman_rank_correlation(common_a, common_b)), 6),
                "kendall": round(float(me.kendall_tau_b(common_a, common_b)), 6),
                "own_population_spearman": round(float(me.spearman_rank_correlation(own_a, own_b)), 6),
                "top_k_overlap": round(me.top_k_overlap(common_a, common_b, top_k), 6),
                "value_stable": {
                    "count": len(value_stable),
                    "spearman": round(float(me.spearman_rank_correlation(
                        np.array([rank_common_a[d] for d in value_stable]),
                        np.array([rank_common_b[d] for d in value_stable]),
                    )), 6) if len(value_stable) >= 3 else None,
                    "top_k_overlap": round(me.top_k_overlap(
                        np.array([rank_common_a[d] for d in value_stable]),
                        np.array([rank_common_b[d] for d in value_stable]), top_k,
                    ), 6) if len(value_stable) >= 3 else None,
                    "note": (
                        "Shared objects whose criterion values are identical in both snapshots. "
                        "Rank changes here are caused only by population/normalisation changes, "
                        "not by NHATS returning a different opportunity."
                    ),
                },
                "max_rank_change": int(np.abs(common_a - common_b).max()) if common else 0,
                "mean_abs_rank_change": round(float(np.abs(common_a - common_b).mean()), 3) if common else 0.0,
                "moved_more_than_10": int(np.count_nonzero(np.abs(common_a - common_b) > 10)),
                "moved_more_than_100": int(np.count_nonzero(np.abs(common_a - common_b) > 100)),
                "note": (
                    "Shared designations are re-normalised together, isolating ranking changes "
                    "from the population expansion."
                ),
            },
        },
        "criterion_changes": criterion_changes,
        "pareto": {
            "own_population": {
                "count_before": len(front_own_a),
                "count_after": len(front_own_b),
                "retained": len(pareto_retained),
                "new_entrants": len(pareto_new),
                "lost": len(pareto_lost),
                "new_entrant_examples": pareto_new[:25],
                "lost_examples": pareto_lost[:25],
            },
            "common_population": {
                "count_before": len(front_common_a),
                "count_after": len(front_common_b),
                "retained": len(front_common_a & front_common_b),
                "new_entrants": len(front_common_b - front_common_a),
                "lost": len(front_common_a - front_common_b),
                "jaccard": round(len(front_common_a & front_common_b) /
                                 max(1, len(front_common_a | front_common_b)), 6),
                "new_entrant_examples": sorted(front_common_b - front_common_a)[:25],
                "lost_examples": sorted(front_common_a - front_common_b)[:25],
            },
        },
        "movers": movers[:30],
        "methodology_note": (
            "Rank correlations and Pareto comparisons are reported twice: once on each snapshot's own "
            "population (what the application displays) and once on the shared population re-normalised "
            "together. Neither view fully isolates measurement change: widening the query can also change "
            "which opportunity NHATS reports for a shared object. Compare the value-stable subset for "
            "changes driven purely by population and normalisation."
        ),
    }

    result = {
        "kind": "snapshot_comparison",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "duration_ms": duration_ms,
        "dataset": {
            "base": analysis.dataset_meta(db, base),
            "target": analysis.dataset_meta(db, target),
        },
        "criteria": [{**c, "active": c["key"] in criteria} for c in analysis.criterion_catalog()],
        "active_criteria": criteria,
        "weights": weights,
        "normalization": normalization,
        "summary": summary,
        "model": {
            "model_version": me.MODEL_VERSION,
            "software_version": analysis.APP_VERSION,
            "missing_policy": me.MISSING_POLICY,
            "input_digests": {
                "base": analysis._input_digest(dataset_a["rows"]),
                "target": analysis._input_digest(dataset_b["rows"]),
            },
        },
    }
    analysis.persist_run(
        db, target, "snapshot_comparison", config,
        {"summary": summary, "base_snapshot_uid": base.uid},
        seed=None, duration_ms=duration_ms,
        input_digest=result["model"]["input_digests"]["target"],
    )
    return result
