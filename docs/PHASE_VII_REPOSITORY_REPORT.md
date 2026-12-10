# Phase VII — repository transformation report

Date: 2026-12-10
Repository: `brainrotmilindexe/astradecision`
Product: KHAGOLANVESH (खगोलान्वेष)

## 1. Audit

The audit covered the working tree, the remote tree, the documentation set, the
deployment configuration and the tracked environment files.

Findings:

- The stack is already organised as `backend/` (FastAPI, computation, data),
  `frontend/` (React/TypeScript SPA), `docs/`, `scripts/` and root deployment
  files. This matches the real architecture, so no code directories were moved.
- Six lowercase documents (`api.md`, `architecture.md`, `data-sources.md`,
  `limitations.md`, `methodology.md`, `reproducibility.md`) duplicated canonical
  documents and had drifted: 144 tests, PDF "not implemented", the 629-object
  `dv=6` population. They were removed; canonical documents cover the content.
- Four `apply-*.yml` workflows were one-shot patch appliers triggered by every
  push to `main`. They had already done their work and would run again on each
  push. They were removed.
- Local untracked items (`data/`, `files/`, logs, research zip, `.venv_research`)
  are ignored and were not committed.
- No code moves were needed, so imports, Vite proxies, Docker paths and Render
  configuration are unchanged.

## 2. Structure

The final structure is described in the README. New areas:

- `research/` — preservation record and reproduction commands.
- `docs/images/` — fresh screenshots used by the README.
- `docs/README.md` — documentation index grouped by architecture, science,
  research, operations and history.
- `.github/ISSUE_TEMPLATE/` and `.github/PULL_REQUEST_TEMPLATE.md`.
- `.github/workflows/ci.yml` and `.github/dependabot.yml`.

No empty directory was added. No file was duplicated.

## 3. Identity

- README, documentation index, citation, changelog, contribution and security
  documents use KHAGOLANVESH and खगोलान्वेष.
- The repository, Python package, Docker service, Render service, data variable
  prefix and host keep `astradecision`. This preserves links and the Render
  integration. A repository rename would change the canonical URL and needs
  explicit authorisation; it was not done.
- Historical ASTRADECISION references remain where they explain the original
  release, the deployment identifier or the research lineage.
- Environment variables accept both prefixes; the legacy name wins.
- The frontend package name is now `khagolanvesh-frontend`.

## 4. Research preservation

| Item | State |
|---|---|
| NHATS v1.3 frozen baseline | Unchanged: 7,234 retrieved, 7,228 eligible, 6 excluded, checksum `b75ea63a…8aca5` |
| E1 evidence file | Unchanged |
| E1–E6 records | Unchanged; status table kept |
| Calculation registry | Unchanged; nine calculations |
| Seeds and configurations | Unchanged |
| Verified/exploratory distinction | Unchanged and restated |
| Original limitations | Kept and extended with deployment facts |

No scientific conclusion was edited. No new result is claimed. E5 stays
unavailable.

## 5. Security and hygiene

- Tracked secret scan (`rg` over backend, frontend source, docs, scripts,
  `.github`, deployment files): only variable names, `DEMO_KEY` and examples were
  found. No credential, token or private key is tracked.
- Only `.env.example` is tracked; `.env` is ignored. Local `data/`, logs, exports,
  `node_modules`, `dist` and the research zip are ignored.
- The old one-shot workflows with `contents: write` were removed, reducing the
  workflow attack surface.
- CI uses read-only permissions.
- Dependabot covers pip, npm, Docker and Actions monthly.
- Residual risks: no accounts or rate limiting, and dependency advisories are not
  a merge gate. Both are documented.

## 6. CI

`.github/workflows/ci.yml` runs on pull requests, pushes to `main` and manual
dispatch:

1. backend: Python 3.12, install requirements, `pytest -q` with acquisition
   disabled;
2. frontend: Node 20, `npm ci`, `tsc --noEmit`, `npm test`, `npm run build`, then
   upload the build artefact.

No redundant deployment workflow was added; Render already builds from `main`.

## 7. Verification

Run on the final tree before commit:

| Check | Result |
|---|---|
| Backend tests | **232 passed** in 73.25 s |
| TypeScript type check | clean |
| Production build | succeeds |
| Snapshot checksum reproduction | identical (Phase VI audit, unchanged code) |
| Production health | see deployment continuity note |

## 8. Deployment continuity

- `render.yaml`, `Dockerfile`, `docker-compose.yml` and `DATABASE_URL` handling are
  unchanged.
- Environment names, health path `/api/health`, disk mount `/data` and static
  serving are unchanged.
- The only metadata change is the frontend package name, which does not affect
  the build output path.
- The public deployment keeps the same URL and service name.

## 9. Remaining limitations

- Production has no NHATS population; mission workspaces need an acquisition.
- SQLite on an instance without persistent storage is ephemeral.
- E5 needs two acquisitions.
- Browser checks are not yet a committed Playwright suite.
- The assistant is deterministic and cannot answer outside its registries.
- No rate limiting.
- GitHub social preview cannot be uploaded through the API; the image
  `docs/images/social-preview.jpg` is provided for manual selection in repository
  settings.
