# KHAGOLANVESH — capability status

This is an honest matrix for the transformation request. It separates what is
implemented and tested from what is partial, blocked or not built.

## Implemented and tested

| Capability | Evidence |
|---|---|
| Product rebrand: name, wordmark, Sanskrit line, title, description, favicon, footer, API title, README | Code and build; browser check |
| Interactive knowledge tree connected to the computation profile | `/learn`, 14 tests, tree values compared with the profile |
| Contextual explanations and glossary (39 terms) | `/learn`, `/glossary`, `/api/knowledge/concepts` |
| Unified search over concepts, asteroids, calculations, experiments and pages | `/search`, tests |
| 100 complete visual themes, fair automatic rotation, saved preference, gallery | `/themes`, registry guard, browser checks |
| Three explanation levels (Understand, Explore, Scientific detail) | Tree node levels and mode-aware answers |
| Grounded intelligence assistant with citations and data-used panel | `/intelligence`, 10 tests |
| Research studio with 9 calculations, provenance, snapshots, checksum reproduction | Phase IV tests and production checks |
| Manuscript generation with claim verification and MD/DOCX/PDF/JSON export | Phase IV tests |
| Experiments E1–E6 with real status, including E5 unavailable | Registry and research studio |
| Pareto, sensitivity, Monte Carlo, statistics, comparison APIs | Analysis tests |
| Download centre with real catalogue CSV, registry, methodology, snapshots, manuscripts, citations and API reference | `/downloads`, endpoints |
| Data provenance and dataset audit | `/data-audit`, `/api/data/audit` |
| 100-theme gallery and theme controls | `/themes` |

## Implemented but not fully tested

| Capability | Gap |
|---|---|
| Intelligence answers for every asteroid and concept | Tested on representative cases; not every record |
| Download centre with an active NHATS dataset | Tested on catalogue; manuscript links depend on a generated paper |
| Theme readability | Token-based contrast design; no automated audit of all 100 themes |
| Mobile layouts for new pages | Vertical tree and responsive grids; not visually checked on a device |
| Knowledge tree for NHATS candidates | Tested in the suite with a dataset fixture; production currently has no NHATS data |

## Partially implemented

| Capability | What exists | What is missing |
|---|---|---|
| Research claim auditor | Manuscript claim verification blocks approval when a claim no longer matches the snapshot | A standalone report page that audits arbitrary text |
| Experiment comparison laboratory | Existing runs, Pareto and sensitivity comparisons | A single side-by-side experiment-version page |
| Reproducibility centre | Snapshot checksum and reproduce endpoint | A dedicated UI page (available inside the research studio) |
| Saved investigations | Comparison selection is persisted; conversations persist | Named, server-side investigation library |
| Dataset change monitor | Provenance, checksums and snapshot comparison | Automatic diff alerts and an approval workflow |
| Research history and version comparison | Snapshot and manuscript versions exist | A version-diff view |
| 3D orbit visualisation | 2D orbit workspace and population charts | An interactive 3D camera |
| Physical characteristics explorer | Catalogue H, albedo, diameter; rotation and spectral fields are not ingested | Rotation period, spectral class and composition sources |
| Guided research journeys | Homepage three-step guide | Multi-step in-app tour |
| Citation export | BibTeX, APA and plain text on `/downloads` | DOI registration |
| Research presentation mode | Clean pages and exports | A projector mode |

## Blocked

| Capability | Reason |
|---|---|
| E5 execution on production | Needs two complete acquisitions; the deployment holds one |
| Live NHATS research on the free deployment | Ephemeral SQLite and no acquisition run after restart |
| A generative AI assistant | No model provider or key is configured. The implemented assistant is intentionally deterministic |

## Not implemented

- Repository rename was completed in Phase VIII. The live host keeps
  `astradecision.onrender.com` so existing links continue to work.
- DOI minting and journal submission.
- Multi-user accounts, roles and private investigation sharing.
- Automatic ingestion of rotation periods, spectral classes and composition.
- A 3D orbital renderer.
- A standalone claim-auditor page for pasted text.
- A server-side saved-investigation library.

## Test status

See `docs/PHASE_V_REGRESSION_REPORT.md` and the final run recorded in the
delivery message. No claim is made that every route, every theme and every
scientific record was tested. The scope above is the tested scope.

## Current test status (Phase VII)

- Backend: **232 passed**, 0 failed, 0 skipped.
- Frontend: 20 unit tests passed; type check clean; production build
  succeeds.
- Browser: 25/25 routes loaded with an H1 and no console errors; 100/100
  themes applied; minimum body-text contrast 10.31:1; no horizontal
  overflow on audited mobile routes.
- Scientific: orbital values, ranking arithmetic, Pareto, Monte Carlo and
  snapshot checksum were independently reproduced.

The capability rows above remain the tested scope. Production currently
has no NHATS population.
