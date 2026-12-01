# ASTRADECISION

**Near-Earth asteroid mission intelligence and multi-criteria research explorer.**

ASTRADECISION is a full-stack research application for analysing which near-Earth asteroids offer
defensible trade-offs between mission delta-v, mission duration, physical characteristics and orbital
information quality — and how much those conclusions move when mission priorities change.

It is built as the interactive companion to a research paper. Everything numerical comes from the
official NASA/JPL NHATS and SBDB APIs, processed by a tested analytical engine. There is no synthetic
asteroid data, no hardcoded ranking, and no client-side scoring.

---

**Live application:** <https://astradecision.onrender.com> — the deployed platform. The host is a free
instance, so the first request after a period of inactivity can take a moment to wake.

**Interface gallery:** [docs/screenshots](docs/screenshots/README.md) — the interface in all three visual
themes, workspace by workspace, captured from the live deployment.

<p align="center">
  <img src="docs/screenshots/01-overview-solar-observatory.jpg" alt="Mission intelligence overview: leaderboard, dataset health and Pareto summary in the Solar Observatory theme" width="49%">
  <img src="docs/screenshots/06-mission-lab.jpg" alt="Mission Lab: weight sliders, live rankings and per-candidate score breakdown" width="49%">
</p>

---

## 1. Research problem

> Which near-Earth asteroid targets offer the strongest trade-offs across propulsion requirements,
> mission duration and physical characteristics, and how stable are their rankings when decision
> weights change?

Asteroid target selection is inherently multi-criteria. A low-delta-v target may require a long
mission; a large target may be hard to reach. The platform therefore does not declare a universally
best asteroid. It computes rankings for an explicit preference vector, exposes every weighted
contribution, identifies Pareto-efficient trade-offs, and quantifies ranking stability under sampled
preferences.

---

## 2. What is implemented

### Data acquisition (real, reproducible)

- **NASA/JPL NHATS API** (`https://ssd-api.jpl.nasa.gov/nhats.api`) summary query for the accessible
  population, plus per-object detail queries that return the two documented trajectory opportunities
  (minimum delta-v and minimum duration).
- **NASA/JPL SBDB APIs**: one bulk `sbdb_query.api` request for the NEO physical-property table and
  per-object `sbdb.api` lookups for physical parameters with uncertainties and references.
- Raw responses are written verbatim under `data/raw/<snapshot-uid>/` with SHA-256 checksums and a
  request manifest (endpoint, query parameters, retrieval timestamp, HTTP status, attempts, latency).
- Each acquisition creates an immutable `Snapshot` row with API versions, counts, checksums,
  validation report, exclusions and a transformation log.
- Retries with exponential backoff, request timeouts, rate limiting, schema checks and explicit
  failure states. A failed refresh never replaces the last verified snapshot.

### Scientific preprocessing

- Explicit unit conversion (NHATS sizes are metres, SBDB diameters kilometres).
- Range validation; invalid values are cleared and flagged, never silently used.
- Duplicate identification and normalised designation matching (numbered objects compared by integer
  value, provisional designations by canonical string). Current snapshots: **629/629** and
  **7,234/7,234** NHATS records matched to SBDB (100% in both).
- Diameter resolution with an explicit precedence chain and provenance:
  1. published SBDB diameter → `sbdb_published`;
  2. `D = 1329 / √p_V · 10^(−H/5)` when both H and albedo exist → `estimated_h_albedo`;
  3. NHATS size-interval midpoint (derived from assumed albedo bounds) → `nhats_size_range_midpoint`,
     flagged as derived and carrying the half-range as an uncertainty bound;
  4. otherwise unavailable → candidate excluded from ranking with a recorded reason.
- No albedo is ever assumed. Missing values remain `NULL`; they are never converted to zero.

### Multi-criteria decision analysis

- Min–max normalisation with cost inversion, percentile normalisation, constant-column handling
  (neutral 0.5) and missing-data exclusion.
- Weighted-sum composite score `S_i = Σ w_j z_ij` with strictly validated weights
  (non-negative, sum = 1 across active criteria).
- `delta_v` and `duration` are always taken from the **same** NHATS opportunity record. The separate
  minimum-duration opportunity is reported but never mixed into an artificial profile.
- Full per-candidate breakdown: source, raw value, unit, normalised value, weight, contribution,
  final score and rank.
