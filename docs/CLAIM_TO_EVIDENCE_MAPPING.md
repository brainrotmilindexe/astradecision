# Claim-to-Evidence Mapping

## Purpose

Every numerical statement in a generated manuscript is registered when the
manuscript is built. The record says where the number came from, in which
snapshot, from which calculation. A reader, reviewer or auditor can follow any
sentence back to the stored evidence.

## Claim record

| Field | Meaning |
|---|---|
| `id` | claim identifier, `C01`, `C02`, … |
| `section` | manuscript section where the statement appears |
| `label` | what the number describes |
| `path` | dotted path into `research_snapshots.outputs` |
| `value` | exact stored value (not the rounded display text) |
| `formatted` | display string used in the manuscript |
| `unit` | unit of the value |
| `calculation_id` | calculation that produced it, when applicable |
| `snapshot_uid` | snapshot the value was read from |
| `dataset_uid` | source dataset snapshot |
| `status` | `available` or `unavailable` |

## Examples from a verified manuscript

| Claim | Section | Path | Value | Calculation |
|---|---|---|---|---|
| C01 | Abstract | `population.ranked` | 7,228 | `analysis.weighted_score` |
| C02 | Abstract | `population.pareto_count` | 68 | `analysis.weighted_score` |
| C05 | Abstract | `ranking.top.0.score` | 0.560337 | `analysis.weighted_score` |
| C06 | Abstract | `monte_carlo.stability.leader_top1_freq` | 0.266 | `analysis.weighted_score` |
| C07 | Dataset and sources | `dataset.uid` | `e2863279-…` | `orbital.perihelion` |
| C08 | Dataset and sources | `dataset.checksum` | `b75ea63a…` | `orbital.perihelion` |
| C10 | Results | `distributions.diameter.median` | 0.063 | `analysis.weighted_score` |
| C20 | Results | `pareto.count` | 68 | `analysis.weighted_score` |
| C21 | Results | `pareto.share` | 0.009408 | `analysis.weighted_score` |
| C25 | Results | `sensitivity.normalization_comparison.spearman_between_methods` | 0.99… | `analysis.weighted_score` |

(The exact list is stored with each manuscript; the table above illustrates the
structure and expected values from the reference run.)

## Verification

`paper.verify_claims(snapshot, claims)` re-reads every path and compares the
stored value with the value written into the manuscript. The result is:

```json
{"claims": 35, "mismatches": [], "verified": true}
```

Endpoints:

- `GET /api/research/papers/{uid}/claims` — claim map plus verification
- `GET /api/research/consistency/{snapshot_uid}` — snapshot checksum and every
  manuscript's claim verification
- `POST /api/research/papers/{uid}/approve` — refuses with HTTP 409 if any claim
  no longer matches the snapshot

## Claim classes

The system distinguishes, by construction:

1. **Source-supported factual statements** — dataset UID, checksum, query
   parameters, published values.
2. **Application-generated numerical findings** — population counts,
   distributions, ranking scores, Pareto size, Monte Carlo frequencies,
   sensitivity statistics. These carry a `path` and a calculation identifier.
3. **Researcher-written interpretation (Discussion)** — prose, explicitly not a
   numerical claim.
4. **Limitations and future directions** — categorical statements, no invented
   results.

## References

The bibliography is a fixed, verified list: JPL SBDB API, JPL NHATS API, JPL
Astrodynamic Constants and the Bowell et al. (1989) H-G photometry reference.
The generator cannot create new citations, DOIs or literature claims.
