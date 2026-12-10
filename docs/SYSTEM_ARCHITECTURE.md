# System architecture

## Audit of the existing application (before this change)

ASTRADECISION was already a working application, not a mock-up. The audit found:

| Area | State found | Action taken |
| --- | --- | --- |
| Backend | FastAPI, 8 routers, SQLAlchemy, SQLite or PostgreSQL | Extended, not replaced |
| Frontend | React 18 + Vite + TypeScript + Tailwind, 12 pages, react-query, recharts, three.js | Extended |
| Mission-target data | NHATS acquisition, snapshot provenance, checksums, exclusion log | Untouched |
| Scoring | Min-max/percentile normalisation, weighted sum, Pareto, Monte Carlo, sensitivity | Untouched |
| Research pages | Frozen experimental evidence, methodology, data audit | Untouched |
| NEO tracker | Live close approaches from NeoWs with caching and partial-failure reporting | Untouched |
| Broad NEO catalogue | **Absent** — the only asteroid list held NHATS mission candidates | Built (this work) |
| Orbital elements | Present in SBDB payloads but not modelled or displayed | Built |
| Orbit visualisation | Absent | Built |
| Catalogue search | Absent for the broad population | Built |
| Error containment | A render error blanked the whole app | Error boundary added |
| Tests | 107 backend, 20 frontend | 144 backend, 20 frontend (37 new) |

Nothing functioning was deleted or rewritten. The NHATS research population, its
scoring engine and its frozen evidence are byte-identical.

## Two data domains, two data models

```
                    NASA/JPL
                       |
        +--------------+--------------+
        |                             |
   NHATS summary                 SBDB query API
   (delta-v envelope)            (all near-Earth objects)
        |                             |
  Snapshot + Asteroid          CatalogSnapshot + NeoObject
  7,236 eligible candidates     43,552 catalogue objects (2026-12-10)
        |                             |
  /api/analysis/*               /api/catalog/*
  /api/asteroids                /api/catalog/objects
  Mission ranking, Pareto,      Search, filter, orbit profile,
  Monte Carlo, comparison       orbital-element visualisation
```

The two domains share no rows and no tables. They are joined on nothing. A
researcher can therefore never mistake a catalogue object for a scored mission
target. `docs/DATA_ARCHITECTURE.md` documents the separation rules.

## Backend layout

```
backend/app/
  main.py                 FastAPI app, lifespan, SPA fallback
  api/
    routes_catalog.py     NEW  near-Earth object catalogue
    routes_candidates.py       NHATS candidate detail (unchanged)
    routes_analysis.py         ranking, Pareto, Monte Carlo, sensitivity
    routes_data.py             dataset status, audit, methodology
    routes_tracker.py          live close approaches
    routes_pipeline.py         acquisition jobs
    routes_exports.py          CSV/JSON/LaTeX exports
    routes_profiles.py         saved weight profiles
  services/
    neo_catalog.py        NEW  retrieval, validation, storage, queries
    math_engine.py             MCDA engine (unchanged)
    monte_carlo.py             streaming Monte Carlo (unchanged)
    acquisition.py             NHATS + SBDB mission acquisition (unchanged)
    analysis.py                dataset assembly and ranking (unchanged)
    ...
  models/catalog.py       NEW  CatalogSnapshot, NeoObject (separate from entities.py)
```

## Frontend layout

```
frontend/src/
  pages/Catalog.tsx       NEW  catalogue dashboard + explorer
  pages/CatalogObject.tsx NEW  per-object scientific profile
  components/OrbitPlot.tsx NEW SVG orbit drawing from elements
  components/ErrorBoundary.tsx NEW keeps the shell alive on a page error
  lib/catalog.ts          NEW typed client for /api/catalog
  App.tsx                      routes /catalog and /catalog/:id added
  components/Shell.tsx         navigation group "Near-Earth objects" added
```

## Request path

1. The React app calls `/api/catalog/objects` with filter, sort and page
   parameters.
2. FastAPI validates every parameter (ranges, enumerations, cross-field bounds).
3. SQLAlchemy builds one indexed query; the total count and one page of 50 rows
   are read. The 43,552-row population is never sent to the browser in full.
4. The browser renders one page and requests the next page on demand.

## Measured behaviour (local, SQLite, 43,552 rows, 1 vCPU)

| Query | Latency |
| --- | --- |
| First page, no filter | 144 ms |
| Group filter (Aten) | 34 ms |
| Name search (`apophis`) | 149 ms |
| SPK-ID search (`99942`) | 156 ms |
| Diameter filter + sort | 50 ms |
| Inclination range + sort | 62 ms |
| Ingest 43,552 rows (file) | 4.9 s |
| SPA document | 33–71 ms |

Latency is dominated by the `COUNT(*)` of the filtered set and the OR-based
search clause. Indexes exist on `(catalog_id, orbit_group)`,
`(catalog_id, a_au)`, `(catalog_id, diameter_km)` and `(catalog_id, pdes)`.

## Known architectural limits

- One SQLite writer. Ingestion holds the write lock for a few seconds; reads
  continue under WAL.
- The catalogue is stored per snapshot; only the newest complete snapshot is
  queried. Older snapshots remain for rollback and are never deleted
  automatically.
- The frontend bundle is one 1.8 MB chunk (490 kB gzip), mostly three.js for the
  encounter scene. Code splitting is not yet applied.