- Baseline (equal-weight) ranks and rank movement are computed by the backend.

### Pareto analysis

Mathematically correct non-dominance detection on direction-corrected normalised values, with
dominated/non-dominated counts, frontier extraction and explicit interpretation of what Pareto
efficiency does and does not mean.

### Monte Carlo robustness

Dirichlet weight sampling implemented explicitly via normalised Gamma variates, seeded for
reproducibility. Streaming rank moments keep memory bounded at 7,228 candidates, and full rank
histograms are retained for the top 50 by mean rank and top 50 by Top-1 frequency (exact medians for
those; every candidate still reports exact rank moments). 10,000 simulations over 7,228 candidates
complete in roughly 15 s. Reported outputs are observed from the generated simulations:

- Top-1 / Top-3 / Top-5 / Top-k inclusion frequencies;
- mean and standard-deviation rank, plus exact median rank for histogram-tracked candidates;
- best and worst observed rank, mean and standard deviation of score;
- rank-distribution heatmap data, distinct winners, Top-1 entropy and leader share.

### Statistics and sensitivity

- Spearman ρ (average ranks, tie-corrected) and Kendall τ-b, validated against SciPy reference values.
- One-at-a-time weight sweeps with Spearman correlation and top-k overlap at every step.
- Min–max vs percentile ranking comparison.
- Filter sensitivity across population subsets.
- Criterion correlation matrix and descriptive statistics.

### Interactive application

Twelve independent workspaces, all backed by real API calls:

| Route | Workspace |
|---|---|
| `/overview` | Mission intelligence overview, leaderboard, dataset health |
| `/asteroids` | Search, filter, sort, compare, column customisation, CSV export |
| `/asteroids/:id` | Full candidate profile with live JPL opportunities and physical parameters |
| `/tracker` | Live NeoWs close approaches, Earth-fixed JPL Horizons sub-points, coverage and cache-fallback status |
| `/mission-lab` | Weight sliders, presets, saved profiles, live rankings and breakdowns |
| `/trade-offs` | Pareto scatter, correlation matrix, parallel coordinates, frontier table |
| `/robustness` | Monte Carlo configuration, frequencies, heatmap, stability, persistence |
| `/compare` | 2–6 candidate comparison, radar, contributions, matrix, robustness |
| `/data-audit` | Endpoints, parameters, checksums, transformations, exclusions, missing data, **snapshot delta comparison** |
| `/methodology` | Equations, live worked examples, limitations, sources |
| `/research` | Draft report sections, bibliography, exports and reproducibility bundles |
| `/pipeline` | Connectivity, acquisition, analysis jobs, real stage progress, logs, retries |

### Exports

Rankings CSV/JSON, cleaned dataset CSV/JSON, audit JSON, Markdown research report, Monte Carlo CSV,
and a reproducibility ZIP containing raw payloads, request manifest, cleaned dataset and run
configurations. Chart SVG export is available in the trade-off workspace.

---

## 3. Architecture

```
frontend/  React 18 + TypeScript + Vite + Tailwind + Recharts + TanStack Query + React Router
backend/   FastAPI + SQLAlchemy 2 + Pydantic 2 + NumPy + SciPy (tests) + SQLite
data/      raw payloads · snapshots · processed detail cache · exports · SQLite database
docs/      architecture, methodology, API, data sources, reproducibility, limitations
scripts/   acquisition, validation, processing, analysis, export CLIs
```

The backend owns all calculations. The frontend sends the configuration and renders the returned
values; it contains no independent scoring or ranking logic.

```
backend/app/
  api/        routes: data, candidates, analysis, profiles, pipeline, exports
  core/       configuration, structured logging
  database/   engine, session, initialisation
  models/     Snapshot, Asteroid, MissionProfile, AnalysisRun, PipelineJob, ExportArtifact
  schemas/    Pydantic request models with validation
  services/   nhats, sbdb, tracker, horizons, http_client, acquisition, cleaning, units,
              math_engine, monte_carlo, analysis, snapshot_compare, candidate_detail, exports, jobs
  tests/      math, cleaning, tracker and API suites (106 tests)
```

---

## 4. Scientific model

Criterion definitions and directions:

