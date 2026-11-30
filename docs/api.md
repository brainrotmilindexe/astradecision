# API reference

Base path: `/api`. Interactive schema: `GET /docs`.

Errors use standard HTTP codes with a JSON body `{"detail": "..."}`:
`404` unknown resource, `409` conflicting active job, `422` validation failure, `500` unexpected.

## Health and data

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Service status and versions |
| GET | `/data/status` | Dataset availability, counts, freshness, criteria and presets |
| GET | `/data/connectivity` | Live NHATS/SBDB probes with latency and versions |
| GET | `/data/audit` | Full validation report, provenance, exclusions, cross-checks |
| GET | `/data/raw/{nhats\|sbdb\|requests}` | Download raw payload or request manifest |
| GET | `/datasets` | Snapshot list |
| GET | `/datasets/latest` | Latest completed snapshot |
| GET | `/datasets/{uid}` | Snapshot metadata and transformation log |
| GET | `/methodology` | Equations, limitations, live worked example |
| GET | `/methodology/worked-example?asteroid_id=&normalization=` | Normalisation substitution for one candidate |

## Candidates

| Method | Path | Purpose |
|---|---|---|
| GET | `/asteroids?search=&sort=&order=&page=&page_size=` | Paginated raw candidate table |
| GET | `/asteroids/{id}?refresh=&normalization=` | Full profile with analysis context, live opportunities and SBDB physical parameters |
| GET | `/asteroids/{id}/history` | Appearances across snapshots |
| GET | `/asteroids/{id}/opportunities?refresh=` | NHATS opportunity records only |

## Analysis

All analysis requests accept:

```json
{
  "snapshot_uid": null,
  "criteria": ["delta_v", "duration", "diameter"],
  "weights": {"delta_v": 0.4, "duration": 0.3, "diameter": 0.3},
  "renormalize_weights": false,
  "normalization": "minmax",
  "filters": {
    "search": null, "min_dv": null, "max_dv": null,
    "min_duration": null, "max_duration": null,
    "min_diameter": null, "max_diameter": null,
    "occ_max": null, "orbit_class": null,
    "matched_only": false, "data_quality": "any", "candidate_ids": null
  }
}
```

| Method | Path | Additional fields |
|---|---|---|
| POST | `/analysis/rank` | `include_baseline`, `pareto_only`, `persist`, `limit`, `offset` |
| POST | `/analysis/pareto` | — |
| POST | `/analysis/monte-carlo` | `simulations` (100–50000), `seed`, `alpha`, `top_k` |
| POST | `/analysis/sensitivity` | `top_k`, `steps` |
| POST | `/analysis/statistics` | — |
| POST | `/analysis/compare` | `candidate_ids` (2–6) |
| POST | `/analysis/snapshot-comparison` | `base_snapshot_uid`, `target_snapshot_uid`, `top_k` |
| GET | `/analysis/runs?kind=&limit=` | Persisted run summaries |
| GET | `/analysis/runs/{uid}` | Full stored configuration and result |
| DELETE | `/analysis/runs/{uid}` | Remove a run |

### Example

```bash
curl -X POST http://localhost:8000/api/analysis/monte-carlo \
  -H 'Content-Type: application/json' \
  -d '{
    "criteria": ["delta_v","duration","diameter"],
    "weights": {"delta_v":0.3333333,"duration":0.3333333,"diameter":0.3333334},
    "simulations": 10000,
    "seed": 20261129,
    "top_k": 10
  }'
```

Response highlights: `result.stability`, `result.candidates[*].top1_freq`,
`result.rank_distribution`, `result.weights_summary`, `analysis_uid`.

## Profiles

| Method | Path | Purpose |
|---|---|---|
| GET | `/profiles` | Built-in presets + saved custom profiles |
| POST | `/profiles` | Create (weights must sum to 1 over the criteria) |
| PUT | `/profiles/{uid}` | Update custom profile |
| DELETE | `/profiles/{uid}` | Delete custom profile |

## Pipeline

| Method | Path | Purpose |
|---|---|---|
| POST | `/pipeline/jobs` | Start `acquire`, `connectivity`, `rank`, `pareto`, `monte_carlo` or `sensitivity` |
| GET | `/pipeline/jobs` | Recent jobs with progress and last log lines |
| GET | `/pipeline/jobs/{uid}` | Job with full logs |
| POST | `/pipeline/jobs/{uid}/retry` | Re-run with the original configuration |

Acquisition configuration:

```json
{"kind":"acquire","config":{"dv":6,"dur":360,"stay":8,"launch":"2020-2045"}}
```

## Exports

| Method | Path | Purpose |
|---|---|---|
| POST | `/exports` | Generate an artefact |
| GET | `/exports` | List artefacts |
| GET | `/exports/{uid}` | Artefact metadata |
| GET | `/exports/{uid}/download` | Download the file |

Supported `kind`/`format` pairs: `rankings` (csv, json), `dataset` (csv, json), `audit` (json),
`research` (md), `monte_carlo` (csv, json, requires `analysis_uid`), `reproducibility` (zip).
