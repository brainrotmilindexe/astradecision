# Regression tests

The suite protects the parts that must not drift: the frozen research population, the
scoring mathematics, the separation of the two data domains, and the Phase III
surfaces.

## Running

```bash
cd backend && python -m pytest -q        # 162 tests
cd frontend && npx vitest run            # 20 tests
cd frontend && npm run build             # type check + production build
```

Latest results: **162 passed** (13.8 s), **20 passed**, build ok.

## What each file protects

| File | Protects |
| --- | --- |
| `test_math_engine.py` | Normalisation, weights, scores, ranking ties, Pareto, Spearman/Kendall vs SciPy, Dirichlet, Monte Carlo, sensitivity |
| `test_api.py` | Health, dataset status, ranking, Pareto, Monte Carlo, sensitivity, exports |
| `test_catalog.py` | Group classification, period, payload validation, rejection reasons, catalogue endpoints, CSV export |
| `test_explore_scenarios.py` | Catalogue analytics, similarity ordering, scenario validation and execution, report contents |
| `test_cleaning.py` | Acquisition cleaning and exclusion rules |
| `test_horizons.py` | Ephemeris parsing and failure handling |
| `test_tracker.py` | Close-approach normalisation, partial-coverage reporting |
| `test_source_completeness.py` | Source completeness accounting |

## Regression cases worth naming

**Dataset separation.** The catalogue tests use `/api/catalog/*` only; the research
tests use `/api/analysis/*` and `/api/asteroids`. No test mixes them, and the catalogue
payload exposes `domains.merged = false`.

**Missing values.** `test_missing_optional_values_stay_null` and
`test_missing_diameter_is_excluded_not_zero` assert that an absent value stays NULL and
is excluded from a plot, instead of becoming zero.

**Weight constraints.** `test_weights_must_sum_to_one` and
`test_weights_must_match_criteria` assert HTTP 422. `test_empty_weights_become_equal_weights`
asserts the documented default.

**Explanation arithmetic.** The scenario test asserts, for every criterion,
`normalized × weight == contribution` within `1e-5`, so the displayed table must match
the scoring equation.

**Report truthfulness.** `test_markdown_report_matches_the_run` asserts that the report
contains the run UID, the weight actually used, the top designation and the limitation
text. A report that silently used different inputs would fail.

## Adding a test

1. Put the test beside the module it protects.
2. Use the shared `client` fixture; it builds a fresh database.
3. Skip data-dependent cases with `pytest.skip` when the snapshot or catalogue is
   absent, so a fresh checkout still passes.
4. Assert a scientific property (a bound, a sum, an ordering), not a magic number that
   will change with new data.
