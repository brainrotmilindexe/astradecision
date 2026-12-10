# Performance report (Phase III)

All numbers below were measured on the local instance: SQLite, 43,552 catalogue rows,
7,228 ranked candidates, 1 vCPU. Client timings use curl total time, three runs each,
after the first warm request. No number here is estimated.

## Catalogue analytics

| Endpoint | Before optimisation | After optimisation |
| --- | --- | --- |
| `/api/explore/population` | 1.77 - 2.08 s | 0.23 - 0.31 s |
| `/api/explore/similar/{spkid}` | 2.41 - 2.79 s | 0.31 - 0.37 s |
| `/api/explore/scatter` (a vs e) | 0.61 - 0.84 s | 0.29 - 0.32 s |
| `/api/explore/scatter` (diameter vs H) | 0.18 - 0.24 s | unchanged |
| `/api/catalog/objects` page of 50 | 0.20 - 0.24 s | unchanged |
| `/api/catalog/objects/99942` | 0.005 - 0.014 s | unchanged |

## What was changed and why

1. **Population statistics read every column in one query.** The first version issued a
   separate SELECT per variable plus one COUNT per orbital group: twelve scans of a
   43k-row table. One pass with a column projection, then statistics in NumPy, removes
   eleven scans.
2. **Similarity loads columns, not entities.** The first version materialised 43k
   full SQLAlchemy ORM objects to build four arrays. A column projection returns tuples
   directly and avoids per-row identity-map work.
3. **Scatter correlation was already single-pass**, so its gain came only from the
   shared query shape.

## Decision engine and reports

| Operation | Measured |
| --- | --- |
| Scenario run: 7,228 candidates, minmax, 3 criteria | 0.90 s |
| Report generation, Markdown | under 0.05 s after the run |
| Report generation, JSON | under 0.05 s |

The scenario run reuses the existing ranking engine; no numbers are cached or
pre-computed. 7,228 candidates are ranked and 68 Pareto-efficient candidates are
identified in that time.

## Frontend

| Measure | Value |
| --- | --- |
| Type check plus build | 17.6 s |
| Main bundle | 1.84 MB (500 kB gzip) |
| Scatter points drawn | up to 4,000 out of 43,552, systematically sampled |
| Orbit curves drawn | at most 6, 320 segments each |

The scatter renders a subset on purpose: 43,552 circles in one SVG would stall the
browser. The sample is deterministic (every k-th record) and the page states it.

## Tests

| Suite | Result | Duration |
| --- | --- | --- |
| Backend pytest | 162 passed | 13.8 s |
| Frontend vitest | 20 passed | about 2 s |

## Not measured

- No load test with concurrent clients.
- No latency measurement on the Render host; only correctness was verified there.
- No profiling of the Monte Carlo endpoint in this phase (unchanged from Phase II).
