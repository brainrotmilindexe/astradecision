# Architecture

## Overview

```
Browser (React + TypeScript)
   │  fetch /api/*
   ▼
FastAPI application ── SQLAlchemy ── SQLite / PostgreSQL
   │                         │
   │                         ├── snapshots + candidate records
   │                         ├── mission profiles
   │                         ├── analysis runs (config + result + seed)
   │                         ├── pipeline jobs + logs
   │                         └── export artefacts
   │
   ├── HTTP clients ── NASA/JPL NHATS API
   │                  NASA/JPL SBDB query API
   │                  NASA/JPL SBDB object API
   │
   ├── raw payload store (data/raw/<snapshot-uid>/)
   ├── detail cache (data/processed/detail/)
   └── exports (data/exports/)
```

The backend is the only place where numerical work happens. The frontend is a typed client of the
API; it performs presentation formatting but no scoring, normalisation, dominance or sampling.

## Backend modules

| Module | Responsibility |
|---|---|
| `app/core/config.py` | Environment-driven configuration, API endpoints, population defaults |
| `app/core/logging.py` | Structured JSON logging |
| `app/database/session.py` | Engine, session factory, SQLite pragmas, schema creation |
| `app/models/entities.py` | Snapshots, candidates, profiles, runs, jobs, exports |
| `app/schemas/requests.py` | Pydantic request validation (weights, criteria, filters, limits) |
| `app/services/http_client.py` | Timeouts, retry/backoff, rate limiting, provenance capture |
| `app/services/nhats.py` | NHATS summary/detail queries, opportunity normalisation |
| `app/services/sbdb.py` | Bulk NEO table, per-object physical parameters |
| `app/services/cleaning.py` | Matching, deduplication, validation, diameter resolution |
| `app/services/units.py` | Explicit unit conversions |
| `app/services/acquisition.py` | End-to-end acquisition pipeline and snapshot commit |
| `app/services/math_engine.py` | Pure NumPy MCDA engine |
| `app/services/analysis.py` | Dataset preparation and analysis orchestration |
| `app/services/candidate_detail.py` | Candidate profile with cached live JPL detail |
| `app/services/exports.py` | CSV/JSON/Markdown/ZIP generation |
| `app/services/jobs.py` | Persistent threaded background jobs |
| `app/api/routes_*.py` | HTTP surface |

## Request lifecycle (analysis)

1. The frontend sends criteria, weights, normalisation, filters and optional simulation settings.
2. Pydantic validates types, ranges, criterion keys and weight structure.
3. `analysis.build_dataset` loads candidates for the snapshot, applies filters, and excludes records
   missing an active criterion — recording each exclusion reason.
4. `math_engine` normalises the matrix, computes scores, ranks and Pareto dominance.
5. The response includes dataset provenance, active criterion definitions, exclusions, summary
   statistics and a full per-candidate breakdown.
6. Persisted runs store the configuration, seed, model/software versions and dataset input digest.

## Data model

- **Snapshot** — immutable acquisition record: endpoints, query parameters, API versions, raw file
  paths, checksums, counts, validation report, exclusion log, transformation log, source health.
- **Asteroid** — per-snapshot candidate row. Missing measurements are `NULL`; `missing_fields`,
  `quality_flags`, `diameter_source`, `completeness` and `exclusion_reason` describe data quality.
- **MissionProfile** — saved custom weight vector, criteria and normalisation.
- **AnalysisRun** — kind, configuration, result payload, seed, versions, input digest, duration.
- **PipelineJob** — status, stage, progress, logs, configuration, result, error, timestamps.
- **ExportArtifact** — kind, format, filename, path, size, originating run.

## Persistence

`DATABASE_URL` selects the database. Anything starting with `postgres://` or `postgresql://` is
rewritten to the psycopg driver, so a provider's copy-paste connection string works unchanged; when
the variable is absent the app uses a SQLite file under `ASTRADECISION_DATA_DIR`. Tables are created
on startup from the SQLAlchemy metadata, so an empty database needs no migration step. Hosted
PostgreSQL connections use `pool_pre_ping` and a 300 s recycle, which survives the idle suspension
of serverless providers such as Neon.

SQLite is only durable if the data directory is on persistent storage. On hosts with an ephemeral
filesystem, leaving `DATABASE_URL` unset means profiles, snapshots and run history are lost on every
restart; point it at a hosted PostgreSQL database instead.

## Background jobs

Jobs run in worker threads with their own SQL database session. Progress is written to the job row at
each stage, so the UI polls real state rather than simulated progress. Concurrent runs of the same job
kind are rejected with HTTP 409. Failures store the exception and a truncated traceback and can be
retried with the original configuration.

## Frontend architecture

```
src/
  app shell (Shell.tsx)         navigation, theme, dataset chip, global search
  context/AppContext.tsx        theme, preference vector, comparison selection
  lib/api.ts                    typed API client
  lib/format.ts                 formatting, chart export
  lib/weights.ts                weight redistribution helpers
  components/ui.tsx             panels, stats, badges, modals, notes
  components/charts.tsx         scatter, histogram, robustness bars, heatmap,
                                correlation matrix, parallel coordinates, radar
  pages/*                       one route-level component per workspace
```

Server state uses TanStack Query with configuration-keyed caches. Interactive weight changes are
debounced and always validated again by the backend.

## Security and operations

- No credentials are required: the JPL endpoints are public and no authentication layer is included.
- CORS origins come from configuration; the production deployment serves the frontend through a
  proxy so requests are same-origin.
- Export downloads are confined to the export directory; path traversal is rejected.
- User input is validated by Pydantic and by SQLAlchemy parameter binding.
- No secrets are stored in the repository; `.env.example` documents the supported variables.
