# Testing report

All results below were produced by running the commands shown. Nothing in this
report is projected or assumed.

## Automated tests

### Backend — `cd backend && python -m pytest -q`

```
232 passed in 73.25s
```

Breakdown:

| File | Tests | Covers |
| --- | --- | --- |
| `test_catalog.py` (new) | 37 | group classification, period, payload validation, rejection reasons, statistics, all catalogue endpoints, CSV export, error codes |
| `test_math_engine.py` | 60+ | normalisation, weights, scores, ranking ties, Pareto, Spearman/Kendall vs SciPy, Dirichlet, Monte Carlo, sensitivity |
| `test_api.py` | — | health, dataset status, ranking, Pareto, Monte Carlo, sensitivity, exports |
| `test_cleaning.py`, `test_horizons.py`, `test_tracker.py`, `test_source_completeness.py` | — | acquisition cleaning, ephemerides, tracker parsing, source completeness |

The new catalogue tests skip the API cases when no catalogue is ingested, so the
suite passes on a fresh checkout and exercises the real data when present.

### Frontend — `cd frontend && npx vitest run`

```
Test Files  2 passed (2)
Tests       20 passed (20)
```

Covers the weight helpers and the tracker parsing/formatting logic.

### Type check and build — `cd frontend && npm run build`

```
tsc -b && vite build
✓ 2829 modules transformed
✓ built in 29.58s
```

One warning: the main chunk is 1.8 MB (490 kB gzip). Not an error.

## Manual API verification (executed)

| Request | Result |
| --- | --- |
| `GET /api/catalog/status` | 200, 43,552 objects, snapshot complete |
| `GET /api/catalog/objects?page_size=50` | 200, 144 ms |
| `GET /api/catalog/objects?group=Aten&page_size=20` | 200, 34 ms, only Aten rows |
| `GET /api/catalog/objects?search=apophis` | 200, exactly 1 result, `(99942) Apophis` |
| `GET /api/catalog/objects?search=99942` | 200, same object by designation |
| `GET /api/catalog/objects?min_diameter=1&sort=diameter_km&order=desc` | 200, 50 ms, descending, no NULLs first |
| `GET /api/catalog/objects?min_inclination=30&max_inclination=60` | 200, 62 ms |
| `GET /api/catalog/objects/99942` | 200, full profile, derived values present |
| `GET /api/catalog/objects/does-not-exist` | 404 with a clear message |
| `GET /api/catalog/objects?min_diameter=5&max_diameter=1` | 422 |
| `GET /api/catalog/objects?sort=nope` | 422 |
| `GET /api/catalog/objects?page_size=5000` | 422 |
| `GET /api/catalog/export.csv?group=Atira` | 200, `text/csv`, 5 provenance comment lines, then the header |
| `GET /catalog` (SPA route) | 200, 33 ms |
| `GET /catalog/99942` (SPA route) | 200 |

## Browser verification (executed)

| Check | Result |
| --- | --- |
| `/catalog` renders with real counts | pass — 43,552 / 24,912 / 15,076 / 3,523 / 41 / 2,557 |
| Histograms draw from snapshot data | pass — a, e, i with "beyond" counts |
| Group filter changes the table | pass — Atira-only rows |
| Pagination controls | pass — page 1 of 872 |
| `/catalog/99942` profile | pass after a fix (see below) |
| Orbit plot | pass — ellipse, Earth circle, apsides, caption |
| Mobile layout (narrow viewport) | pass — cards replace the table, filters usable |

### Defect found and fixed during browser testing

The first version of the detail page returned early while loading, before its
second `useQuery` call. React then saw a different number of hooks on the next
render and unmounted the whole application, leaving a blank page. The API had
returned 200; only the browser check exposed it. Fixed by declaring both queries
before any early return. An `ErrorBoundary` now also keeps the navigation alive
if a page throws.

## Performance measurements (local, SQLite, 43,552 rows, 1 vCPU)

| Operation | Measured |
| --- | --- |
| First page, no filter | 144 ms |
| Group filter | 34 ms |
| Name search | 149 ms |
| SPK-ID search | 156 ms |
| Diameter filter + sort | 50 ms |
| Inclination range + sort | 62 ms |
| Ingest 43,552 rows from file | 4.9 s |
| SPA document | 33–71 ms |

No load test with concurrent users was run. No latency measurement was taken on
the production host; only correctness was checked there (below).

## Production verification (executed 2026-12-10, https://astradecision.onrender.com)

After the commits reached `main`, Render rebuilt and redeployed the service. The
following requests were made against the live host and their responses read:

| Check | Result |
| --- | --- |
| `GET /api/health` | 200 |
| `GET /api/catalog/status` | 200, `has_catalog: true`, 43,552 objects, 0 rejected, reported 43,552 |
| First-boot ingest | completed 10:28:39 UTC, snapshot `a8c52b61…`, no error |
| Group counts on the live host | Apollo 24,912 · Amor 15,076 · Aten 3,523 · Atira 41 · PHA 2,557 |
| `GET /api/catalog/objects/99942` | 200, `(99942) Apophis`, Aten, a 0.9224 AU, e 0.1911, i 3.34°, diameter 0.34 km, mean speed 30.972 km/s |
| `GET /api/catalog/objects?group=Atira&sort=diameter_km&order=desc` | 200, total 41, NULL diameters last |
| `GET /catalog` | 200 |
| Deployed JS bundle | contains the catalogue routes and the `catalog/objects` client calls |

The live counts equal the locally ingested counts, so the production database
holds the same snapshot. The deployed bundle is the one built from `main`.

Not verified on production: latency, the refresh endpoint against a failing JPL
response, and the browser rendering (the production pages were checked by HTTP
status and by the bundle contents, not by a browser session).

## Not tested

- No automated end-to-end suite (Playwright/Cypress). Browser checks were manual
  and are listed above.
- No cross-browser matrix (Chrome only, through the preview browser).
- No accessibility audit with a screen reader or axe. Keyboard reachability was
  not systematically verified.
- No test at 10× the current catalogue size.
- No test of the refresh endpoint against a failing JPL response in production;
  the failure path is covered by unit tests of the validation layer only.
- The Render deployment was not exercised by an automated test suite; it was
  checked with the manual HTTP requests listed above.

## Phase VII update

The current backend suite records **232 passed** (Phase VI audit, re-run
during Phase VII). The 144-test figure earlier in this report is kept as
history. The frontend checks remain 20 unit tests, a clean type check and
a successful production build. Phase VI also loaded all 25 routes, all
100 themes and the audited mobile layouts in a real browser.
