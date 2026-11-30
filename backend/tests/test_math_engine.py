"""Unit tests for the MCDA engine using hand-checkable reference values."""
from __future__ import annotations

import math

import numpy as np
import pytest
from scipy import stats as scipy_stats

from app.services import math_engine as me


class TestNormalization:
    def test_minmax_benefit(self):
        matrix = np.array([[1.0, 10.0], [2.0, 20.0], [4.0, 40.0]])
        z = me.normalize_minmax(matrix, ["benefit", "benefit"])
        assert np.allclose(z[:, 0], [0.0, 1 / 3, 1.0])
        assert np.allclose(z[:, 1], [0.0, 1 / 3, 1.0])

    def test_minmax_cost_inverts(self):
        matrix = np.array([[1.0], [2.0], [4.0]])
        z = me.normalize_minmax(matrix, ["cost"])
        assert np.allclose(z[:, 0], [1.0, 2 / 3, 0.0])

    def test_constant_column_is_neutral(self):
        z = me.normalize_minmax(np.array([[5.0], [5.0]]), ["benefit"])
        assert np.allclose(z[:, 0], [0.5, 0.5])

    def test_missing_stays_missing(self):
        z = me.normalize_minmax(np.array([[1.0], [np.nan], [3.0]]), ["benefit"])
        assert z[0, 0] == 0.0 and z[2, 0] == 1.0
        assert math.isnan(z[1, 0])

    def test_percentile_ranks(self):
        matrix = np.array([[10.0], [20.0], [30.0], [40.0]])
        z = me.normalize_percentile(matrix, ["benefit"])
        assert np.allclose(z[:, 0], [0.0, 1 / 3, 2 / 3, 1.0])
        inverted = me.normalize_percentile(matrix, ["cost"])
        assert np.allclose(inverted[:, 0], [1.0, 2 / 3, 1 / 3, 0.0])

    def test_percentile_ties_share_average_rank(self):
        matrix = np.array([[10.0], [20.0], [20.0], [30.0]])
        z = me.normalize_percentile(matrix, ["benefit"])
        assert z[1, 0] == pytest.approx(0.5) and z[2, 0] == pytest.approx(0.5)
        assert z[0, 0] == 0.0 and z[3, 0] == 1.0

    def test_unknown_direction_rejected(self):
        with pytest.raises(ValueError):
            me.normalize_minmax(np.array([[1.0]]), ["sideways"])


class TestWeightsAndScores:
    def test_valid_weights(self):
        w = me.validate_weights({"a": 0.25, "b": 0.75}, ["a", "b"])
        assert w == {"a": 0.25, "b": 0.75}

    @pytest.mark.parametrize("weights", [
        {"a": -0.1, "b": 1.1},
        {"a": 0.5, "b": 0.4},
        {"a": float("nan"), "b": 0.5},
    ])
    def test_invalid_weights_rejected(self, weights):
        with pytest.raises(ValueError):
            me.validate_weights(weights, ["a", "b"])

    def test_missing_weight_rejected(self):
        with pytest.raises(ValueError):
            me.validate_weights({"a": 1.0}, ["a", "b"])

    def test_renormalize(self):
        w = me.renormalize_weights({"a": 2.0, "b": 2.0}, ["a", "b"])
        assert sum(w.values()) == pytest.approx(1.0)
        assert w["a"] == pytest.approx(0.5)

    def test_composite_score(self):
        z = np.array([[1.0, 0.0], [0.5, 0.5]])
        scores = me.composite_scores(z, np.array([0.75, 0.25]))
        assert scores[0] == pytest.approx(0.75)
        assert scores[1] == pytest.approx(0.5)

    def test_score_requires_normalised_weights(self):
        with pytest.raises(ValueError):
            me.composite_scores(np.array([[1.0]]), np.array([0.5]))

    def test_ranking_with_ties(self):
        ranks = me.ranking_from_scores(np.array([0.9, 0.8, 0.8, 0.1]))
        assert ranks.tolist() == [1, 2, 2, 4]

    def test_ranking_rejects_nan(self):
        with pytest.raises(ValueError):
            me.ranking_from_scores(np.array([0.5, np.nan]))


