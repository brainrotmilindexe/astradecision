"""Reproducible multi-criteria decision-analysis engine.

Everything here is pure NumPy/SciPy-free arithmetic except the Dirichlet
sampling, which is implemented explicitly via normalised Gamma variates so the
sampling procedure is auditable. All functions raise ``ValueError`` on invalid
input instead of silently substituting values.

Criterion directions
--------------------
``cost``     lower raw values are better (delta-v, mission duration, OCC)
``benefit``  higher raw values are better (diameter / scientific potential)

Missing data is represented as ``np.nan`` and is never converted to zero.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field

import numpy as np

MODEL_VERSION = "mcda-1.0.0"


@dataclass(frozen=True)
class Criterion:
    key: str
    label: str
    short_label: str
    unit: str
    direction: str
    source: str
    definition: str
    color: str
    exploratory: bool = False


CRITERIA: dict[str, Criterion] = {
    "delta_v": Criterion(
        key="delta_v",
        label="Mission delta-v",
        short_label="Δv",
        unit="km/s",
        direction="cost",
        source="NASA/JPL NHATS summary field min_dv.dv",
        definition=(
            "Minimum total mission delta-v available for the object under the "
            "recorded NHATS query constraints (5-day launch window sampling, "
            "8-day minimum stay). Lower is better."
        ),
        color="#22D3EE",
    ),
    "duration": Criterion(
        key="duration",
        label="Mission duration",
        short_label="Duration",
        unit="days",
        direction="cost",
        source="NHATS summary field min_dv.dur (same opportunity as delta-v)",
        definition=(
            "Total round-trip duration of the minimum-delta-v opportunity. It is "
            "deliberately taken from the SAME trajectory record as delta-v; the "
            "separate minimum-duration opportunity is reported but never mixed in. "
            "Lower is better."
        ),
        color="#B46CFF",
    ),
    "diameter": Criterion(
        key="diameter",
        label="Asteroid diameter",
        short_label="Diameter",
        unit="km",
        direction="benefit",
        source="SBDB published diameter, else H+albedo estimate, else NHATS size range midpoint",
        definition=(
            "Effective diameter as a documented proxy for scientific payload "
            "potential. Larger is treated as better for science-oriented profiles. "
            "This is a modelling assumption, not a claim that larger bodies are "
            "always preferable."
        ),
        color="#FFBE55",
    ),
    "occ": Criterion(
        key="occ",
        label="Orbit condition code (exploratory)",
        short_label="OCC",
        unit="code 0-9",
        direction="cost",
        source="NHATS summary field occ; cross-checked against SBDB condition_code",
        definition=(
            "JPL orbit condition code: 0 = well-constrained orbit, 9 = extremely "
            "uncertain. It summarises the quality of the fitted orbit, NOT "
            "navigation risk, spacecraft targeting error or mission success "
            "probability. Included only as an explicitly exploratory criterion."
        ),
        color="#B9F34A",
        exploratory=True,
    ),
}

DEFAULT_CRITERIA = ["delta_v", "duration", "diameter"]
EXPLORATORY_CRITERIA = ["occ"]

MISSING_POLICY = (
    "Candidates missing any active criterion are excluded from that ranking and "
    "reported with an explicit exclusion reason. Missing values are never "
    "imputed as zero and never treated as best or worst automatically."
)


# ---------------------------------------------------------------------------
# Basic statistics helpers
# ---------------------------------------------------------------------------
def average_ranks(values: np.ndarray) -> np.ndarray:
    """1-based ranks with ties receiving the average of the occupied positions."""
    x = np.asarray(values, dtype=float)
    if x.ndim != 1:
        raise ValueError("average_ranks expects a 1-D array")
    if np.isnan(x).any():
        raise ValueError("average_ranks does not accept NaN values")
    n = x.size
    ranks = np.empty(n, dtype=float)
    order = np.argsort(x, kind="mergesort")
    i = 0
    while i < n:
        j = i
        while j + 1 < n and x[order[j + 1]] == x[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        ranks[order[i : j + 1]] = avg
        i = j + 1
    return ranks


def _pearson(a: np.ndarray, b: np.ndarray) -> float:
    if a.size < 2:
        return float("nan")
    a = a - a.mean()
    b = b - b.mean()
    denom = math.sqrt(float(np.dot(a, a)) * float(np.dot(b, b)))
    if denom <= 1e-15:
        return float("nan")
    return float(np.dot(a, b) / denom)


def spearman_rank_correlation(x, y) -> float:
    """Spearman rho computed as Pearson correlation of average ranks."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if x.shape != y.shape:
        raise ValueError("spearman inputs must have equal length")
    if x.size < 2:
        return float("nan")
    return _pearson(average_ranks(x), average_ranks(y))


