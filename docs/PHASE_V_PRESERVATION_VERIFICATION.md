# Phase V — Preservation verification

## Rule applied

This phase adds explanation layers. It does not replace science. No dataset,
calculation, experiment, snapshot, export, API integration or existing page was
removed. No numerical result was changed to simplify a view.

## Inventory and status

| Phase I–IV capability | Location | Status in Phase V |
|---|---|---|
| SBDB catalogue ingestion and storage | `backend/app/services/neo_catalog.py` | unchanged |
| NHATS ingestion and snapshots | `pipeline`, `analysis`, `models` | unchanged |
| Ranking, normalisation, weights | `math_engine.py` | unchanged |
| Sensitivity, Monte Carlo, Pareto | `math_engine.py`, `routes_analysis.py` | unchanged |
| Nine documented calculations | `calculations.py` | unchanged |
| Provenance records and profiles | `provenance.py` | unchanged (read by the tree) |
| Research snapshots and checksums | `research_data.py` | unchanged |
| Manuscript generator and claim checks | `paper.py` | unchanged |
| MD/DOCX/PDF export | `document_export.py` | unchanged |
| SVG figures | `figures.py` | unchanged |
| Research API | `routes_research.py` | unchanged |
| All 19 original routes | `App.tsx`, `Shell.tsx` | kept; four routes added |
| Existing charts and tables | `components/charts`, pages | unchanged |

The only shared files edited are the theme registry, theme manager, theme
selector, application context, shell navigation, router and CSS. Those files
control presentation and navigation, not science.

## Numerical baseline

The Phase IV values still hold and are asserted by the suite:

- perihelion q = 1.1330118 AU (Calculated, agrees with published 1.13)
- aphelion Q = 1.7829882 AU
- orbital period T = 643.035149387 days
- diameter D = 16.84 km, Verified from published H and albedo

Rules preserved:

- Delta-v and duration come from NHATS opportunities, never from orbital
  elements.
- Minimum-delta-v and minimum-duration opportunities are never mixed.
- Missing albedo gives no diameter; assumed albedo is labelled Estimated.
- Monte Carlo frequencies are preference sensitivity, not physical probability.

## Evidence

- Backend suite: 216 passed, including the Phase IV computation tests.
- `test_tree_values_equal_the_computation_profile` compares tree and profile
  directly.
- The build succeeds; the gallery contains exactly 100 themes (the registry
  throws otherwise).

## Limits

The verification is test- and code-based. A full before-and-after comparison of
every saved snapshot in production was not run in this phase. Production data
is ephemeral on the free tier.
