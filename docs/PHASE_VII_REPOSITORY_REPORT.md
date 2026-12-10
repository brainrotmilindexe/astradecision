# Phase VII — repository transformation report

Date: 2026-12-10
Repository: `brainrotmilindexe/astradecision` (renamed to `khagolanvesh` in Phase VIII)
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
- Four `apply-*.yml` workflows from earlier phases were one-shot patch appliers
  triggered by every push to `main`. They had already done their work. They were
  removed, and the two Phase VII one-shot workflows deleted themselves after use.
- Local untracked items (`data/`, `files/`, logs, research zip, `.venv_research`)
  are ignored and were not committed.
- No code moves were needed, so imports, Vite proxies, Docker paths and Render
  configuration are unchanged.

## 2. Structure

The final structure is described in the README. New areas:

- `research/` — preservation record and reproduction commands.
- `docs/README.md` — documentation index grouped by architecture, science,
  research, operations and history.
- `.github/ISSUE_TEMPLATE/` and `.github/PULL_REQUEST_TEMPLATE.md`.
- `.github/workflows/ci.yml` and `.github/dependabot.yml`.
- `docs/screenshots/` already held real platform captures from Phase V; the
  README now uses them. No duplicate image set was added.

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
- Repository description, homepage and topics were updated through the GitHub
  API.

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
unavailable. Dataset-dependent tests now skip, rather than fail, when no real
snapshot is loaded; with the full local dataset the suite still records 232
passed.

## 5. Security and hygiene

- Tracked secret scan (`rg` over backend, frontend source, docs, scripts,
  `.github`, deployment files): only variable names, `DEMO_KEY` and examples were
  found. No credential, token or private key is tracked.
- Only `.env.example` is tracked; `.env` is ignored. Local `data/`, logs, exports,
  `node_modules`, `dist` and the research zip are ignored.
- The old one-shot workflows with `contents: write` were removed, reducing the
  workflow attack surface.
- CI uses read-only permissions.
- Dependabot is configured for grouped minor and patch updates, monthly, with
  major versions ignored. The initial ungrouped major-update pull requests were
  closed so they do not sit unvetted.
- Residual risks: no accounts or rate limiting, and dependency advisories are not
  a merge gate. Both are documented.

## 6. CI

`.github/workflows/ci.yml` runs on pull requests, pushes to `main` and manual
dispatch:

1. backend: Python 3.12, install requirements, `pytest -q` with acquisition
   disabled;
2. frontend: Node 20, `npm ci`, `tsc --noEmit`, `npm test`, `npm run build`, then
   upload the build artefact.

Both jobs pass on `main`. The backend job reports 170 passed and 57 skipped on a
clean checkout with no dataset; with the full local dataset the suite reports 232
passed. No redundant deployment workflow was added; Render already builds from
`main`.

## 7. Verification

| Check | Result |
|---|---|
| Backend tests (full local dataset) | **232 passed** in 73.25 s |
| Backend CI (no dataset) | 170 passed, 57 skipped |
| TypeScript type check | clean locally and in CI |
| Production build | succeeds locally and in CI |
| Snapshot checksum reproduction | identical (Phase VI audit, unchanged code) |
| CI workflow | both jobs pass on `main` |

## 8. Deployment continuity

- `render.yaml`, `Dockerfile`, `docker-compose.yml` and `DATABASE_URL` handling are
  unchanged.
- Environment names, health path `/api/health`, disk mount `/data` and static
  serving are unchanged.
- The only metadata change is the frontend package name, which does not affect
  the build output path.
- The public deployment keeps the same URL and service name. `/api/health`
  returns `status: ok` and the catalogue re-ingests after each redeploy because
  the instance does not use PostgreSQL.

## 9. Remaining limitations

- Production re-ingests the catalogue on redeploy and has no NHATS population;
  mission workspaces need an acquisition, and PostgreSQL is needed for durable
  research records.
- E5 needs two acquisitions.
- Browser checks are not yet a committed Playwright suite.
- The assistant is deterministic and cannot answer outside its registries.
- No rate limiting.
- GitHub social preview cannot be uploaded through the API; it can be selected
  manually in repository settings.
- Documented counts in older Phase IV and Phase V reports are historical; the
  current sources are the README, the Phase VI audit and this report.
