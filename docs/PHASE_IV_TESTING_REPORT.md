# Phase IV Testing Report

All tests were executed in this workspace on 10 December 2026 against the local
database (43,552-object SBDB catalogue; 7,234-record NHATS snapshot; 7,228
ranked). The website was also exercised in a browser.

## Automated tests

```
cd backend && ../.venv_research/bin/python -m pytest -q
201 passed, 1 warning in 65 s
```

New file: `backend/tests/test_computation_engine.py` — 39 tests.

Frontend: `npx tsc --noEmit` exit 0; `npm run build` succeeded (16.2 s, only the
existing >500 kB chunk warning).

## Acceptance tests

### Test A — Individual asteroid

| Step | Result |
|---|---|
| Search for an asteroid | `GET /api/compute/asteroid/433` returned the Eros profile |
| Open its profile | Research studio rendered identity, five sections and status badges |
| Retrieve source properties | 18 published fields listed with units and status |
| Calculate derived properties | q = 1.1330118 AU, Q = 1.7829882 AU, T = 643.0351 d, n = 0.559845 °/d, ε = -1.01479e-4 AU²/d², group = Amor |
| Inspect formulas and units | Each row shows its equation and unit; registry has 9 documented calculations |
| Inspect provenance | `stored: {created: 49, reused: 0}` first call; second call `{created: 0, reused: 49}` |
| Verify displayed vs engine | API value equals `calculations.kepler_period_days(1.458)` to 1e-9 (test) |

### Test B — Multiple asteroids

| Step | Result |
|---|---|
| Select multiple asteroids | Batch input `433, 1943, 2010 JK1` |
| Run batch calculations | `POST /api/compute/batch` returned 2 catalogue rows plus the NHATS-only object with its analysis status |
| Compare properties | Table shows a, e, i, q, Q, period, group, diameter |
| Export results | CSV download produced by the browser; API `?format=csv` returns `text/csv` |
| Verify export vs website | Rows are the same API payload (test asserts CSV contains the same columns and values) |

### Test C — Research experiment

| Step | Result |
|---|---|
| Select a frozen dataset | NHATS snapshot `e2863279-…` (7,234 records) |
| Execute an experiment | E2 (sensitivity), E3 (Monte Carlo), E4 (Pareto), E6 (alternative methods) computed; E1 served frozen; E5 reported unavailable |
| Generate numerical results | Snapshot bundle: population 7,228 ranked, 68 Pareto, distributions, correlations, ranking, Monte Carlo, sensitivity |
| Generate tables and figures | 8 tables in the manuscript; 3 SVG figures served from the snapshot |
| Save the snapshot | checksum `a9f8ca91bacc…` for equal weights, min–max, 500 simulations, seed 20261129 |
| Reopen the snapshot | `GET /api/research/snapshots/{uid}` returned the stored outputs |
| Reproduce the results | `identical: true`; the same checksum was produced by an independent run and by the UI |

### Test D — Research paper generation

| Step | Result |
|---|---|
| Select a verified snapshot | Snapshot above |
| Generate the manuscript | 13 sections, 35 documented claims, 8 tables, 3 figures |
| Inspect numerical statements | `verified: true`, `mismatches: []` |
| Inspect equations | Eq. 1–7 from the registry |
| Inspect tables and figures | Tables rendered in Markdown/DOCX/PDF; SVGs loaded from the snapshot endpoint |
| Compare manuscript vs website | Same values: 7,228 ranked, 68 Pareto, leader 2021 GB at 0.5603 |
| Export the manuscript | MD 13.4 kB, JSON, DOCX 8,144 B (valid OOXML), PDF 34,665 B / 5 pages, CSV claim table |
| Verify exported values equal snapshot | JSON export contains the claim map and `snapshot_checksum`; verification passes |

### Test E — Changed data

| Step | Result |
|---|---|
| Update an asteroid's source data | A perihelion value was changed from 1.1330118 to 1.2 in a profile copy |
| Identify affected calculations | Only the changed calculation's digest changed; 25 records reused |
| Recalculate | New record written |
| Preserve historical records | Old record kept with `is_current: false` and `superseded_by` set; value 1.1330118 remains readable |
| Identify affected snapshots | `GET /api/research/impact?dataset_uid=…` lists calculations, snapshots and manuscripts |
| Prevent silent paper changes | Regenerating creates manuscript v2 and marks v1 stale; approval refuses claims that no longer match (409) |

### Test F — Missing information

| Step | Result |
|---|---|
| Select an asteroid with incomplete data | 2010 JK1 (no diameter or albedo in the catalogue), and catalogue objects with no NHATS record |
| Run the pipeline | Physical section reports `Not calculable` with the reason "albedo is unavailable…"; accessibility reports `Not calculable` for catalogue-only objects |
| Unavailable properties identified | Reliability section lists missing inputs and calculations without inputs |
| No fabricated values | `value: null` with status; no zero or mean substitution |
| Manuscript reports the limitation | Catalogue manuscript states "no decision ranking, Pareto frontier or Monte Carlo analysis is reported here" and writes "unavailable" for the absent values (21 claims verified) |

## Browser verification

The Research studio page was opened in a cloud browser against the running API:

- computed 433 Eros (26 quantities) and displayed the section statuses;
- switched to Research snapshots, created a snapshot from the UI and saw the
  checksum `a9f8ca91ba…`, identical to the independent script run;
- opened the snapshot, generated the manuscript, and saw
  "Claim–evidence check passed: 35 numerical statements match the snapshot";
- the three figures rendered from snapshot endpoints.

Console errors during the session were HTTP 429 responses from a third-party
NASA feed (rate limit), not from the computation or research endpoints.

## Performance (measured)

| Operation | Time |
|---|---|
| Profile for one catalogue object, including full-population analysis | ~0.9 s |
| Profile for one catalogue object without analysis | < 0.1 s |
| Batch of 3 objects | ~2 s |
| Snapshot bundle, 7,228 candidates, 500 Monte Carlo simulations | 3.6 s |
| Snapshot bundle, 2,000 simulations | ~5 s |
| Manuscript generation from a stored bundle | < 0.05 s |
| DOCX export | < 0.05 s |
| PDF export (5 pages) | < 0.1 s |

## Limits of this report

- Everything above ran locally with a populated SQLite database. Production
  (Render free instance) still uses an ephemeral filesystem; the database is
  wiped on restart, so the catalogue and NHATS population must be re-ingested.
  That deployment limitation predates Phase IV and is unchanged.
- No independent astrodynamics package was used; the two-body formulas are
  checked against published values and exact analytic identities only.
- The PDF is a plain text layout, not typeset mathematics. DOCX and PDF do not
  embed the SVG figures; they reference the figure files.
- Monte Carlo frequencies describe preference sensitivity, not physical
  probability. No claim of mission feasibility is made.
