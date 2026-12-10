# Decision engine

The scoring engine is unchanged in its mathematics from Phase II. Phase III adds
saved scenarios, per-candidate explanation and report generation on top of it.

## Scoring

```
z_ij = normalise(x_ij)          cost criteria inverted, so higher is better
S_i  = Σ_j w_j · z_ij           w_j ≥ 0, Σ w_j = 1
```

Normalisation methods: `minmax` (linear within the population) and `percentile`
(rank-based, average ranks for ties).

* `app/services/math_engine.py` — normalisation, scores, ranking, Pareto, correlations,
  sensitivity.
* `app/services/analysis.py` — dataset assembly, filters, exclusions, persistence.
* `app/services/monte_carlo.py` — streaming Monte Carlo over weight samples.

Missing values are never imputed. A candidate missing an active criterion is excluded
from that run and the exclusion is reported.

## Criteria

| Key | Direction | Unit | Source |
| --- | --- | --- | --- |
| `delta_v` | cost | km/s | NHATS minimum delta-v opportunity |
| `duration` | cost | days | duration of that same opportunity |
| `diameter` | benefit | km | SBDB published or documented estimate |
| `occ` | cost | code 0–9 | orbit condition code (exploratory) |

The catalogue domain has none of these values and is never scored.

## Explainability

`_breakdown()` in `analysis.py` returns, for every active criterion: the raw value, the
normalised value, the weight, the weighted contribution and the source. The scenario
workspace renders that table for any ranked candidate, so a score can be reconstructed
term by term.

## Pareto

A candidate dominates another when it is at least as good on every active criterion and
strictly better on at least one. The frontier is computed in direction-corrected space
and is independent of the weights. The interface states that Pareto efficiency is not
mission feasibility and not universal superiority.

## Monte Carlo

Weights are drawn from a Dirichlet distribution implemented as normalised Gamma
variates with a recorded seed. The result reports Top-1/Top-3/Top-5 frequencies, mean
and median rank, rank standard deviation and a stability summary. Frequencies describe
preference uncertainty, not physical probability.

## Validation

Covered by `backend/tests/test_math_engine.py` (hand-computed cases plus SciPy
comparisons) and, for the Phase III surfaces, by
`backend/tests/test_explore_scenarios.py`.
