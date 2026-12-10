# Research Data Pipeline

`backend/app/services/research_data.py` builds the complete numerical evidence
bundle for a research snapshot. The manuscript generator reads only this bundle.

## Inputs

A configuration selects one domain and one analysis:

```json
{
  "dataset_kind": "nhats",
  "criteria": ["delta_v", "duration", "diameter"],
  "weights": {"delta_v": 0.3333, "duration": 0.3333, "diameter": 0.3333},
  "normalization": "minmax",
  "filters": {},
  "simulations": 2000,
  "seed": 20261129,
  "top_k": 10
}
```

`dataset_kind` accepts `nhats` (mission-target population, full decision
analysis) or `catalogue` (broad SBDB catalogue, descriptive statistics only).

## Steps for the NHATS domain

1. Resolve the completed snapshot (or fail — no fallback to another snapshot).
2. Build the eligible dataset with `analysis.build_dataset`; candidates missing
   an active criterion are excluded and counted.
3. Normalise and rank with the decision engine.
4. Compute distributions per criterion (count, missing, min, max, mean, median,
   sample standard deviation).
5. Compute the Spearman correlation matrix on pairwise complete observations.
6. Compute rank correlations and top-k overlap for alternative ranking rules
   (each single criterion, plus equal weights when the base weights differ).
7. Run Monte Carlo weight perturbation: Dirichlet(1) weights, seeded generator,
   top-1 frequencies and rank stability.
8. Run one-at-a-time weight sweeps (11 steps per criterion).
9. Compare min–max and percentile normalisation.
10. Prepare figure data: score histogram, score vs delta-v sample, Pareto flags,
    Monte Carlo winner frequencies, weight sweep curves.

## Steps for the catalogue domain

Population statistics from `explore.population`, distributions and correlations
for five orbital/physical variables, and the ten largest published diameters.
Decision analysis is not produced because catalogue objects have no NHATS
trajectory opportunities and no defined population for normalisation.

## Output structure

```
dataset        identity, checksum, versions, query parameters
config         exact configuration used
criteria       label, unit, direction, source, definition, weight
population     counts, exclusions, Pareto size
distributions  per-criterion summary statistics
correlation    Spearman matrix
ranking        top candidates with per-criterion breakdown
pareto         frontier size, share, leading members
monte_carlo    simulations, seed, stability, winners
sensitivity    weight sweeps, normalisation comparison
alternative_methods
figures        data for the SVG figures, not rendered images
```

## Reproducibility

The checksum is SHA-256 over `json.dumps(cleaned_outputs, sort_keys=True)`.
Volatile keys (`generated_at`, `duration_ms`, `computed_at`, `elapsed_ms`) are
removed at every depth before hashing, and floats are rounded to 10 decimals.

Tested: two snapshots with the same configuration reproduce an identical
checksum; a changed seed or weight produces a different one.

## Performance (measured locally, 7,234 records / 7,228 ranked)

| Work | Time |
|---|---|
| Ranking and distributions | ~0.9 s |
| Full bundle with 500 simulations | ~3.6 s |
| Full bundle with 2,000 simulations | ~5 s |
| Manuscript generation from a stored bundle | < 0.05 s |

## Failure behaviour

If the dataset is missing, the configuration leaves fewer than three eligible
candidates, or a criterion is unknown, the request returns an error. A snapshot
is never created from incomplete inputs.
