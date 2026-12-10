# Scenario workspace

A **scenario** is a named configuration of the decision engine. It is stored in the
`scenarios` table and can be reopened, re-run and reported.

## Stored fields

| Field | Meaning |
| --- | --- |
| `name`, `description` | Human label and stated purpose |
| `snapshot_uid` | Dataset snapshot; empty means "the newest complete snapshot" |
| `criteria` | Active criterion keys |
| `weights` | One weight per active criterion, summing to 1 |
| `normalization` | `minmax` or `percentile` |
| `filters` | Delta-v, duration, diameter, orbit class, quality, search |
| `last_run_uid`, `last_run_at` | The most recent execution |

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/scenarios` | List, newest update first |
| POST | `/api/scenarios` | Create; weights validated and equal weights filled in if empty |
| GET | `/api/scenarios/{uid}` | One scenario |
| PUT | `/api/scenarios/{uid}` | Replace the configuration |
| DELETE | `/api/scenarios/{uid}` | Delete |
| POST | `/api/scenarios/{uid}/run` | Execute through the ranking engine |
| GET | `/api/scenarios/{uid}/runs` | The run produced by the last execution |

## Validation

- Criteria must be unique and non-empty.
- A weight is required for every active criterion, and none for an inactive one.
- Weights must be non-negative and sum to 1 within `1e-6`.
- If no weights are supplied, equal weights are stored.
- The request schema and the database write both reject invalid input with HTTP 422.

## Running

`POST /api/scenarios/{uid}/run` calls `analysis.run_ranking` with `persist=True`. The
call is not simulated and not pre-computed: the population is filtered, normalised and
scored at request time. On success the scenario records the run UID and the response
returns:

- `analysis` — the normal ranking payload, including per-candidate breakdowns;
- `report` — links to the Markdown and JSON reports for that run.

Measured on the local instance with the full 7,228-candidate population: about 0.9 s.

## Explanation view

Selecting **Explain** on a ranked candidate shows, for each criterion: direction, raw
value with unit, normalised value, weight, weighted contribution and the contribution's
share of the final score. The footer restates the scoring equation, so the score can be
rebuilt by hand from the table.

## Reproducibility

The scenario plus its analysis run give everything needed to reproduce a result:
configuration, snapshot UID, input digest, seed, software and model version. The report
lists all of them.

A scenario is a screening configuration. It does not design a mission, and no ranked
candidate is described as mission-ready.
