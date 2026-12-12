# API documentation

Base path: `/api`. Interactive schema: `/docs` (OpenAPI 3.1).

## Catalogue endpoints (new)

### `GET /api/catalog/status`

Returns the active catalogue snapshot, its statistics and any running refresh.

```json
{
  "has_catalog": true,
  "catalog": {
    "uid": "82521f02-…", "status": "complete",
    "created_at": "2026-12-10T09:41:39", "completed_at": "2026-12-10T09:41:43",
    "source": "NASA/JPL SBDB (Small-Body DataBase) Query API", "source_version": "1.0",
    "endpoint": "https://ssd-api.jpl.nasa.gov/sbdb_query.api",
    "query_fields": ["spkid", "pdes", "…"], "query_params": {"sb-group": "neo"},
    "reported_count": 43552, "object_count": 43552,
    "rejected_count": 0, "duplicate_count": 0,
    "checksum": "eeb9da9b…", "raw_path": "data/catalog/sbdb_neo_20261210T093400Z.json",
    "error": null
  },
  "statistics": { "by_group": {"Apollo": 24912, "Amor": 15076, "Aten": 3523, "Atira": 41},
                  "pha_count": 2557, "diameter_coverage": 0.029, "…": "…" },
  "snapshots": 2,
  "refresh": {"running": false, "started_at": null, "finished_at": null, "error": null, "uid": null},
  "domains": {"catalogue": "…", "research": "…", "merged": false}
}
```

### `GET /api/catalog/objects`

Server-side filter, sort and pagination over the catalogue.

| Parameter | Type | Default | Notes |
| --- | --- | --- | --- |
| `search` | string ≤ 80 | — | matches designation, name, full name, or exact SPK-ID |
| `group` | `all` \| `Apollo` \| `Amor` \| `Aten` \| `Atira` | `all` | derived group |
| `min_diameter`, `max_diameter` | float ≥ 0 | — | km; `min > max` returns 422 |
| `min_h`, `max_h` | float | — | absolute magnitude |
| `min_inclination`, `max_inclination` | float 0–180 | — | degrees |
| `min_eccentricity`, `max_eccentricity` | float 0–1 | — | dimensionless |
| `min_a`, `max_a` | float ≥ 0 | — | AU |
| `pha_only` | bool | false | JPL PHA flag |
| `has_diameter` | bool | — | true/false filters on presence |
| `sort` | enum | `a_au` | pdes, spkid, a_au, e, i_deg, q_au, ad_au, period_years, diameter_km, h_mag, epoch_jd |
| `order` | `asc` \| `desc` | `asc` | NULLs always last |
| `page` | int ≥ 1 | 1 | |
| `page_size` | int 1–200 | 50 | |

Response: `{catalog, total, page, page_size, pages, sort, order, objects[]}`.
`total` is the exact filtered count, not an estimate.

Errors: `404` when no catalogue exists, `422` for an invalid parameter or an
inverted range.

### `GET /api/catalog/objects/{spkid}`

Accepts an SPK-ID (`20099942`) or a designation (`99942`). Returns:

```json
{
  "object": {"spkid": "20099942", "pdes": "99942", "name": "Apophis",
             "orbit_group": "Aten", "a_au": 0.9224, "e": 0.1911, "i_deg": 3.34,
             "q_au": 0.746, "ad_au": 1.1, "period_days": 324, "period_years": 0.887,
             "diameter_km": 0.34, "diameter_source": "sbdb_published", "pha": true,
             "missing_fields": [], "data_source": "NASA/JPL SBDB"},
  "published": {"…": "verbatim JPL values"},
  "derived": {"orbit_group": "Aten", "period_years": 0.887, "class_mismatch": false,
              "perihelion_km": 111608812, "aphelion_km": 164557658,
              "mean_orbital_speed_km_s": 30.972},
  "provenance": {"source": "NASA/JPL SBDB", "catalog_uid": "…", "retrieved_at": "…",
                 "endpoint": "…", "query_fields": ["…"], "checksum": "…"},
  "notes": ["Osculating orbital elements at the epoch reported by JPL; …"]
}
```

`404` when neither the SPK-ID nor the designation exists.

### `GET /api/catalog/export.csv`

Streams the filtered catalogue as CSV. The first five lines are comments with
source, endpoint, retrieval time, snapshot UID, checksum and the filter used.
Same filters as `/objects` (search, group, diameter range, PHA).

### `POST /api/catalog/refresh`

Starts a background ingest from JPL. Returns immediately:

```json
{"status": "started", "started": true, "running": true, "started_at": "…", "uid": null}
```

A second call while one runs returns `{"status": "already_running"}`. Failures are
recorded in `refresh.error` and in the failed snapshot row; the previous
catalogue keeps serving.

### `GET /api/catalog/groups`

The group definitions and thresholds actually used by the classifier, so the
documentation cannot drift from the code.

## Existing endpoints (unchanged)

| Endpoint | Purpose |
| --- | --- |
| `GET /api/health` | liveness and versions |
| `GET /api/data/status` | NHATS snapshot status and criteria |
| `GET /api/analysis/rank` | POST: weighted ranking |
| `GET /api/analysis/pareto` | POST: Pareto frontier |
| `GET /api/analysis/monte-carlo` | POST: weight-uncertainty simulation |
| `GET /api/analysis/findings` | POST: top candidates with seeded Monte Carlo Top-1 share and Pareto status (cached 15 min) |
| `GET /api/analysis/sensitivity` | POST: weight and normalisation sensitivity |
| `GET /api/asteroids` | NHATS candidate list (scored population) |
| `GET /api/asteroids/{id}` | NHATS candidate detail |
| `GET /api/tracker/feed` | live close approaches |
| `GET /api/pipeline/jobs` | acquisition jobs |
| `GET /api/exports` | generated export artefacts |

Full request and response schemas: `/docs`.

## Conventions

- All responses are JSON except the CSV export.
- Errors use `{"detail": "..."}` with a 4xx status; no stack traces or
  configuration values are returned.
- No endpoint accepts a raw SQL fragment, a table name or a column name from the
  client. Sort keys are an allow-list.
- The catalogue API is read-only apart from `POST /catalog/refresh`, which only
  writes catalogue tables.
