"""Memory-safe Monte Carlo weight sensitivity for large candidate populations.

The straightforward implementation stores a candidate x rank histogram of size
N^2. At N ~ 7,000 that is hundreds of megabytes. This implementation:

1. runs a first streaming pass computing rank/score moments, Top-k counts and
   observed best/worst ranks for every candidate;
2. selects the candidates whose full rank distributions are actually displayed
   (top 50 by mean rank plus top 50 by Top-1 frequency);
3. replays the exact same seeded simulation stream and accumulates rank
   histograms only for that subset, from which exact medians are derived.

The second pass uses a fresh generator with the same seed, so it reproduces the
identical weight samples. Memory stays O(N * 100) instead of O(N^2).
"""
from __future__ import annotations

import math

import numpy as np

MODEL_VERSION = "mcda-1.0.0"
MAX_HISTOGRAM_CANDIDATES = 100
# Keep each (simulations x candidates) working set small enough for a 512 MB
# instance: scores, sort order and ranks are all live at once.
MAX_CHUNK_ELEMENTS = 1_500_000


def sample_dirichlet(alpha: np.ndarray, n: int, rng: np.random.Generator) -> np.ndarray:
    """Dirichlet sample via independent Gamma variates, normalised to the simplex."""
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


def _chunk_size(n: int, requested: int) -> int:
    """Keep each (sims x candidates) working set under the element budget."""
    return max(1, min(int(requested), max(1, MAX_CHUNK_ELEMENTS // max(1, n))))


def monte_carlo_weights(
    normalized: np.ndarray,
    candidate_meta: list[dict],
    criteria: list[str],
    alpha: dict[str, float],
    n_simulations: int = 10000,
    seed: int = 20261129,
    top_k: int = 10,
    chunk_size: int = 2000,
) -> dict:
    z = np.asarray(normalized, dtype=float)
    n, m = z.shape
    if m != len(criteria):
        raise ValueError("criteria length must match normalized matrix columns")
    if n < 2:
        raise ValueError("Monte Carlo analysis requires at least two candidates")
    if n_simulations < 1:
        raise ValueError("number of simulations must be positive")
    if np.isnan(z).any():
        raise ValueError("Monte Carlo analysis requires a complete matrix (no NaN)")
    a = np.array([float(alpha.get(c, 1.0)) for c in criteria], dtype=float)
    if np.any(a <= 0):
        raise ValueError("Dirichlet parameters must be strictly positive")

    k = max(1, min(int(top_k), n))
    chunk = _chunk_size(n, chunk_size)
    tracked_k = sorted({1, 3, 5, k})

    rng = np.random.default_rng(int(seed))
    top_counts = {kk: np.zeros(n, dtype=np.int64) for kk in tracked_k}
    winners = np.zeros(n, dtype=np.int64)
    rank_sum = np.zeros(n)
    rank_sq = np.zeros(n)
    score_sum = np.zeros(n)
    score_sq = np.zeros(n)
    score_min = np.full(n, np.inf)
    score_max = np.full(n, -np.inf)
    weight_sum = np.zeros(m)
    weight_sq = np.zeros(m)
    weight_min = np.full(m, np.inf)
    weight_max = np.full(m, -np.inf)
    best_rank = np.full(n, n + 1, dtype=np.int64)
    worst_rank = np.zeros(n, dtype=np.int64)

    done = 0
    while done < n_simulations:
        batch = min(chunk, n_simulations - done)
        w = sample_dirichlet(a, batch, rng)
        scores = w @ z.T
        order = np.argsort(-scores, axis=1, kind="stable")
        ranks = np.empty_like(order)
        ranks[np.arange(batch)[:, None], order] = np.arange(1, n + 1)[None, :]

        winners += np.bincount(order[:, 0], minlength=n)
        for kk in tracked_k:
            counts = np.bincount(order[:, :kk].ravel(), minlength=n)
            top_counts[kk] += counts

        rank_sum += ranks.sum(axis=0)
        # Integer square avoids a second float copy of the full rank matrix.
        rank_sq += (ranks * ranks).sum(axis=0).astype(float)
        score_sum += scores.sum(axis=0)
        score_sq += (scores ** 2).sum(axis=0)
        score_min = np.minimum(score_min, scores.min(axis=0))
        score_max = np.maximum(score_max, scores.max(axis=0))
        best_rank = np.minimum(best_rank, ranks.min(axis=0))
        worst_rank = np.maximum(worst_rank, ranks.max(axis=0))
        weight_sum += w.sum(axis=0)
        weight_sq += (w ** 2).sum(axis=0)
        weight_min = np.minimum(weight_min, w.min(axis=0))
        weight_max = np.maximum(weight_max, w.max(axis=0))
        done += batch

    mean_rank = rank_sum / n_simulations
    rank_std = np.sqrt(np.maximum(rank_sq / n_simulations - mean_rank ** 2, 0.0))
    mean_score = score_sum / n_simulations
    score_std = np.sqrt(np.maximum(score_sq / n_simulations - mean_score ** 2, 0.0))

    # Candidates whose full rank distributions are reported.
    by_mean = np.argsort(mean_rank, kind="mergesort")[: min(50, n)]
    by_wins = np.argsort(-winners, kind="mergesort")[: min(50, n)]
    tracked = np.unique(np.concatenate([by_mean, by_wins]))[:MAX_HISTOGRAM_CANDIDATES]

    # Second pass: identical seed, accumulate histograms for tracked candidates only.
    hist = np.zeros((tracked.size, n), dtype=np.int32)
    rng = np.random.default_rng(int(seed))
    done = 0
    while done < n_simulations:
        batch = min(chunk, n_simulations - done)
        w = sample_dirichlet(a, batch, rng)
        scores = w @ z.T
        order = np.argsort(-scores, axis=1, kind="stable")
        ranks = np.empty_like(order)
        ranks[np.arange(batch)[:, None], order] = np.arange(1, n + 1)[None, :]
        sub = ranks[:, tracked]
        for j in range(tracked.size):
            hist[j] += np.bincount(sub[:, j] - 1, minlength=n)
        done += batch

    median_rank = np.full(n, np.nan)
    for j, candidate_index in enumerate(tracked):
        cumulative = np.cumsum(hist[j])
        median_rank[candidate_index] = int(np.searchsorted(cumulative, n_simulations / 2.0, side="left")) + 1

    candidates = []
    for i in range(n):
        median = median_rank[i]
        candidates.append(
            {
                **candidate_meta[i],
                "top1_count": int(winners[i]),
                "top1_freq": float(winners[i] / n_simulations),
                "top3_freq": float(top_counts[3][i] / n_simulations),
                "top5_freq": float(top_counts[5][i] / n_simulations),
                f"top{k}_freq": float(top_counts[k][i] / n_simulations),
                "top_k": k,
                "mean_rank": float(mean_rank[i]),
                "median_rank": None if math.isnan(median) else float(median),
                "median_rank_exact": not math.isnan(median),
                "rank_std": float(rank_std[i]),
                "best_rank": int(best_rank[i]),
                "worst_rank": int(worst_rank[i]),
                "mean_score": float(mean_score[i]),
                "score_std": float(score_std[i]),
                "score_min": float(score_min[i]),
                "score_max": float(score_max[i]),
            }
        )

    order_by_mean = np.argsort(mean_rank, kind="mergesort")
    distribution_limit = min(20, n)
    rank_distribution = []
    for i in order_by_mean[:distribution_limit]:
        position = np.where(tracked == i)[0]
        counts = hist[position[0]] if position.size else np.zeros(n, dtype=np.int32)
        distribution = [int(counts[r]) for r in range(min(n, 20))]
        beyond = int(counts[min(n, 20):].sum()) if n > 20 else 0
        rank_distribution.append(
            {
                "id": candidate_meta[i].get("id"),
                "des": candidate_meta[i].get("des"),
                "des_full": candidate_meta[i].get("des_full"),
                "counts_first_20": distribution,
                "count_beyond_20": beyond,
            }
        )

    p = winners / n_simulations
    p = p[p > 0]
    entropy = float(-(p * np.log(p)).sum()) if p.size else 0.0
    max_entropy = math.log(n) if n > 1 else 1.0

    stability = {
        "top1_entropy_nats": entropy,
        "top1_entropy_normalised": float(entropy / max_entropy) if max_entropy > 0 else 0.0,
        "distinct_winners": int(np.count_nonzero(winners)),
        "leader_top1_freq": float(winners.max() / n_simulations),
        "mean_rank_std": float(rank_std.mean()),
        "max_rank_std": float(rank_std.max()),
        "top_k": k,
    }

    weights_summary = {
        criteria[j]: {
            "mean": float(weight_sum[j] / n_simulations),
            "std": float(math.sqrt(max(weight_sq[j] / n_simulations - (weight_sum[j] / n_simulations) ** 2, 0.0))),
            "min": float(weight_min[j]),
            "max": float(weight_max[j]),
            "alpha": float(a[j]),
        }
        for j in range(m)
    }

    return {
        "model_version": MODEL_VERSION,
        "simulations": int(n_simulations),
        "seed": int(seed),
        "alpha": {c: float(a[j]) for j, c in enumerate(criteria)},
        "criteria": criteria,
        "candidate_count": n,
        "weights_summary": weights_summary,
        "stability": stability,
        "candidates": candidates,
        "rank_distribution": rank_distribution,
        "scenario_winners": sorted(
            [
                {"id": candidate_meta[i].get("id"), "des": candidate_meta[i].get("des"),
                 "des_full": candidate_meta[i].get("des_full"), "count": int(winners[i]),
                 "frequency": float(winners[i] / n_simulations)}
                for i in np.argsort(-winners)[: min(15, n)]
                if winners[i] > 0
            ],
            key=lambda r: -r["count"],
        ),
        "reproducibility": {
            "seed": int(seed),
            "simulations": int(n_simulations),
            "alpha": {c: float(a[j]) for j, c in enumerate(criteria)},
            "sampler": "numpy default_rng(seed).standard_gamma -> normalised (Dirichlet)",
            "normalisation": "as configured in analysis run",
            "histogram_policy": (
                "Full rank distributions are retained for the top 50 candidates by mean rank and the "
                "top 50 by Top-1 frequency; other candidates report exact rank moments only."
            ),
        },
        "rank_histogram_candidates": int(tracked.size),
    }
