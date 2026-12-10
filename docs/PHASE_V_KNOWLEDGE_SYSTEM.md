# Phase V — Interactive knowledge tree

## Where the values come from

`backend/app/services/knowledge.py` builds the tree from
`provenance.build_profile(db, identifier)`. That profile is also used by the
computation-profile API, the research studio and the snapshot writer. The tree
copies values; it computes none. A test asserts that the tree's orbital period
equals the profile's orbital period for the same object.

## Structure

```
Asteroid
├── Identity             designation, SPK-ID, name, class, published diameter
├── Orbit                q, eccentricity, Q, period, mean motion, energy, group check
├── Physical properties  H, albedo, diameter with derivation status
├── Mission accessibility delta-v, duration and the opportunity note
├── Astredecision analysis composite score, rank, weights, contributions
└── Research evidence    computation profile, snapshots, audit
```

Each node carries: `id`, `label`, `level` (1–3), `summary`, `value`, `unit`,
`status`, `detail`, `formula`, `source`, `concept_id`, `links` and `children`.

Opening "Eccentricity" reveals four level-3 children: what it means, the
mathematical definition `q = a (1 - e)`, the value for this asteroid with its
validation status, and the source. The same pattern serves delta-v, the
composite score and every other explained quantity.

## API

| Endpoint | Returns |
|---|---|
| `GET /api/knowledge/concepts` | 39 explained terms: plain, technical, formula, source, page. |
| `GET /api/knowledge/concepts/{id}` | One term, or 404. |
| `GET /api/knowledge/pages` | Page registry used by search. |
| `GET /api/knowledge/tree/{identifier}` | Full tree for a catalogue or NHATS object, or 404. |
| `GET /api/knowledge/search?q=` | Grouped results with real destinations. |

## Interactions

- Expand and collapse, with smooth chevrons and nested branches.
- Expand all and collapse all.
- Search inside the tree: ancestors of a match stay visible and expand.
- Breadcrumbs from the root to the selected node; "Back" restores the previous
  selection (last 25 steps).
- Selected branch highlight and level badge.
- Keyboard: every row is a button; Tab reaches it, Enter or Space opens it,
  ArrowRight expands, ArrowLeft collapses. The tree is a vertical list at every
  screen size, so mobile never gets a wide horizontal map.
- Related links: asteroid record, computation profile, methodology, audit.

## Limits

- The tree is built per request. It is not cached, so a large NHATS object can
  take about a second.
- Concept text is curated from the documented calculation registry. It does not
  replace the registry, and numerical values are never stored in the glossary.
- The tree supports catalogue objects and NHATS candidates. If the deployment
  has no NHATS data, the accessibility and analysis branches say so.
