<div align="center">

# KHAGOLANVESH

### खगोलान्वेष

**Exploration and investigation of the cosmos.**

An interactive scientific platform for near-Earth asteroid exploration,
multi-criteria mission analysis, grounded explanation and reproducible research.

[Live platform](https://astradecision.onrender.com) ·
[Documentation](docs/README.md) ·
[API reference](docs/API_DOCUMENTATION.md) ·
[Final quality audit](KHAGOLANVESH_FINAL_QUALITY_AUDIT.md) ·
[Report an issue](https://github.com/brainrotmilindexe/khagolanvesh/issues)

![KHAGOLANVESH home page](docs/screenshots/01-overview-solar-observatory.jpg)

</div>

---

## Contents

- [Why KHAGOLANVESH](#why-khagolanvesh)
- [What the platform does](#what-the-platform-does)
- [Scientific foundation](#scientific-foundation)
- [Research experiments](#research-experiments)
- [Architecture](#architecture)
- [Technology stack](#technology-stack)
- [Repository layout](#repository-layout)
- [Install and run](#install-and-run)
- [Configuration](#configuration)
- [Development](#development)
- [Testing](#testing)
- [Deployment](#deployment)
- [API](#api)
- [Reproducibility](#reproducibility)
- [Limitations](#limitations)
- [Contributing](#contributing)
- [Security](#security)
- [Citation](#citation)
- [License](#license)

---

## Why KHAGOLANVESH

Asteroid research is a chain of evidence. An object is observed, its properties
are measured, derived values are calculated, conclusions are tested against
different assumptions, and the result is published so another researcher can
reproduce it.

KHAGOLANVESH makes that chain visible. A visitor can move from a plain question
— *what is this asteroid?* — to the orbital elements, the formula, the source and
the validation status behind the answer. A researcher can record a snapshot,
re-run an experiment, verify a checksum and export a manuscript whose claims are
checked against the stored data.

The name joins two Sanskrit ideas:

| Form | Text |
|---|---|
| Devanagari | खगोलान्वेष |
| Ideas | खगोल (khagola, celestial sphere) + अन्वेषण (anveṣaṇa, investigation) |
| Brand spelling | KHAGOLANVESH |
| Approximate pronunciation | khuh-GOH-laan-vesh |

The brand form is not claimed to be a classical Sanskrit compound.

### Principles

1. A missing measurement is reported, never invented.
2. Every derived value records its inputs, formula, unit and status.
3. A preference score is not mission feasibility.
4. A result is reproducible from a recorded snapshot, configuration and seed.
5. The limits of the data are explained as clearly as the results.

> **Repository and host name.** The GitHub repository is now
> `brainrotmilindexe/khagolanvesh`. The deployed host keeps
> `astradecision.onrender.com` so existing links continue to work. The old
> repository URL redirects to the new one. See
> [Repository and naming](docs/README.md#repository-and-naming).

---

## What the platform does

### Explore

| Workspace | What it does |
|---|---|
| **NEO catalogue** (`/catalog`) | Browse 43,552 SBDB near-Earth objects, filter and sort, open a full record, export CSV |
| **Orbit workspace** (`/orbits`) | Draw and compare osculating orbits from published elements |
| **Asteroid explorer** (`/asteroids`) | Search the NHATS research population and inspect mission accessibility |
| **Relationship explorer** (`/explore`) | Compare orbital and physical properties across the population |
| **NEO tracker** (`/tracker`) | View documented close approaches from NASA NeoWs |

### Understand

| Workspace | What it does |
|---|---|
| **Knowledge tree** (`/learn`) | Branch from identity to orbit, physical properties, analysis and sources |
| **Glossary** (`/glossary`) | 39 terms with plain meaning, technical definition and source |
| **Unified search** (`/search`) | Search asteroids, concepts, calculations, experiments and pages |
| **Methodology** (`/methodology`) | Formulas, worked example and model limits |
| **KHAGOLANVESH Intelligence** (`/intelligence`) | Deterministic, evidence-linked answers with citations |

### Investigate

| Workspace | What it does |
|---|---|
| **Mission overview** (`/overview`) | Short findings: top candidates with seeded Monte Carlo Top-1 share and Pareto status |
| **Research studio** (`/research-studio`) | Compute profiles, batch values, snapshots, checksum reproduction, manuscripts |
| **Mission lab** (`/mission-lab`) | Weighted ranking over the NHATS population |
| **Trade-offs** (`/trade-offs`) | Pareto frontier and multi-objective exploration |
| **Robustness** (`/robustness`) | Seeded Monte Carlo weight sensitivity |
| **Compare** (`/compare`) | Side-by-side comparison of two to six candidates |
| **Scenarios** (`/scenarios`) | Saved scenario configurations |
| **Data and audit** (`/data-audit`) | Provenance, validation, exclusions and checksums |
| **Download centre** (`/downloads`) | Data, registries, snapshots, manuscripts and citations |

<table>
<tr>
<td><img src="docs/screenshots/09-research-and-export.jpg" alt="Research studio" /></td>
<td><img src="docs/screenshots/14-methodology.jpg" alt="Methodology" /></td>
</tr>
<tr>
<td align="center"><em>Research studio: one engine, traceable values</em></td>
<td align="center"><em>Methodology: equations and a worked example</em></td>
</tr>
<tr>
<td><img src="docs/screenshots/02-overview-deep-ocean.jpg" alt="Deep Ocean theme" /></td>
<td><img src="docs/screenshots/04-overview-mobile.jpg" alt="Mobile layout" /></td>
</tr>
<tr>
<td align="center"><em>One of 100 complete themes</em></td>
<td align="center"><em>Mobile layout: cards replace wide tables</em></td>
</tr>
</table>

### KHAGOLANVESH Intelligence

The assistant is **deterministic** (`grounded-registry-v1`), not a generative
language model. It answers from the live catalogue, computation profile,
calculation registry and experiment registry. Every answer lists the records it
used, links to them and states its limits. It cannot invent a value or a citation.

See [KHAGOLANVESH Intelligence](docs/KHAGOLANVESH_INTELLIGENCE.md).

---

## Scientific foundation

```
NASA/JPL SBDB + NHATS
        │
        ▼
 validated snapshot  ──  raw payloads + SHA-256
        │
        ▼
 computation engine  ──  formulas, units, assumptions, status
        │
        ├── website values
        ├── research snapshots
        ├── exports and manuscripts
        └── grounded answers
```

### Candidate population

The frozen research baseline uses the NHATS v1.3 query recorded with the
snapshot: `dv = 12 km/s`, `dur = 450 days`, `stay = 8 days`,
`launch = 2020–2045`. It contains 7,234 retrieved records, 7,234 matched,
7,228 eligible and 6 excluded. The snapshot checksum and parameters are stored
with the data.

### Documented calculations

| Calculation | Formula |
|---|---|
| Perihelion distance | `q = a (1 − e)` |
| Aphelion distance | `Q = a (1 + e)` |
| Orbital period | `T = 2π √(a³ / μ☉)`, `μ☉ = 2.959122082855911e-4 AU³/day²` |
| Mean motion | `n = 360 / T` |
| Specific orbital energy | `ε = −μ / (2a)` |
| Diameter from H and albedo | `D = 1329 / √p_V × 10^(−H/5)` km |
| Weighted score | `S_i = Σ_j w_j z_ij` |
| Spearman rank correlation | `ρ = corr(rank(x), rank(y))` |
| Top-k overlap | `|A_k ∩ B_k| / k` |

Min–max normalisation is direction-corrected: benefit criteria keep their
direction, cost criteria are inverted. Weights must be non-negative and sum to
one. Missing values stay `NULL`; a candidate missing an active criterion is
excluded with a recorded reason.

The full registry is available from `GET /api/compute/registry` and in
[docs/CALCULATION_REGISTRY.md](docs/CALCULATION_REGISTRY.md).

### Data sources

| Source | Use | Provenance |
|---|---|---|
| [NASA/JPL SBDB Query API](https://ssd-api.jpl.nasa.gov/doc/sbdb_query.html) | Near-Earth object catalogue, H, albedo, diameter, class | Raw JSON, parameters, retrieval time, checksum |
| [NASA/JPL NHATS API](https://ssd-api.jpl.nasa.gov/doc/nhats.html) | Mission accessibility for the research population | Raw JSON, query, API version, checksum |
| [NASA NeoWs](https://api.nasa.gov/) | Close-approach tracker | Cached response with retrieval time and key mode |

No synthetic production data is used. JPL values are stored as published, and
derived values are labelled as derived.

---

## Research experiments

| ID | Experiment | Status |
|---|---|---|
| **E1** | Accessibility constraints and candidate population | **Frozen** — served from the recorded bundle |
| **E2** | Decision preference and weight sensitivity | **Recomputable** from a stored snapshot |
| **E3** | Monte Carlo uncertainty and robustness | **Recomputable**, seeded |
| **E4** | Pareto optimality and mission trade-offs | **Recomputable** |
| **E5** | Candidate population and dataset-size sensitivity | **Unavailable** — needs two complete acquisitions |
| **E6** | Alternative ranking methods | **Recomputable** |

The platform separates verified original findings, reproduced findings and
supplementary results. It does not claim that an experiment ran when it did not.
See [Research preservation](research/PRESERVATION.md) and
[docs/RESEARCH_SNAPSHOT_SPECIFICATION.md](docs/RESEARCH_SNAPSHOT_SPECIFICATION.md).

---

## Architecture

```mermaid
flowchart LR
    U[Browser<br/>React + TypeScript] -->|/api| F[FastAPI]
    F --> D[(SQLite or PostgreSQL)]
    F --> C[Computation engine<br/>NumPy / SciPy]
    F --> R[Research records<br/>snapshots, runs, manuscripts]
    F --> H[HTTP clients]
    H --> S[NASA/JPL SBDB]
    H --> N[NASA/JPL NHATS]
    H --> W[NASA NeoWs]
    C --> V[Website values]
    C --> R
    R --> E[Exports: CSV, JSON, MD, DOCX, PDF]
```

- The backend performs all numerical work. The frontend is a typed client.
- Snapshot, configuration, seed, versions and input digest are stored with each
  research result.
- Raw payloads and checksums are kept beside the processed data.
- Background jobs write real progress to the database; concurrent duplicate jobs
  are rejected.

Full detail: [System architecture](docs/SYSTEM_ARCHITECTURE.md) and
[Data architecture](docs/DATA_ARCHITECTURE.md).

---

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query |
| Visualisation | Recharts, custom SVG charts, Three.js for the encounter scene |
| Backend | Python 3.12, FastAPI, Pydantic, SQLAlchemy 2 |
| Computation | NumPy, SciPy |
| Documents | python-docx, ReportLab |
| Database | SQLite locally; PostgreSQL supported through `DATABASE_URL` |
| Testing | pytest (backend), Vitest (frontend), TypeScript compiler, browser checks |
| Deployment | Docker, Render (`render.yaml`), health check `/api/health` |

---

## Repository layout

```
.
├── backend/
│   ├── app/
│   │   ├── api/            HTTP routes
│   │   ├── core/           configuration and logging
│   │   ├── database/       engine and session
│   │   ├── models/         SQLAlchemy entities
│   │   ├── resources/      frozen experiment evidence
│   │   ├── schemas/        request validation
│   │   └── services/       acquisition, calculation, research, exports
│   └── tests/              pytest suite
├── frontend/
│   ├── public/             static assets and textures
│   └── src/
│       ├── components/     UI, charts, knowledge tree
│       ├── context/        theme and preference state
│       ├── lib/            typed API client and helpers
│       ├── pages/          one component per workspace
│       └── theme/          100-theme registry and manager
├── docs/                   architecture, science, operations, screenshots
├── research/               preservation record and reproduction guide
├── scripts/                acquisition, processing and validation CLIs
├── .github/                CI, issue templates, pull request template
├── Dockerfile              multi-stage production image
├── render.yaml             Render service definition
└── docker-compose.yml      local container stack
```

The structure follows the actual stack. `backend/` and `frontend/` keep their
existing import roots so the working build and deployment are unchanged.

---

## Install and run

### Requirements

- Python 3.12
- Node.js 20 or 22
- npm

### 1. Backend dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
```

### 2. Frontend build

```bash
cd frontend
npm ci
npm run build
cd ..
```

### 3. Run the full application on one port

```bash
PYTHONPATH=backend ASTRADECISION_DATA_DIR=data \
  .venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 3000
```

Open <http://localhost:3000>. The backend serves the built single-page app at
`/` and the API at `/api`.

The environment prefix `ASTRADECISION_` is retained for deployment
compatibility. The `KHAGOLANVESH_` prefix is also accepted.

### First start

On an empty data directory the service can seed the public catalogue and the
NHATS population. To disable automatic acquisition:

```bash
ASTRADECISION_AUTO_ACQUIRE=0
```

The catalogue page shows the ingest state. A first catalogue ingest takes roughly
10–60 seconds and the site stays usable while it runs.

---

## Configuration

Copy `.env.example` to `.env` for local use. Never commit `.env`.

| Variable | Default | Purpose |
|---|---|---|
| `ASTRADECISION_DATA_DIR` | `./data` | Raw payloads, database and exports |
| `ASTRADECISION_STATIC_DIR` | built frontend | SPA directory served by FastAPI |
| `ASTRADECISION_AUTO_ACQUIRE` | `1` | Seed catalogue and NHATS on first boot |
| `ASTRADECISION_HTTP_TIMEOUT` | `60` | Outbound HTTP timeout in seconds |
| `ASTRADECISION_HTTP_RETRIES` | `4` | Retry count for transient JPL failures |
| `ASTRADECISION_CORS_ORIGINS` | local origins | Comma-separated allowed browser origins |
| `DATABASE_URL` | SQLite in data dir | PostgreSQL connection string |
| `NASA_API_KEY` | `DEMO_KEY` | Raises the NeoWs tracker rate limit |

The browser reads no secret. All API calls are same-origin.

---

## Development

Run the API and the Vite dev server separately:

```bash
# terminal 1
PYTHONPATH=backend ASTRADECISION_DATA_DIR=data \
  .venv/bin/python -m uvicorn app.main:app --reload --port 8000

# terminal 2
cd frontend
npm run dev
```

Vite proxies `/api` to port 8000. The built SPA is only needed for the
single-port local run and for production.

Useful commands:

```bash
cd backend && ../.venv/bin/python -m pytest -q       # backend tests
cd frontend && npx tsc -p tsconfig.json --noEmit      # type check
cd frontend && npm run build                          # production build
cd frontend && npm test                               # frontend unit tests
```

---

## Testing

The final Phase VI audit recorded:

| Check | Result |
|---|---|
| Backend test suite | **232 passed**, 0 failed, 0 skipped |
| Frontend type check | clean |
| Frontend production build | succeeds |
| Browser routes | 25/25 load with an H1 and no console errors |
| Themes | 100/100 applied; minimum body-text contrast 10.31:1 |
| Mobile and tablet | no horizontal overflow on audited routes |
| Scientific checks | orbital values, ranking arithmetic, Pareto, Monte Carlo and snapshot checksum independently reproduced |

Run the suite with:

```bash
cd backend && ../.venv/bin/python -m pytest -q
cd frontend && npx tsc -p tsconfig.json --noEmit && npm run build
```

See [docs/TESTING_REPORT.md](docs/TESTING_REPORT.md) and
[KHAGOLANVESH_FINAL_QUALITY_AUDIT.md](KHAGOLANVESH_FINAL_QUALITY_AUDIT.md).

---

## Deployment

### Docker

```bash
docker build -t khagolanvesh .
docker run --rm -p 8000:8000 -v "$PWD/data:/data" khagolanvesh
```

### Render

`render.yaml` defines the web service, the `/data` disk and the health check.
A push to `main` triggers a build. Set `DATABASE_URL` to a hosted PostgreSQL
database to keep profiles and snapshots across instance replacement.

### Deployment checklist

1. `GET /api/health` returns `status: ok`.
2. `GET /api/catalog/status` reports `has_catalog: true`.
3. `/catalog` and `/learn?object=433` load in a browser.
4. `POST /api/intelligence/ask` returns a grounded answer.
5. Response headers include the content security policy.
6. No console errors appear in the browser.

Details: [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md).

---

## API

Interactive OpenAPI documentation: `/api/docs`.

| Group | Examples |
|---|---|
| Catalogue | `GET /api/catalog/objects`, `GET /api/catalog/objects/{id}`, `GET /api/catalog/export.csv` |
| Computation | `GET /api/compute/registry`, `GET /api/compute/asteroid/{id}` |
| Analysis | `POST /api/analysis/rank`, `/pareto`, `/monte-carlo`, `/sensitivity`, `/compare` |
| Research | `GET/POST /api/research/snapshots`, `POST /api/research/experiments/{key}/run` |
| Knowledge | `GET /api/knowledge/tree/{id}`, `GET /api/knowledge/search?q=` |
| Intelligence | `GET /api/intelligence/meta`, `POST /api/intelligence/ask` |
| Exports | `POST /api/exports`, `GET /api/exports/{uid}/download` |

Full request and response reference:
[docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md).

---

## Reproducibility

A research result is reproducible when its snapshot, configuration and seed are
known.

1. Open **Data and audit** and copy the snapshot UID and checksum.
2. Verify the raw payload checksum.
3. Open the stored snapshot in the research studio and press **Reproduce**; the
   checksum comparison must return identical.
4. Re-send the recorded analysis configuration to the API.
5. Re-run Monte Carlo with the stored seed and simulation count.

The audit reproduced snapshot `668543a9-90ff-4d01-b1b5-c438fc66c2bc` with an
identical checksum. Seeded Monte Carlo runs reproduced exactly; a different seed
produced different frequencies.

See [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md) and
[research/PRESERVATION.md](research/PRESERVATION.md).

---

## Limitations

- **One active NHATS snapshot.** E5 needs two populations and reports itself
  unavailable.
- **Production data can be ephemeral.** SQLite on an instance without persistent
  storage is lost on replacement; use PostgreSQL. The public deployment currently
  has no NHATS population, so mission workspaces require an acquisition run.
- **The assistant is deterministic.** It cannot answer open-ended science
  questions outside its registries.
- **Mission values are JPL's.** The platform does not propagate trajectories or
  design missions.
- **Diameter is often derived.** It is labelled as published, calculated or
  estimated; it is never silently invented.
- **Scores are screening results.** Monte Carlo frequencies are preference
  sensitivity, not physical probability.
- **No accounts or rate limiting.** The platform is public and read-mostly; use a
  proxy limit before heavy public traffic.
- **PDF layout is plain.** It is not a journal typesetting system.

Full list: [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).

---

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first.

- Report bugs and request features with the GitHub issue templates.
- Keep scientific changes traceable; do not replace real data with mock data.
- Add a regression test for every confirmed defect.
- Do not modify the frozen research baseline to make a test pass.
- Run the backend suite and the frontend build before opening a pull request.

---

## Security

Please do not open a public issue for a security problem. Follow
[SECURITY.md](SECURITY.md). The repository contains no credentials; only
`.env.example` is tracked.

---

## Citation

If you use KHAGOLANVESH in research or teaching, cite the software and, where
relevant, the recorded dataset snapshot. A machine-readable record is in
[CITATION.cff](CITATION.cff). The download centre also generates BibTeX, APA and
plain-text citations from the live snapshot.

```bibtex
@software{khagolanvesh_2026,
  title  = {KHAGOLANVESH: Scientific Intelligence Platform for Near-Earth Asteroid Research},
  author = {{KHAGOLANVESH Research Platform}},
  year   = {2026},
  url    = {https://astradecision.onrender.com},
  note   = {Calculations reproducible from recorded snapshots, weights, normalisation and seeds.}
}
```

---

## License

MIT License. See [LICENSE](LICENSE). The license text and copyright line are
unchanged from the original repository.

---

<div align="center">

**KHAGOLANVESH — explore the cosmos, understand the science.**

</div>
