# Research Snapshot Specification

## Definition

A research snapshot is an immutable, checksummed record of one analysis. It
contains the dataset identity, the exact configuration, the seed, the
calculation version and every numerical output used by the website and the
manuscript.

## Record

`research_snapshots`:

| Field | Meaning |
|---|---|
| `uid` | stable identifier |
| `name`, `description` | researcher labels |
| `dataset_kind` | `nhats` or `catalogue` |
| `dataset_uid` | source snapshot identifier |
| `dataset_version` | short hash of dataset identity and calculation version |
| `calculation_version` | `calc-1.0.0` |
| `config` | criteria, weights, normalisation, filters, simulations, seed, top-k |
| `seed` | random seed used by Monte Carlo |
| `outputs` | the full evidence bundle (see RESEARCH_DATA_PIPELINE) |
| `checksum` | SHA-256 over canonicalised outputs |
| `frozen` | true when the snapshot is kept as a baseline |
| `software_version` | application version |
| `duration_ms` | computation time (excluded from the checksum) |
| `created_at` | creation time |

## Canonicalisation

```python
json.dumps(clean(outputs), sort_keys=True, separators=(",", ":"), default=str)
```

`clean` removes `generated_at`, `duration_ms`, `computed_at` and `elapsed_ms`
at any depth and rounds floats to 10 decimals. The checksum is therefore a
statement about the scientific result, not about when it ran.

## Reproduction

`POST /api/research/snapshots/{uid}/reproduce` rebuilds the bundle from the
stored configuration in the current process and compares checksums:

```json
{
  "snapshot_uid": "...",
  "stored_checksum": "...",
  "recomputed_checksum": "...",
  "identical": true,
  "config": { "...": "..." },
  "seed": 20261129
}
```

Requirements for an identical result: same dataset, same configuration, same
software and calculation version, same seed. A different numpy version can
change floating-point digits; the comparison is exact, so the version is part of
the record.

## Immutability and versioning

- A snapshot is never edited in place.
- A new analysis creates a new snapshot with its own UID and checksum.
- A manuscript stores the snapshot UID and checksum it was built from.
- Regenerating a manuscript creates a new document version and marks the
  previous one `stale`.
- Refreshing the source dataset does not change stored snapshots; it makes them
  identifiable through `GET /api/research/impact?dataset_uid=...`.

## Example lifecycle

1. Create snapshot `Balanced screening` with seed 20261129 and 500 simulations.
2. Checksum `a9f8ca91…` is stored; the snapshot appears in
   `/api/research/snapshots`.
3. Generate manuscript v1; 35 claims verified.
4. Reproduce the snapshot: `identical: true`.
5. Change a weight and create a new snapshot: a different checksum, a new entry.
6. The old snapshot and its manuscript remain readable and unchanged.
