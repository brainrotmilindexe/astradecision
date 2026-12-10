# Phase V — Information architecture

## Principle

Simple outside, deep inside. The homepage answers three questions. Every other
page keeps its full scientific workspace and adds a plain introduction plus an
optional deeper explanation.

## Entry layer

| Route | Purpose |
|---|---|
| `/` | Welcome page: what ASTRADECISION is, four entry points, a three-step start, six explained terms. |
| `/learn` | Interactive knowledge tree and the concept index (39 terms). |
| `/search` | Unified search across concepts, asteroids, calculations, experiments and pages. |
| `/themes` | Gallery of all 100 visual themes with filters and previews. |

The full workspace is unchanged and one click away at `/overview`. The old
`/overview` address still works, and the previous default is now an explicit
button on the homepage.

## Navigation

A new "Start here" group sits above the existing groups. The other five groups
(Near-Earth objects, Mission intelligence, Analysis, Research, Operations) and
all 19 original routes are unchanged. The header search now searches the whole
knowledge system instead of only designations.

## Three levels of information

Every node in the knowledge tree and every explained term carries a level:

1. **Level 1 — Understand.** One plain sentence: what this is and why it matters.
2. **Level 2 — Explore.** The branch, the value on record, its unit and status.
3. **Level 3 — Scientific detail.** Technical definition, formula, source,
   assumptions, validation status and links to the full computation profile.

The levels are views over one record, not three copies of the data. The tree
reads `provenance.build_profile`, which is the same function the research
studio uses for its computation profiles and snapshots. No tree value is
computed in the frontend.

## Progressive disclosure

- The tree starts with its root expanded and all branches closed.
- The homepage shows one plain paragraph per section, not the full methodology.
- Contextual `Explain` controls reveal a term in place: plain meaning,
  technical definition, formula, source and a link to the full explanation.
- Every result keeps a path to the complete advanced workspace.

## Preservation

No route, dataset, calculation, experiment, snapshot, export or visualisation
was removed. The new pages are additive. See
`PHASE_V_PRESERVATION_VERIFICATION.md`.