class TestPareto:
    def test_dominance_with_cost_and_benefit(self):
        # Columns: delta-v (cost), diameter (benefit).
        matrix = np.array([
            [1.0, 10.0],   # A: cheap and large -> dominates B and C
            [2.0, 5.0],    # B: dominated by A
            [1.0, 10.0],   # C: duplicate of A -> non-dominated
            [3.0, 20.0],   # D: larger but more expensive -> non-dominated trade-off
        ])
        front = me.pareto_dominance(matrix, ["cost", "benefit"])
        assert front.tolist() == [True, False, True, True]

    def test_single_candidate_is_frontier(self):
        assert me.pareto_dominance(np.array([[1.0, 2.0]]), ["cost", "benefit"]).tolist() == [True]

    def test_nan_rejected(self):
        with pytest.raises(ValueError):
            me.pareto_dominance(np.array([[1.0], [np.nan]]), ["cost"])


class TestRankCorrelation:
    def test_spearman_known_example(self):
        # d^2 = 14, n = 5 -> rho = 1 - 84/120 = 0.3
        assert me.spearman_rank_correlation([1, 2, 3, 4, 5], [3, 1, 5, 2, 4]) == pytest.approx(0.3)

    def test_spearman_identical_and_reversed(self):
        x = [1, 2, 3, 4, 5]
        assert me.spearman_rank_correlation(x, x) == pytest.approx(1.0)
        assert me.spearman_rank_correlation(x, x[::-1]) == pytest.approx(-1.0)

    def test_spearman_ties_matches_scipy(self):
        x = [1, 2, 2, 3, 5]
        y = [2, 1, 4, 3, 5]
        expected = scipy_stats.spearmanr(x, y).statistic
        assert me.spearman_rank_correlation(x, y) == pytest.approx(expected)

    @pytest.mark.parametrize("seed", [0, 1, 2, 7])
    def test_kendall_matches_scipy(self, seed):
        rng = np.random.default_rng(seed)
        x = rng.normal(size=25)
        y = rng.normal(size=25) + 0.4 * x
        expected = scipy_stats.kendalltau(x, y, variant="b").statistic
        assert me.kendall_tau_b(x, y) == pytest.approx(expected, abs=1e-10)

    def test_kendall_with_ties_matches_scipy(self):
        x = [1, 2, 2, 3, 4, 5, 5]
        y = [2, 1, 3, 3, 4, 4, 6]
        expected = scipy_stats.kendalltau(x, y, variant="b").statistic
        assert me.kendall_tau_b(x, y) == pytest.approx(expected)

    def test_top_k_overlap(self):
        assert me.top_k_overlap([1, 2, 3, 4], [1, 2, 4, 3], 2) == 1.0
        assert me.top_k_overlap([1, 2, 3, 4], [4, 3, 2, 1], 2) == 0.0