def kendall_tau_b(x, y) -> float:
    """Kendall tau-b with tie correction (O(n^2) pair enumeration)."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if x.shape != y.shape:
        raise ValueError("kendall inputs must have equal length")
    n = x.size
    if n < 2:
        return float("nan")
    concordant = discordant = 0
    ties_x = ties_y = 0
    for i in range(n - 1):
        dx = x[i + 1 :] - x[i]
        dy = y[i + 1 :] - y[i]
        sx = np.sign(dx)
        sy = np.sign(dy)
        concordant += int(np.sum((sx > 0) & (sy > 0)) + np.sum((sx < 0) & (sy < 0)))
        discordant += int(np.sum((sx > 0) & (sy < 0)) + np.sum((sx < 0) & (sy > 0)))
        ties_x += int(np.sum(sx == 0))
        ties_y += int(np.sum(sy == 0))
    n0 = n * (n - 1) / 2.0
    denom = math.sqrt((n0 - ties_x) * (n0 - ties_y))
    if denom <= 0:
        return float("nan")
    return float((concordant - discordant) / denom)


def top_k_overlap(rank_a, rank_b, k: int) -> float:
    """Jaccard-style overlap of the top-k sets of two rankings (labels aligned by index)."""
    a = np.asarray(rank_a)
    b = np.asarray(rank_b)
    if a.shape != b.shape:
        raise ValueError("rankings must have equal length")
    k = max(1, min(int(k), a.size))
    set_a = set(np.argsort(a, kind="mergesort")[:k].tolist())
    set_b = set(np.argsort(b, kind="mergesort")[:k].tolist())
    return len(set_a & set_b) / k


# ---------------------------------------------------------------------------
# Normalisation
# ---------------------------------------------------------------------------
def normalize_minmax(matrix, directions) -> np.ndarray:
    m = np.array(matrix, dtype=float, copy=True)
    if m.ndim != 2:
        raise ValueError("normalize_minmax expects a 2-D matrix")
    if m.shape[1] != len(directions):
        raise ValueError("number of directions must match matrix columns")
    out = np.full(m.shape, np.nan)
    for j, direction in enumerate(directions):
        if direction not in ("cost", "benefit"):
            raise ValueError(f"unknown criterion direction: {direction}")
        col = m[:, j]
        mask = ~np.isnan(col)
        if not mask.any():
            continue
        lo = float(col[mask].min())
        hi = float(col[mask].max())
        if hi - lo <= 1e-12:
            # Constant column carries no discriminating information.
            out[mask, j] = 0.5
            continue
        z = (col[mask] - lo) / (hi - lo)
        out[mask, j] = z if direction == "benefit" else 1.0 - z
    return out


def normalize_percentile(matrix, directions) -> np.ndarray:
    """Empirical percentile normalisation with average ranks for ties.

    A value's percentile is ``(average_rank - 1) / (n - 1)`` over the observed
    (non-missing) values of that criterion.
    """
    m = np.array(matrix, dtype=float, copy=True)
    if m.ndim != 2:
        raise ValueError("normalize_percentile expects a 2-D matrix")
    if m.shape[1] != len(directions):
        raise ValueError("number of directions must match matrix columns")
    out = np.full(m.shape, np.nan)
    for j, direction in enumerate(directions):
        if direction not in ("cost", "benefit"):
            raise ValueError(f"unknown criterion direction: {direction}")
        col = m[:, j]
        mask = ~np.isnan(col)
        n = int(mask.sum())
        if n == 0:
            continue
        if n == 1 or float(col[mask].max() - col[mask].min()) <= 1e-12:
            out[mask, j] = 0.5
            continue
        ranks = average_ranks(col[mask])
        pct = (ranks - 1.0) / (n - 1.0)
        out[mask, j] = pct if direction == "benefit" else 1.0 - pct
    return out


def normalize_matrix(matrix, directions, method: str) -> np.ndarray:
    if method == "minmax":
        return normalize_minmax(matrix, directions)
    if method == "percentile":
        return normalize_percentile(matrix, directions)
    raise ValueError(f"unsupported normalisation method: {method}")


# ---------------------------------------------------------------------------
# Weights, scores, ranks
# ---------------------------------------------------------------------------
def renormalize_weights(weights: dict[str, float], criteria: list[str]) -> dict[str, float]:
    """Clip negatives to zero and rescale to sum to 1 across ``criteria``."""
    vals = {}
    for key in criteria:
        try:
            w = float(weights.get(key, 0.0))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"weight for {key} is not numeric") from exc
        if not math.isfinite(w):
            raise ValueError(f"weight for {key} is not finite")
        vals[key] = max(0.0, w)
    total = sum(vals.values())
    if total <= 0:
        raise ValueError("at least one criterion weight must be positive")
    return {k: v / total for k, v in vals.items()}


def validate_weights(weights: dict[str, float], criteria: list[str], tolerance: float = 1e-6) -> dict[str, float]:
    if not criteria:
        raise ValueError("at least one criterion must be active")
    vals: dict[str, float] = {}
    for key in criteria:
        if key not in weights:
            raise ValueError(f"missing weight for active criterion '{key}'")
        try:
            w = float(weights[key])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"weight for {key} is not numeric") from exc
        if not math.isfinite(w) or w < 0:
            raise ValueError(f"weight for {key} must be a finite non-negative number")
        vals[key] = w
    total = sum(vals.values())
    if abs(total - 1.0) > tolerance:
        raise ValueError(f"weights must sum to 1.0 (received {total:.6f})")
    return vals


def weight_vector(weights: dict[str, float], criteria: list[str]) -> np.ndarray:
    return np.array([weights[c] for c in criteria], dtype=float)


def composite_scores(normalized: np.ndarray, weights: np.ndarray) -> np.ndarray:
    z = np.asarray(normalized, dtype=float)
    w = np.asarray(weights, dtype=float)
    if z.ndim != 2:
        raise ValueError("normalized matrix must be 2-D")
    if z.shape[1] != w.size:
        raise ValueError("weight vector length must match criteria columns")
    if np.any(w < 0):
        raise ValueError("weights must be non-negative")
    if abs(float(w.sum()) - 1.0) > 1e-6:
        raise ValueError("weights must sum to 1.0")
    return z @ w


def ranking_from_scores(scores) -> np.ndarray:
    """Competition ranking: 1-based, descending score, ties share the best rank."""
    s = np.asarray(scores, dtype=float)
    if s.ndim != 1:
        raise ValueError("ranking_from_scores expects a 1-D score vector")
    if np.isnan(s).any():
        raise ValueError("cannot rank candidates with missing scores")
    order = np.argsort(-s, kind="mergesort")
    ranks = np.empty(s.size, dtype=int)
    current_rank = 1
    for pos, idx in enumerate(order):
        if pos > 0 and abs(s[idx] - s[order[pos - 1]]) > 1e-12:
            current_rank = pos + 1
        ranks[idx] = current_rank
    return ranks


def pareto_dominance(matrix, directions) -> np.ndarray:
    """Boolean mask of non-dominated candidates (maximising benefit space).

    ``matrix`` must contain RAW criterion values. ``directions`` gives each
    column's optimisation direction and cost columns are inverted internally.
    If the matrix is already normalised (higher is always better), pass all
    directions as ``benefit`` so no second inversion is applied.
    """
    m = np.asarray(matrix, dtype=float)
    if m.ndim != 2:
        raise ValueError("pareto_dominance expects a 2-D matrix")
    if m.shape[1] != len(directions):
        raise ValueError("directions must match matrix columns")
    if np.isnan(m).any():
        raise ValueError("Pareto analysis requires a complete matrix (no NaN)")
    oriented = m.copy()
    for j, d in enumerate(directions):
        if d == "cost":
            oriented[:, j] = -oriented[:, j]
        elif d != "benefit":
            raise ValueError(f"unknown criterion direction: {d}")
    n, m = oriented.shape
    if n == 0:
        return np.zeros(0, dtype=bool)

    # Skyline scan: process points in descending order of the first criterion.
    # Any point that dominates p must have been processed already, and if it was
    # itself dominated then the frontier point that dominates it also dominates p
    # (dominance is transitive). Checking only the current frontier is therefore
    # sufficient and reduces the cost from O(n^2) to roughly O(n * |frontier|).
    order = np.argsort(-oriented[:, 0], kind="stable")
    frontier = np.empty((0, m), dtype=float)
    keep = np.zeros(n, dtype=bool)
    for index in order:
        point = oriented[index]
        if frontier.shape[0]:
            dominates_point = np.all(frontier >= point, axis=1) & np.any(frontier > point, axis=1)
            if np.any(dominates_point):
                continue
            dominated_by_point = np.all(point >= frontier, axis=1) & np.any(point > frontier, axis=1)
            if np.any(dominated_by_point):
                removed = np.flatnonzero(dominated_by_point)
                keep[np.flatnonzero(keep)[removed]] = False
                frontier = np.delete(frontier, removed, axis=0)
        frontier = np.vstack((frontier, point))
        keep[index] = True
    return keep


# ---------------------------------------------------------------------------
# Monte Carlo weight sensitivity
# ---------------------------------------------------------------------------
def sample_dirichlet(alpha: np.ndarray, n: int, rng: np.random.Generator) -> np.ndarray:
    """Draw from Dirichlet(alpha) via normalised Gamma variates.

    If X_i ~ Gamma(alpha_i, 1) independently, then X / sum(X) ~ Dirichlet(alpha).
    This is implemented directly (rather than calling a convenience sampler) so
    the procedure is explicit and auditable.
    """
    a = np.asarray(alpha, dtype=float)
    if a.ndim != 1 or a.size == 0:
        raise ValueError("alpha must be a non-empty vector")
    if np.any(a <= 0):
        raise ValueError("Dirichlet parameters must be strictly positive")
    gamma = rng.standard_gamma(shape=np.broadcast_to(a, (n, a.size)))
    totals = gamma.sum(axis=1, keepdims=True)
    if np.any(totals <= 0):
        raise ValueError("degenerate Dirichlet sample")
    return gamma / totals


def monte_carlo_weights(*args, **kwargs):
    """Delegate to the memory-safe streaming implementation.

    See ``app/services/monte_carlo.py``. The public signature and result schema
    are unchanged; only the histogram storage strategy differs.
    """
    from app.services.monte_carlo import monte_carlo_weights as _implementation

    return _implementation(*args, **kwargs)


# ---------------------------------------------------------------------------
# Sensitivity and comparison analyses
# ---------------------------------------------------------------------------
def weight_sensitivity(
    normalized: np.ndarray,
    criteria: list[str],
    base_weights: dict[str, float],
    steps: int = 11,
    top_k: int = 10,
) -> dict:
    """One-at-a-time sweep of each criterion weight across the simplex.

    ``normalized`` must already be direction-corrected (higher = better).
    """
    z = np.asarray(normalized, dtype=float)
    if np.isnan(z).any():
        raise ValueError("sensitivity analysis requires a complete matrix")
    base = validate_weights(base_weights, criteria)
    base_scores = composite_scores(z, weight_vector(base, criteria))
    base_ranks = ranking_from_scores(base_scores)
    base_top = np.argsort(-base_scores, kind="mergesort")[:top_k]
    sweeps = {}
    for target in criteria:
        others = [c for c in criteria if c != target]
        base_other_total = sum(base[c] for c in others)
        rows = []
        for step in range(steps):
            value = step / (steps - 1)
            weights = {target: value}
            if others:
                remainder = 1.0 - value
                if base_other_total > 0:
                    for c in others:
                        weights[c] = base[c] / base_other_total * remainder
                else:
                    for c in others:
                        weights[c] = remainder / len(others)
            elif abs(value - 1.0) > 1e-12:
                continue
            w = weight_vector(weights, criteria)
            scores = composite_scores(z, w)
            ranks = ranking_from_scores(scores)
            rho = spearman_rank_correlation(base_ranks, ranks)
            top = np.argsort(-scores, kind="mergesort")[:top_k]
            overlap = len(set(base_top.tolist()) & set(top.tolist())) / top_k
            rows.append(
                {
                    "weight": round(value, 6),
                    "spearman_vs_base": None if math.isnan(rho) else round(rho, 6),
                    "top_k_overlap": round(float(overlap), 6),
                    "top_candidate_index": int(top[0]),
                    "rank_shift_max": int(np.abs(ranks - base_ranks).max()),
                }
            )
        sweeps[target] = rows
    return {"criteria": criteria, "base_weights": base, "top_k": top_k, "steps": steps, "sweeps": sweeps}


def normalization_comparison(
    matrix: np.ndarray,
    directions: list[str],
    criteria: list[str],
    weights: dict[str, float],
    top_k: int = 10,
) -> dict:
    m = np.asarray(matrix, dtype=float)
    if np.isnan(m).any():
        raise ValueError("normalisation comparison requires a complete matrix")
    w = weight_vector(validate_weights(weights, criteria), criteria)
    results = {}
    rank_vectors = {}
    for method in ("minmax", "percentile"):
        z = normalize_matrix(m, directions, method)
        scores = composite_scores(z, w)
        ranks = ranking_from_scores(scores)
        rank_vectors[method] = ranks
        results[method] = {
            "ranks": ranks.tolist(),
            "scores": scores.tolist(),
            "top_candidate_index": int(np.argmax(scores)),
        }
    a = rank_vectors["minmax"]
    b = rank_vectors["percentile"]
    shift = np.abs(a - b)
    top_a = set(np.argsort(-np.asarray(results["minmax"]["scores"]), kind="mergesort")[:top_k].tolist())
    top_b = set(np.argsort(-np.asarray(results["percentile"]["scores"]), kind="mergesort")[:top_k].tolist())
    return {
        "criteria": criteria,
        "weights": weights,
        "methods": results,
        "spearman_between_methods": round(spearman_rank_correlation(a, b), 6),
        "kendall_between_methods": round(kendall_tau_b(a, b), 6),
        "max_rank_shift": int(shift.max()),
        "mean_rank_shift": round(float(shift.mean()), 6),
        "top_k_overlap": round(len(top_a & top_b) / top_k, 6),
        "changed_candidates": int(np.count_nonzero(shift)),
    }


def criterion_correlation(matrix: np.ndarray, criteria: list[str]) -> dict:
    m = np.asarray(matrix, dtype=float)
    if m.ndim != 2 or m.shape[1] != len(criteria):
        raise ValueError("matrix columns must match criteria")
    n = len(criteria)
    out = []
    for i in range(n):
        row = []
        for j in range(n):
            pair_ok = ~np.isnan(m[:, i]) & ~np.isnan(m[:, j])
            if i == j or pair_ok.sum() < 3:
                row.append(None if i != j else (1.0 if pair_ok.sum() >= 3 else None))
            else:
                value = spearman_rank_correlation(m[pair_ok, i], m[pair_ok, j])
                row.append(None if math.isnan(value) else round(value, 6))
        out.append({"criterion": criteria[i], "values": row})
    return {"criteria": criteria, "matrix": out}


def dataset_digest(rows: list[dict], fields: tuple[str, ...]) -> str:
    canonical = [
        [row.get(f) if row.get(f) is not None else None for f in fields]
        for row in rows
    ]
    payload = json.dumps(canonical, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
