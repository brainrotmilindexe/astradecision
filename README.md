# KHAGOLANVESH

### खगोलान्वेष

**Explore the cosmos. Understand the science.**

KHAGOLANVESH is a scientific intelligence platform for near-Earth asteroid
exploration, orbital analysis, reproducible research and mission-target
decision support. It runs at **https://astradecision.onrender.com** and uses
NASA/JPL NHATS and SBDB data.

---

## The Meaning Behind KHAGOLANVESH

### The name

**KHAGOLANVESH** is a Sanskrit-inspired name created for this platform. It is
not a classical Sanskrit compound and is not claimed to be one. It joins two
Sanskrit ideas:

- **खगोल (Khagola)** — the celestial sphere, the astronomical realm, the cosmos.
- **अन्वेषण (Anveṣaṇa)** — exploration, investigation, inquiry, the search for
  understanding.

### Transliteration and pronunciation

| Form | Text |
|---|---|
| Devanagari | खगोलान्वेष |
| Latin transliteration | Khagolānveṣa |
| Brand spelling | KHAGOLANVESH |
| Approximate pronunciation | khuh-GOH-laan-vesh |

The joining vowel is lengthened in the brand form. The final sound is "sh",
as in "shanti".

### Why this name

Asteroid science is not only a catalogue of objects. It is a chain of
investigation: observe an object, measure its properties, derive what the
measurements support, test how the conclusions respond to different
assumptions, and publish evidence that another researcher can reproduce.

The name carries both halves of that work. **Khagola** is the subject: the
celestial sphere and the bodies in it. **Anveṣaṇa** is the method: systematic
inquiry rather than passive display. Together they describe a platform that
helps a person move from a simple question — *what is this asteroid?* — to a
traceable scientific answer.

### Scientific mission

1. Make asteroid data understandable without weakening it.
2. Keep every derived value tied to its source, formula and validation status.
3. Make research experiments reproducible from a recorded snapshot.
4. Help users compare mission targets without confusing a preference score
   with mission feasibility.
5. Explain the limits of the data as clearly as the results.

### Long-term vision

KHAGOLANVESH aims to become a complete research environment in which a
beginner, an astronomy enthusiast, an engineering student and a researcher use
the same verified records: to discover, understand, investigate, compare,
verify and communicate scientific knowledge about near-Earth objects.

---

## What the platform does

### Exploration

- **NEO catalogue** — browse SBDB near-Earth objects, filter by group, size and
  PHA status, open an object record and export the filtered catalogue as CSV.
- **Orbit workspace** — draw and compare real orbits in two and three
  dimensions, with the orbital elements and their meanings.
- **Asteroid explorer** — search NHATS candidates and inspect their physical,
  orbital and accessibility records.
- **Relationship explorer** — compare properties across the population.
- **NEO tracker** — watch documented close approaches. A close approach is not
  an impact probability.

### Understanding

- **Knowledge tree** (`/learn`) — a branching explanation built from the real
  computation profile. Identity, orbit, physical properties, accessibility,
  analysis and research evidence. Each branch reaches the definition, formula,
  value, unit, status and source.
- **Glossary** (`/glossary`) — 39 documented terms with plain meaning,
  technical definition, formula and source.
- **Unified search** (`/search`) — asteroids, concepts, calculations,
  experiments and pages, with real destinations.
- **Contextual explanations** — select a technical term to open its meaning in
  place.

### Research

- **Research studio** (`/research-studio`) — nine documented calculations,
  per-asteroid computation profiles, batch computation, append-only provenance,
  research snapshots, checksum reproduction and manuscript generation with
  claim verification.
- **Experiments E1–E6** — accessibility constraints, weight sensitivity, Monte
  Carlo robustness, Pareto trade-offs, population sensitivity and alternative
  ranking methods. Each reports its real status; E5 is unavailable with one
  active dataset and says so.
- **Decision tools** — mission profile lab, trade-offs and Pareto, robustness
  lab, candidate comparison and scenario workspace.
- **Download centre** (`/downloads`) — catalogue CSV, calculation registry,
  methodology, snapshot JSON, manuscript exports (MD, DOCX, PDF, JSON),
  citations and an API reference.
- **Data and audit** — dataset provenance, validation and source health.

### KHAGOLANVESH Intelligence

`/intelligence` is a grounded scientific guide. It answers from the live
catalogue, the computation profile, the calculation registry and the experiment
registry. Every answer lists the records it used and links to them. It offers
three modes: Simple, Scientific and Research.

This assistant is **deterministic and evidence-linked**. It does not use a
generative language model, so it cannot invent a value, a citation or an
experiment result. When it cannot answer, it says so. See
`docs/KHAGOLANVESH_INTELLIGENCE.md` for the contract and its limits.

### Visual system

Exactly **100 complete themes** in 20 documented families with five light
models each. Every theme defines surfaces, text hierarchy, accents, semantic
colours, chart palette, typography, radius and depth. A fresh session receives
the next theme in a fair rotation that skips the last 12. A saved preference
overrides automatic selection. The gallery is at `/themes`.

---

## Scientific method and integrity

```
SOURCE DATA → VALIDATED INPUTS → CALCULATIONS → EXPERIMENTS
→ VERIFIED RESULTS → WEBSITE, EXPORT AND MANUSCRIPT
```

