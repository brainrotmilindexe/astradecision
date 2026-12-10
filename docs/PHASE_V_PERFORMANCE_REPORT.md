# Phase V — Performance report

## Design choices that protect speed

- **Theme library is data, not assets.** All 100 themes live in one module and
  are applied by writing about 35 CSS custom properties. There are no 100
  stylesheets, no 100 images and no font downloads per theme. Theme families
  reuse system and already-loaded font stacks.
- **Tree loads on demand.** The tree is fetched only when an identifier is
  submitted. Branches render only when expanded. "Expand all" is a user action,
  not the default. Search inside the tree is a local filter over the already
  loaded nodes.
- **Search is bounded.** The asteroid lookup is limited to 8 rows (configurable
  up to 25). Concepts and calculations are in-memory registries. No full-table
  scan is returned to the client.
- **Gallery is one page of tokens.** Each card draws its preview from the theme
  object; it does not load a screenshot or a separate stylesheet.
- **Page code is split by route at the bundler level.** All new pages are
  separate route modules.

## Measurements from this build

| Item | Value |
|---|---|
| CSS bundle | 41.92 kB (8.94 kB gzip) |
| JS bundle | 1,919.42 kB (519.44 kB gzip) |
| Frontend build time | 18.9 s |
| Backend suite | 216 tests in 52 s |
| Knowledge tree, 433 Eros | 66 nodes, served from the computation profile |
| Concept registry | 39 entries |
| Theme registry | 100 entries, 20 families × 5 light models |

## Not measured

- No timing benchmark of theme application, tree rendering or search latency was
  run under controlled conditions.
- No load test with the full catalogue.
- No Lighthouse or Core Web Vitals run.
- The JS bundle warning above 500 kB predates this phase; no code-splitting
  beyond route modules was added.

## Honest status

The implementation avoids the obvious performance traps: no 100 stylesheet
loads, no pre-expanded tree, no unbounded search results. The remaining risk is
the single large application chunk. It was not split in this phase.
