# Phase V — Regression testing report

## Automated results

| Check | Command | Result |
|---|---|---|
| Backend suite | `cd backend && ../.venv_research/bin/python -m pytest -q` | **216 passed**, 1 warning, 52 s |
| Phase V knowledge tests | `pytest tests/test_knowledge.py -q` | **14 passed** |
| TypeScript | `npx tsc -p tsconfig.json --noEmit` | exit 0, no output |
| Production build | `npm run build` | success, 18.9 s |
| CSS bundle | build output | 41.92 kB (8.94 kB gzip) |
| JS bundle | build output | 1,919.42 kB (519.44 kB gzip) |

The suite grew from 202 tests at the end of Phase IV to 216. The 14 new tests
cover concepts, tree structure, tree values against the profile, NHATS scoring,
search groups, real asteroid destinations and rejection of short queries.

## What the new tests prove

- The concept registry has at least 30 documented terms with plain text,
  technical text, source and page.
- The tree for 433 has the six expected branches.
- Eccentricity is 0.2229 (Verified) and its level-3 children include the
  definition and the formula `q = a (1 - e)`.
- The tree's orbital period equals the computation profile's orbital period.
- A NHATS object reaches a composite score between 0 and 1.
- Search finds concepts, pages, experiments, calculations and real asteroid
  paths.
- Unknown concepts and objects return 404.

## Browser checks performed

- Welcome page rendered with the full entry set, three steps and six explained
  terms. Screenshot: `files/phase5-home.png`.
- Theme gallery rendered all 100 themes with family and mode filters. Screenshot:
  `files/phase5-themes.png`.
- Selecting "Editorial Observatory Night" changed the document theme, the
  `dark` class, the background and text tokens live. Screenshot:
  `files/phase5-theme-dark.png`.
- Knowledge tree for 433: 66 nodes, six branches, expand and select worked.
  Eccentricity showed 0.2229 Verified, its plain meaning, formula and source.
  Screenshots: `files/phase5-learn.png`, `files/phase5-eccentricity.png`.
- Unified search for "eccentricity" returned the concept and the knowledge-tree
  destination. Screenshot: `files/phase5-search.png`.

## Not tested

- Every theme on every page.
- Exports, saved scenarios and manuscripts in this phase (unchanged code, but
  not re-run end to end in the browser).
- Production deployment at the time of writing. The Phase IV production checks
  remain the last verified deployment evidence.
- Load and stress behaviour with the full 433k-object catalogue.

## Preservation comparison

No calculation module, registry entry, experiment definition, snapshot schema
or export function was modified. The diff adds new files and edits the theme
registry, theme manager, theme selector, context, shell, routes and CSS. The
Phase IV numerical baseline (q 1.1330118, Q 1.7829882, T 643.035149387, D 16.84
Verified) is still produced by the same functions and is asserted in tests.