| Criterion | Unit | Direction | Source |
|---|---|---|---|
| Mission delta-v | km/s | cost | NHATS `min_dv.dv` |
| Mission duration | days | cost | NHATS `min_dv.dur` (same opportunity) |
| Diameter | km | benefit | SBDB → H+albedo → NHATS interval (flagged) |
| Orbit condition code | 0–9 | cost | NHATS `occ` (exploratory only) |

Normalisation:

```
z_i = (x_i − x_min) / (x_max − x_min)             benefit
z_i = (x_max − x_i) / (x_max − x_min)             cost
```

Composite score:

```
S_i = Σ_j w_j z_ij        w_j ≥ 0,   Σ_j w_j = 1
```

Diameter:

```
D = 1329 / √p_V · 10^(−H/5)      [km]
σ_D ≈ sqrt( (0.4605·D·σ_H)² + (D·σ_p / 2p)² )
```

The **orbit condition code is not part of the primary model**. It measures orbit-fit quality, not
navigation risk, spacecraft targeting error or mission success probability. It is available only in
the explicitly exploratory four-criterion profile, and its limitations are shown in the interface.

See `docs/methodology.md` for derivations, assumptions and worked examples.

---

## 5. Current verified datasets

Both snapshots were produced by the included acquisition script against the live JPL APIs and are
retained immutably.

| | Focused snapshot | Broad snapshot (latest) |
|---|---|---|
| NHATS query | `dv=6, dur=360` | `dv=12, dur=450` |
| Stay / launch window | `8` / `2020-2045` | `8` / `2020-2045` |
| NHATS records | 629 | **7,234** |
| SBDB NEO records | 43,201 | 43,202 |
| Matched | 629 (100%) | 7,234 (100%) |
| Eligible (three-criterion model) | 628 | 7,228 |
| Excluded for missing criteria | 1 | 6 |
| Pareto frontier (balanced) | 28 | 68 |
| Checksum | `38702b…e7e4` | `b75ea6…aca5` |

Broader query: `dv=12, dur=450, stay=8, launch=2020-2045`. The NHATS API caps `dv` at 12 km/s and
`dur` at 450 days, so this is the widest population obtainable through that interface.

Published SBDB diameters: 70 in the broad snapshot (7,157 interval midpoints and one H+albedo
estimate are not published values); 626 of 629 in the focused snapshot are NHATS interval midpoints.
The low number of published diameters is a genuine property of this population and is reported
prominently in the data-audit and methodology workspaces.

### What changes when the query broadens

The in-app **Snapshot delta** panel (Data & audit) compares any two snapshots under the current
criteria, weights and normalisation. Comparing the 629-object snapshot with the 7,234-object snapshot
at weights 0.40/0.30/0.30 gives:

- population 628 → 7,228 ranked, 6,600 new objects, no object removed;
- Pareto frontier 28 → 68, of which 18 were already efficient;
- Spearman ρ = 0.820 and Kendall τ-b = 0.697 on the 628 shared objects (common re-normalisation);
- Top-10 overlap 40%; 115 shared objects move more than 100 places;
- **457 of 628 shared objects have different criterion values**, because the wider duration cap
  admits lower-delta-v / longer-duration opportunities that NHATS now reports as the object's best;
- on the 171 value-stable objects the rank correlation is ρ = 0.993, confirming that most movement
  is opportunity re-selection rather than noise in the scoring model.

This is why the comparison reports both the shared population and the value-stable subset. A broader
query is a different decision problem, not merely a larger sample.

Reproduce both snapshots with:

```bash
python scripts/acquire_data.py --dv 6  --dur 360 --stay 8 --launch 2020-2045
python scripts/acquire_data.py --dv 12 --dur 450 --stay 8 --launch 2020-2045
```

---

## 6. Installation

Requirements: Python 3.12+, Node 20+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt

cd frontend
npm install
```

Configuration is optional; defaults work. Copy `.env.example` to `.env` to override data directory,
database URL, HTTP timeouts/retries, CORS origins and API settings.

---

## 7. Running

Backend (port 8000):

```bash
source .venv/bin/activate
cd backend
uvicorn app.main:app --reload --port 8000
```

Frontend (port 3000, proxies `/api` to the backend):

```bash
cd frontend
npm run dev
```

Open `http://localhost:3000`.

First run: open **Pipeline control** and acquire a snapshot (or run
`python scripts/acquire_data.py`). Until a snapshot exists, every analytical workspace shows a
designed empty state rather than invented data.

