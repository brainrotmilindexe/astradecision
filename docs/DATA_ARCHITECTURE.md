# Data architecture

## Source register

| Domain | Source | Endpoint | Version | Retrieved |
| --- | --- | --- | --- | --- |
| Broad NEO catalogue | NASA/JPL SBDB Query API | `https://ssd-api.jpl.nasa.gov/sbdb_query.api` | 1.0 | 2026-12-10 09:41 UTC |
| Mission-target population | NASA/JPL NHATS | `https://ssd-api.jpl.nasa.gov/nhats.api` | 1.3 | recorded per snapshot (current: 2026-11-29) |
| Physical parameters | NASA/JPL SBDB lookup | `https://ssd-api.jpl.nasa.gov/sbdb.api` | 1.3 | per request, cached |
| Close approaches | NASA NeoWs | `https://api.nasa.gov/neo/rest/v1/feed` | v1 | per request, cached |
| Ephemerides | JPL Horizons | `https://ssd.jpl.nasa.gov/api/horizons.api` | — | per request, cached |

All five are official NASA/JPL services. No third-party mirror is used.

## The two datasets are not interchangeable

| | NHATS research population | SBDB catalogue |
| --- | --- | --- |
| Table | `snapshots`, `asteroids` | `catalog_snapshots`, `neo_objects` |
| Meaning | Objects reachable inside a delta-v/duration envelope | All catalogued near-Earth objects |
| Size now | 7,236 eligible of 7,242 source records (documented baseline) | 43,552 |
| Contains delta-v | Yes (from NHATS) | No |
| Contains duration | Yes | No |
| Scored or ranked | Yes | No |
| Used by research package | Yes | No |
| Merged anywhere | Never | Never |

Reason for separation: an object can be in the SBDB catalogue and absent from
NHATS, because NHATS applies mission-accessibility constraints. Combining them
would silently treat "not reachable" as a ranking position.

## Catalogue retrieval

`GET /sbdb_query.api?fields=spkid,pdes,name,class,H,diameter,albedo,a,e,i,om,w,ma,q,ad,per,epoch,condition_code,pha&sb-group=neo`

- One request returns the whole near-Earth population (6.0 MB JSON).
- The raw payload is archived at `data/catalog/sbdb_neo_<UTC>.json` before any
  transformation, so a stored row can always be re-derived from bytes.
- The catalogue count is read from the response (`count`) and stored; it is never
  hardcoded. Today it reports 43,552. The 42,740 figure in the project brief is a
  historical reference and is treated as such.

## Validation rules applied at ingest

A row is **rejected** (counted, never silently dropped) when:

| Rule | Rejection reason |
| --- | --- |
| SPK-ID absent or non-numeric | `missing_spkid` |
| Designation absent | `missing_designation` |
| a, e, i or q missing or non-numeric | `non_numeric_elements` |
| a ≤ 0 | `invalid_semi_major_axis` |
| e outside [0, 1) | `invalid_eccentricity` |
| i outside [0°, 180°] | `invalid_inclination` |
| q ≤ 0 | `invalid_perihelion` |
| SPK-ID already seen in this payload | `duplicate_spkid` |

Optional values are dropped to NULL, never coerced: a negative diameter becomes
NULL, an albedo outside (0, 1] becomes NULL, and the field is listed in
`missing_fields`.

An empty result set aborts the ingest with an error. A payload that produces no
valid records can never become a "complete" snapshot.

## Value classes

| Class | Definition | Example | Displayed as |
| --- | --- | --- | --- |
| Published | Returned by JPL verbatim | a = 0.9224 AU | plain value + source |
| Derived | Computed here from published values | orbital group, period in years, mean orbital speed | labelled "derived", method named |
| Estimated | Estimated by the source, not measured | SBDB diameter from H + assumed albedo | "published value, not an estimate made by this platform" |
| Missing | Absent in the source | diameter for 97% of objects | em dash, listed in `missing_fields` |
| Simulated | Produced by a model | Monte Carlo ranks | labelled "simulation" |

No value is displayed as zero because it is unknown.

## Current data-quality facts (from the stored snapshot)

| Check | Value |
| --- | --- |
| Rows received / accepted / rejected | 43,552 / 43,552 / 0 |
| Apollo / Amor / Aten / Atira | 24,912 / 15,076 / 3,523 / 41 |
| Published class disagrees with elements | 71 objects (flagged individually) |
| Diameter present | 1,266 objects (2.9%) |
| Albedo present | 1,209 objects |
| Orbit condition code present | 43,542 of 43,552 |
| PHA flag set | 2,557 (not an impact risk statement) |
| Named objects | 393 |
| Median a / e / i | 1.6815 AU / 0.449 / 8.42° |
| Full ranges of a / e / i | 0.46–353.8 AU / 0.0028–0.9964 / 0.01–172.5° |
| Perihelion / aphelion range | 0.028–1.30 AU / 0.65–706.34 AU |
| Objects with a > 10 AU | 38 (retained as published; near-parabolic orbits) |
| Objects with e > 0.99 | 5 |

The 71 class/element disagreements are real boundary cases: JPL's class code and
the classic a/q/Q definitions do not coincide for objects sitting on a limit. Both
values are stored, the mismatch is flagged, and the derived group is used for
filtering.

The `sb-group=neo` query returns 38 objects with a semi-major axis above 10 AU
(the largest is 2017 UR52 at 353.8 AU, e = 0.9964). They are near-parabolic
orbits that JPL groups with the near-Earth population; they are kept exactly as
published, counted in the dashboard, and excluded from the last histogram bin
with an explicit "beyond" count instead of being clamped into it.

## Update procedure

1. `POST /api/catalog/refresh` starts a background ingest (one at a time).
2. The service fetches, archives the raw payload, validates, then inserts a new
   `catalog_snapshots` row and its objects in one transaction.
3. On success the snapshot is marked `complete` and becomes the newest snapshot.
4. On failure the snapshot row stays `failed` with the error; the previous
   catalogue remains the one served. A failure never leaves a partial "complete"
   snapshot visible, and the UI shows the last successful retrieval time.

Offline replay: `ingest_from_file(db, path)` rebuilds the exact snapshot from the
raw JSON archived in `data/catalog/`.