- One computation engine serves the website, the exports and the paper.
- Every derived value records its inputs, formula, units, assumptions, version
  and validation status.
- The website and the manuscript read the same snapshot records.
- No value is manufactured when an input is missing. The interface shows
  *not available*, *insufficient inputs* or *not applicable*.
- Delta-v and mission duration are trajectory-specific NHATS values. They are
  never inferred from orbital elements.
- Monte Carlo frequencies describe preference sensitivity, not physical
  probability.
- A composite score is a screening result. It does not establish mission
  feasibility or mission success.

### Documented calculations

| Calculation | Formula |
|---|---|
| Perihelion distance | `q = a (1 - e)` |
| Aphelion distance | `Q = a (1 + e)` |
| Orbital period | `T = 2π√(a³/μ☉)`, μ☉ = 2.959122082855911e-4 AU³/day² |
| Mean motion | `n = 360 / T` |
| Specific orbital energy | `ε = -μ / (2a)` |
| Diameter from H and albedo | `D = 1329 / √pV × 10^(-H/5)` |
| Weighted score | `S_i = Σ_j w_j z_ij` |
| Spearman rank correlation | `ρ = corr(rank(x), rank(y))` |
| Top-k overlap | `|A_k ∩ B_k| / k` |

Full registry: `GET /api/compute/registry`.

---

## Architecture

- **Backend** — FastAPI, SQLAlchemy, SQLite (local) or PostgreSQL (deployed),
  NumPy/SciPy for computation, python-docx and ReportLab for documents.
- **Frontend** — React 18, TypeScript, Vite, Tailwind CSS, React Router,
  TanStack Query, custom SVG charts.
- **Data** — NASA/JPL SBDB Query API and NASA/JPL NHATS. No synthetic
  production data.
- **Research records** — append-only calculation records and immutable research
  snapshots with SHA-256 checksums.

Key paths:

```
backend/app/services/     calculations, provenance, research_data, paper, knowledge, intelligence
backend/app/api/          catalog, data, analysis, research, knowledge, intelligence, exports
frontend/src/pages/       Home, Catalog, Orbits, Learn, ResearchStudio, Intelligence, Downloads
frontend/src/theme/       100-theme registry and manager
docs/                     methodology, architecture, reports
```

---

## Install and run

```bash
python3 -m venv .venv_research
.venv_research/bin/pip install -r backend/requirements.txt

cd frontend && npm ci && npm run build && cd ..

PYTHONPATH=backend ASTRADECISION_DATA_DIR=data \
  .venv_research/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 3000
```

The built single-page application is served by the backend. The environment
variable name remains `ASTRADECISION_DATA_DIR` for deployment compatibility.

### Tests

```bash
cd backend && ../.venv_research/bin/python -m pytest -q
cd frontend && npx tsc -p tsconfig.json --noEmit && npm run build
```

Current result: see `docs/KHAGOLANVESH_STATUS.md`.

### Deployment

`render.yaml` and `Dockerfile` define the Render service. The repository name
and deployed host remain `astradecision` for link stability; the product name
is KHAGOLANVESH.

---

## API

Interactive OpenAPI documentation is available at `/api/docs`. A short
reference is in `docs/API_DOCUMENTATION.md` and on `/downloads`.

Main groups: `/api/catalog`, `/api/data`, `/api/analysis`, `/api/compute`,
`/api/knowledge`, `/api/intelligence`, `/api/research`, `/api/exports`.

---

## Scientific limitations

- The current deployment can hold one active NHATS dataset. E5 needs two and
  reports itself unavailable.
- Estimated diameters are not measurements. The record states whether a
  diameter is published, calculated or estimated.
- Rotation period, spectral class and composition are only shown when the
  source provides them. The catalogue does not yet ingest all of them.
- The free Render instance has ephemeral storage. A restart can clear the
  database until the pipeline runs again.
- The journal PDF uses a plain layout and does not embed figures.
- Monte Carlo output is preference sensitivity, not impact or mission risk.

---

## Repository and naming

The product name is KHAGOLANVESH. The GitHub repository and deployed host keep
the `astradecision` identifier so existing links, deployments and integrations
do not break. A repository rename is not part of this change.

---

## Documentation

- `docs/PHASE_V_INFORMATION_ARCHITECTURE.md` — entry layer and three levels
- `docs/PHASE_V_KNOWLEDGE_SYSTEM.md` — tree and concept registry
- `docs/PHASE_V_THEME_SYSTEM.md` — 100-theme system
- `docs/KHAGOLANVESH_INTELLIGENCE.md` — assistant contract and limits
- `docs/KHAGOLANVESH_STATUS.md` — implemented, partial and missing capabilities
- `docs/SCIENTIFIC_METHODOLOGY.md`, `docs/CALCULATION_REGISTRY.md`
- `docs/PHASE_IV_*`, `docs/PHASE_V_*` — research engine and QA reports

## Acknowledgements

NASA/JPL CNEOS for NHATS and SBDB, the Small-Body Database documentation, and
the open-source Python and JavaScript communities. The platform is an
independent research tool; it is not affiliated with or endorsed by NASA.

**KHAGOLANVESH — explore the cosmos, understand the science.**