API documentation: `http://localhost:8000/docs`.

---

## 8. Tests

```bash
cd backend && python -m pytest -q          # 106 tests
cd frontend && npm test                    # tracker and weight helper tests (20 tests)
cd frontend && npm run build               # TypeScript + production bundle
```

The backend suite covers normalisation, cost inversion, constant columns, weights, scoring, ties,
Pareto dominance, Spearman/Kendall against reference values (including SciPy), Dirichlet sampling,
Monte Carlo frequencies and reproducibility, diameter estimation and uncertainty propagation,
unit conversion, matching, deduplication, missing-data handling, API validation, export generation,
Monte Carlo reproducibility over HTTP, snapshot comparison against the live broad snapshot, and
profile CRUD.

Known gap: full browser end-to-end automation is not included in this repository. A manual workflow
checklist is provided in `docs/reproducibility.md`.

---

## 9. Reproducibility

A result is reproducible from:

- the dataset snapshot UID and checksum;
- the raw payload files and request manifest;
- filters, active criteria and criterion definitions;
- normalisation method;
- weight vector;
- simulation count, Dirichlet parameters and random seed;
- software (`1.0.0`) and model (`mcda-1.0.0`) versions;
- the analysis input digest.

All of these are stored in the database with each `AnalysisRun` and can be downloaded as a
reproducibility bundle. See `docs/reproducibility.md`.

---

## 10. Limitations

- NHATS accessibility is conditioned on the recorded query constraints, not a global trajectory search.
- This platform performs no trajectory propagation; all delta-v, duration, C3 and launch values are JPL's.
- Mission profiles are decision aids. Weighted-sum scoring assumes additive preference independence.
- Diameter is a coarse proxy for scientific potential, and most small NHATS objects lack published diameters.
- OCC is an orbit-fit quality indicator, not a mission risk metric; it is exploratory only.
- Monte Carlo frequencies describe preference sensitivity, not physical mission probability.
- PDF report rendering is not enabled; Markdown, CSV, JSON, ZIP and SVG chart export are supported.

Full discussion: `docs/limitations.md`.

---

## 11. Deployment

The repository ships a single-container build that compiles the frontend and serves it from the
FastAPI app, so one service provides both the UI and `/api` on the same origin:

```bash
docker build -t astradecision .
docker run -p 8000:8000 -v astradecision-data:/data astradecision
```

Open <http://localhost:8000>. The mounted volume holds raw payloads, snapshots and the SQLite
database. Set `ASTRADECISION_AUTO_ACQUIRE=1` on a fresh instance to queue the first NASA/JPL
acquisition automatically when no completed snapshot exists. Without the container, build the
frontend (`cd frontend && npm run build`) and point `ASTRADECISION_STATIC_DIR` at `frontend/dist`
to have the API serve it.

### Render

`render.yaml` describes the same container as a Render web service with a 1 GB persistent disk
mounted at `/data`, and enables automatic first-run acquisition. Persistent disks require a paid
instance type; for a temporary demo, remove the `disk` block and set `plan: free` (data then resets
on every deploy). Add `NASA_API_KEY` as a secret for the live tracker, and `ASTRADECISION_CORS_ORIGINS`
only if a browser app on another origin calls the API directly.

For multi-container/local orchestration, `docker-compose.yml` runs the FastAPI backend and an nginx
static frontend. Set `ASTRADECISION_DATA_DIR` to a persistent volume so snapshots survive restarts.
The SQLite database is suitable for single-node research use; set `DATABASE_URL` to a PostgreSQL URL
for multi-user deployment.

---

## 12. Citation guidance

If you use this platform or its outputs, cite:

1. NASA/JPL CNEOS **NHATS API** (v1.3) and the Accessible NEAs dataset.
2. NASA/JPL **Small-Body Database** and its query API.
3. This software: *ASTRADECISION: Near-Earth Asteroid Mission Intelligence and Multi-Criteria
   Research Explorer*, version 1.0.0, model `mcda-1.0.0`.
4. The specific dataset snapshot UID and analysis run UIDs used, as recorded in the audit workspace.

Do not cite simulated Monte Carlo frequencies as mission probabilities.

---

## 13. Licence

MIT — see `LICENSE`. Upstream data remain subject to NASA/JPL terms.
