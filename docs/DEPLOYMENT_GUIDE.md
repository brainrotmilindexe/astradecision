# Deployment guide

## What runs where

| Component | Local | Production |
| --- | --- | --- |
| API | uvicorn on `:8000` (or `:3000` when serving the built SPA) | Render web service, Docker image |
| Frontend | Vite dev server on `:3000`, proxying `/api` to `:8000` | Built into `frontend/dist`, served by FastAPI |
| Database | SQLite at `data/astradecision.db` | SQLite on the Render disk at `/data`, or PostgreSQL if `DATABASE_URL` is valid |
| Catalogue raw payloads | `data/catalog/*.json` | `/data/catalog/*.json` on the disk |

## Local

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
cd frontend && npm ci && npm run build && cd ..

# API + built SPA on one port
PYTHONPATH=backend ASTRADECISION_DATA_DIR=data \
  uvicorn app.main:app --host 0.0.0.0 --port 3000
```

For frontend development, run `npm run dev` in `frontend/` (port 3000) and the
API on 8000; Vite proxies `/api`.

## Environment variables

| Name | Required | Meaning |
| --- | --- | --- |
| `ASTRADECISION_DATA_DIR` | no | data root; default `<repo>/data` |
| `DATABASE_URL` | no | PostgreSQL URL; invalid or unreachable falls back to SQLite on the data disk |
| `ASTRADECISION_STATIC_DIR` | no | built frontend directory |
| `ASTRADECISION_AUTO_ACQUIRE` | no | `1` seeds the NHATS population and the NEO catalogue on first boot |
| `NASA_API_KEY` | for the tracker | NeoWs key; `DEMO_KEY` is rate-limited |
| `ASTRADECISION_CORS_ORIGINS` | no | comma-separated allowed origins |
| `ASTRADECISION_HTTP_TIMEOUT` | no | outbound HTTP timeout, default 60 s |

No secret is read by the frontend. The browser only calls same-origin `/api`.

## First boot on a new instance

1. `init_db()` creates the tables (including `catalog_snapshots` and
   `neo_objects`).
2. If `ASTRADECISION_AUTO_ACQUIRE=1` and no NHATS snapshot exists, an acquisition
   job is queued.
3. If no catalogue exists, a background ingest from the SBDB query API starts.
   It takes about 10–60 s (6 MB download, ~5 s insert) and the site stays usable
   while it runs.
4. The catalogue page shows "No catalogue ingested" with an ingest button until
   the first snapshot completes.

## Render

`render.yaml` already defines the service, the 1 GB disk at `/data`,
`healthCheckPath: /api/health` and `ASTRADECISION_AUTO_ACQUIRE=1`. Pushing to
`main` triggers an automatic build and deploy.

Rollback: every deploy is a git commit; redeploy the previous commit from the
Render dashboard. The database and the catalogue raw payloads live on the disk
and survive a redeploy.

## Database notes

- SQLite runs in WAL mode with foreign keys on. Ingestion holds the write lock
  for a few seconds; reads continue.
- If `DATABASE_URL` points at PostgreSQL and the connection fails, the service
  logs the reason and falls back to the SQLite file instead of failing to start.
- `create_all` never alters existing tables; nullable columns added later are
  applied idempotently in `_add_missing_columns()`.

## Health checks

```bash
curl -s https://<host>/api/health
curl -s https://<host>/api/catalog/status | head -c 300
curl -s -o /dev/null -w "%{http_code}\n" https://<host>/catalog
```

## Performance notes

- Catalogue queries are server-side and paginated; the browser never receives
  more than 200 rows per request.
- The SPA bundle is 1.8 MB (490 kB gzip). Code splitting is the next optimisation
  if first-load time matters.
- The Render free plan sleeps when idle; the first request after a quiet period
  pays a cold start of roughly 30–60 s. This is a plan property, not an
  application property.

## Phase VII update

Every environment variable also accepts a `KHAGOLANVESH_` prefix, for
example `KHAGOLANVESH_DATA_DIR`. The legacy `ASTRADECISION_*` name wins
when both are set, so the existing Render settings need no change.
`ASTRADECISION_HTTP_RETRIES` defaults to 4.
