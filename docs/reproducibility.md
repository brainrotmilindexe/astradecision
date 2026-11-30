# Reproducibility

## What is recorded

Every acquisition stores:

- API endpoints and full query parameters;
- retrieval timestamps (UTC ISO 8601);
- API versions from the payload `signature` block;
- HTTP status, attempt count, latency and response size per request;
- SHA-256 of each raw payload and of the combined snapshot;
- raw payload files on disk;
- counts (retrieved, matched, eligible, excluded, duplicates);
- validation report, exclusion log, quality-flag counts and transformation log;
- software version.

Every analysis run stores:

- snapshot UID;
- active criteria and criterion definitions (via the model version);
- weight vector;
- normalisation method;
- filters;
- simulation count, Dirichlet parameters and random seed (Monte Carlo);
- software and model versions;
- SHA-256 input digest of the analysed population;
- duration and creation timestamp.

## Reproducing a result

1. Open **Data & audit** and copy the snapshot UID and checksum.
2. Verify the raw payload checksum sidecars under `data/raw/<uid>/`.
3. Either download the reproducibility bundle from **Research & export**, or use the API:

```bash
curl -X POST http://localhost:8000/api/exports \
  -H 'Content-Type: application/json' \
  -d '{"kind":"reproducibility","format":"zip"}'
```

The bundle contains `manifest.json` (snapshot metadata and every run configuration, seed, version and
digest), `runs/*.json` (full configurations and results), `dataset/candidates.csv` and the verbatim
`raw/` payloads with their request manifest.

4. To verify a ranking, re-send the stored `config` of the run to `/api/analysis/rank`.
5. To verify a Monte Carlo result, re-send the stored configuration including `seed` and `simulations`;
   the returned stability statistics and per-candidate metrics must match exactly.

## Determinism notes

- Monte Carlo sampling uses `numpy.random.default_rng(seed)` with the explicit Gamma → normalise
  construction. Same seed ⇒ same samples.
- Ranking ties use competition ranking with a deterministic sort order; equal scores receive the same
  rank.
- Candidate ordering before analysis is by designation, so floating-point accumulation order is stable.
- Percentile normalisation uses average ranks for ties.
- The snapshot is immutable; re-acquiring calls the live API again and legitimately produces a new
  snapshot UID if JPL data have changed.

## Software versions

| Component | Version |
|---|---|
| ASTRADECISION | 1.0.0 |
| Analytical model | mcda-1.0.0 |
| NHATS API | 1.3 |
| SBDB query API | 1.0 |

## Manual end-to-end checklist

Automated coverage: 76 backend tests and frontend unit tests. Full browser end-to-end automation is
not included. The following manual workflow exercises every major path:

1. Load `/overview` — dataset card shows snapshot UID, counts and freshness.
2. `/asteroids` — search `2000 SG344`; filter `matched_only`; sort by delta-v; export CSV.
3. Open a candidate — verify opportunities, physical parameters, breakdown, quality flags and history.
4. `/mission-lab` — move a weight slider; confirm scores and ranks change; enable the OCC criterion and
   confirm it is labelled exploratory; save a profile and apply it again.
5. `/trade-offs` — switch Y axis and colour; click points to add them to the comparison; export SVG.
6. `/robustness` — run 10,000 simulations; check that Top-1 counts sum to the simulation count; rerun
   with the same seed and confirm identical leader share; export CSV.
7. `/compare` — compare three candidates; change the preset and confirm the comparison updates.
8. `/data-audit` — inspect exclusions, missing counts, raw downloads and the transformation log.
9. `/methodology` — confirm the worked example matches the candidate's breakdown.
10. `/research` — generate the Markdown report, dataset CSV and reproducibility ZIP; open each.
11. `/pipeline` — run connectivity, start a ranking job, watch stage progress and inspect logs; attempt
    to start the same job twice and confirm HTTP 409 surfacing.
12. Toggle the theme and resize to a mobile width; confirm tables become cards and no horizontal page
    overflow occurs.

## Reproducibility limitations

- NASA/JPL may revise catalogue values after a snapshot is taken. The stored raw payloads preserve the
  exact bytes used, which is why they are included in the bundle.
- The research report is generated from the current analysis state; sections whose analyses have not
  been run are marked pending rather than filled with placeholder values.
- SQLite is used by default; concurrent writers should use PostgreSQL and a single job worker.
