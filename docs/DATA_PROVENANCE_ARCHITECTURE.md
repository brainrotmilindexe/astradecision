# Data Provenance Architecture (Phase IV)

## Domains

Two source domains stay separate and are never joined into one population:

| Domain | Tables | Meaning |
|---|---|---|
| Broad catalogue | `catalog_snapshots`, `neo_objects` | SBDB near-Earth objects and published elements |
| Mission targets | `snapshots`, `asteroids` | Frozen NHATS population with trajectory opportunities |

Phase IV adds three tables that record what was computed and what was published:

| Table | Role |
|---|---|
| `calculation_records` | append-only provenance for every computed quantity |
| `research_snapshots` | frozen numerical evidence bundle with a checksum |
| `paper_documents` | manuscript tied to exactly one snapshot, with claims |

## Stable identity

Every table keys on the SPK-ID where one exists (`neo_objects.spkid`,
`asteroids.spkid`, `calculation_records.subject_id`). A designation is a display
value; the SPK-ID is the link across domains.

## Calculation record

Each row stores:

- subject type and subject id, designation
- `calculation_id` and `calculation_version`
- inputs (JSON) and the input digest
- numeric value or text value, and unit
- status (`Verified`, `Calculated`, `Estimated`, `Partially available`,
  `Not calculable`, `Validation failed`)
- source description and assumptions
- dataset UID that the inputs came from
- `is_current`, `superseded_by`, software version, timestamp

### Caching and supersession

`provenance.store_profile` looks for a current record with the same subject,
calculation id and input digest. If found, it reuses the row. If the digest
changed (new source value, new assumption, new calculation version), it inserts a
new row and marks the old row `is_current = false` with `superseded_by` set.

Nothing is overwritten. `GET /api/compute/history/{identifier}` returns the
append-only history.

## Research snapshot

A snapshot preserves:

- dataset kind, dataset UID and dataset version
- calculation version and software version
- full analysis configuration (criteria, weights, normalisation, filters,
  simulations, seed, top-k)
- numerical outputs (population, distributions, correlations, ranking, Pareto,
  Monte Carlo, sensitivity, alternative methods, figure data)
- a SHA-256 checksum over the canonicalised outputs
- creation time and duration

Timestamps and durations are excluded from the checksum because they are not
part of the scientific result. Everything else is included, so two runs with
the same dataset, configuration, seed and version produce the same checksum
(`POST /api/research/snapshots/{uid}/reproduce`).

## Dataset change impact

`GET /api/research/impact?dataset_uid=...` lists:

- current calculation records built from that dataset
- research snapshots that use it
- manuscripts that would need regeneration

A dataset refresh does not mutate stored records or snapshots. It makes them
stale, and regeneration creates a new version.

## Manuscript provenance

Each `paper_documents` row stores the snapshot UID and snapshot checksum it was
built from, its own checksum, its block list, its claim map and a `stale` flag.
A newer manuscript for the same snapshot marks the previous one stale. A
manuscript never mixes values from two snapshots.