class TestMonteCarlo:
    def test_dirichlet_samples_sum_to_one(self):
        rng = np.random.default_rng(42)
        samples = me.sample_dirichlet(np.array([1.0, 1.0, 1.0]), 500, rng)
        assert samples.shape == (500, 3)
        assert np.allclose(samples.sum(axis=1), 1.0)
        assert (samples >= 0).all()

    def test_dirichlet_seed_reproducible(self):
        a = np.array([1.0, 2.0, 3.0])
        first = me.sample_dirichlet(a, 20, np.random.default_rng(123))
        second = me.sample_dirichlet(a, 20, np.random.default_rng(123))
        assert np.array_equal(first, second)

    def test_invalid_alpha_rejected(self):
        with pytest.raises(ValueError):
            me.sample_dirichlet(np.array([1.0, 0.0]), 10, np.random.default_rng(1))

    def _dominant_dataset(self):
        # Candidate 0 is best on both criteria, so it must win every simulation.
        normalized = np.array([
            [1.0, 1.0],
            [0.4, 0.3],
            [0.2, 0.6],
        ])
        meta = [{"id": i, "des": f"T{i}", "des_full": f"Test {i}"} for i in range(3)]
        return normalized, meta

    def test_dominant_candidate_wins_every_simulation(self):
        normalized, meta = self._dominant_dataset()
        result = me.monte_carlo_weights(normalized, meta, ["a", "b"], {"a": 1.0, "b": 1.0},
                                        500, seed=7, top_k=2)
        top = result["candidates"][0]
        assert top["top1_freq"] == 1.0
        assert top["best_rank"] == 1 and top["worst_rank"] == 1
        assert top["rank_std"] == 0.0
        assert result["simulations"] == 500
        assert sum(c["top1_count"] for c in result["candidates"]) == 500

    def test_monte_carlo_reproducible(self):
        normalized, meta = self._dominant_dataset()
        a = me.monte_carlo_weights(normalized, meta, ["a", "b"], {"a": 1.0, "b": 1.0}, 300, seed=99)
        b = me.monte_carlo_weights(normalized, meta, ["a", "b"], {"a": 1.0, "b": 1.0}, 300, seed=99)
        assert [c["mean_rank"] for c in a["candidates"]] == [c["mean_rank"] for c in b["candidates"]]
        assert a["stability"] == b["stability"]

    def test_monte_carlo_requires_complete_matrix(self):
        normalized, meta = self._dominant_dataset()
        normalized[1, 0] = np.nan
        with pytest.raises(ValueError):
            me.monte_carlo_weights(normalized, meta, ["a", "b"], {"a": 1.0, "b": 1.0}, 10, seed=1)

    def test_large_population_keeps_moments_and_limits_histograms(self):
        rng = np.random.default_rng(3)
        n = 300
        normalized = rng.random((n, 3))
        meta = [{"id": i, "des": f"T{i}", "des_full": f"Test {i}"} for i in range(n)]
        result = me.monte_carlo_weights(normalized, meta, ["a", "b", "c"],
                                        {"a": 1.0, "b": 1.0, "c": 1.0}, 200, seed=5, top_k=5)
        assert 0 < result["rank_histogram_candidates"] <= 100
        exact = [c for c in result["candidates"] if c["median_rank_exact"]]
        assert 0 < len(exact) <= 100
        assert all(c["median_rank"] is None for c in result["candidates"] if not c["median_rank_exact"])
        for candidate in result["candidates"]:
            assert 1 <= candidate["best_rank"] <= candidate["mean_rank"] <= candidate["worst_rank"] <= n
        assert sum(c["top1_count"] for c in result["candidates"]) == 200


class TestSensitivityComparison:
    def test_normalization_comparison_detects_agreement(self):
        matrix = np.array([[1.0, 1.0], [2.0, 40.0], [3.0, 45.0], [4.0, 90.0], [10.0, 100.0]])
        result = me.normalization_comparison(matrix, ["cost", "benefit"],
                                             ["a", "b"], {"a": 0.7, "b": 0.3}, top_k=2)
        # Reference ranks computed by hand from the two normalisations:
        # min-max  -> [3, 1, 4, 2, 5]
        # percentile -> [1, 2, 3, 4, 5]
        assert result["methods"]["minmax"]["ranks"] == [3, 1, 4, 2, 5]
        assert result["methods"]["percentile"]["ranks"] == [1, 2, 3, 4, 5]
        assert result["spearman_between_methods"] == pytest.approx(0.5)
        assert result["kendall_between_methods"] == pytest.approx(0.4)
        assert result["top_k_overlap"] == 0.5
        assert result["max_rank_shift"] == 2

    def test_weight_sweep_endpoints(self):
        # Already direction-corrected: higher is better in both columns.
        normalized = np.array([[1.0, 0.0], [0.667, 0.333], [0.333, 0.667], [0.0, 1.0]])
        result = me.weight_sensitivity(normalized, ["a", "b"], {"a": 0.5, "b": 0.5}, steps=5, top_k=2)
        sweep = result["sweeps"]["a"]
        assert sweep[0]["weight"] == 0.0
        assert sweep[-1]["weight"] == 1.0
        # With all weight on criterion a, the best value in that column leads.
        assert sweep[-1]["top_candidate_index"] == 0

    def test_criterion_correlation_matrix(self):
        matrix = np.array([[1.0, 2.0], [2.0, 4.0], [3.0, 6.0]])
        result = me.criterion_correlation(matrix, ["a", "b"])
        assert result["matrix"][0]["values"][1] == pytest.approx(1.0)
        assert result["matrix"][0]["values"][0] == 1.0
