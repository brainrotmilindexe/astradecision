# Methodology

## 1. Candidate population

The population is defined by an explicit, recorded NHATS query. The default is:

```
dv=6  dur=360  stay=8  launch=2020-2045
```

This returns every NHATS object whose best opportunity satisfies a total delta-v ≤ 6 km/s, a total
duration ≤ 360 days, a stay ≥ 8 days and a launch window inside 2020–2045. The query is stored with
the snapshot; a different query is a different research population.

### 1.1 A broader query changes the criteria, not just the population

NHATS reports the best opportunity *inside the submitted constraints*. Widening the caps can therefore
change the reported values for an object that was already present: a lower-delta-v trajectory with a
longer duration may become admissible and displace the previous minimum. In the repository's two
snapshots (dv ≤ 6/dur ≤ 360 versus dv ≤ 12/dur ≤ 450), 457 of 628 shared objects changed duration and
453 changed delta-v, with durations increasing by up to 248 days.

Snapshot comparison therefore reports three views:

1. **own population** — each snapshot scored within itself (what the workspaces display);
2. **shared population** — shared designations re-normalised together, removing population-size effects;
3. **value-stable subset** — shared objects whose criterion values are identical in both snapshots,
   isolating ranking movement caused only by population and normalisation.

A broader query defines a different mission-selection problem. Rankings across queries are not
interchangeable and must not be presented as a time series of the same decision.

## 2. Criteria

| Key | Label | Unit | Direction | Source field |
|---|---|---|---|---|
| `delta_v` | Mission delta-v | km/s | cost | NHATS summary `min_dv.dv` |
| `duration` | Mission duration | days | cost | NHATS summary `min_dv.dur` |
| `diameter` | Asteroid diameter | km | benefit | resolved (see §4) |
| `occ` | Orbit condition code | 0–9 | cost | NHATS summary `occ` (exploratory) |

`delta_v` and `duration` are paired because they belong to the *same* NHATS opportunity record. The
minimum-duration opportunity (`min_dur.dv`, `min_dur.dur`) is reported in the candidate profile and is
never combined with the minimum-delta-v values.

Diameter is treated as a proxy for scientific potential. This is a stated modelling assumption, not a
claim that larger bodies are always preferable.

## 3. Missing-data policy

- Missing values are `NULL`. They are never replaced by zero or by a population mean.
- A candidate missing any **active** criterion is excluded from that ranking, with a recorded reason.
- A constant criterion carries no information and normalises to the neutral value 0.5.
- The interface reports how many candidates were excluded and why.

## 4. Diameter

Resolution order, recorded per candidate:

1. **Published SBDB diameter** (`sbdb_published`). Preferred unconditionally.
2. **H + albedo estimate** (`estimated_h_albedo`) using

   ```
   D = 1329 / sqrt(p_V) * 10^(-H/5)      [km]
   ```

   applied only when both H and an albedo strictly inside (0, 1) are present.
3. **NHATS size interval midpoint** (`nhats_size_range_midpoint`). NHATS publishes a plausible size
   interval derived by JPL from H under assumed albedo bounds. The midpoint is used and the half-range
   is reported as a conservative uncertainty; the record is flagged as derived.
4. **Unavailable** → candidate excluded.

First-order uncertainty propagation when both input uncertainties exist:

```
sigma_D = sqrt( (0.4605 * D * sigma_H)^2 + (D * sigma_p / (2 p))^2 )
```

The bulk SBDB query does not include per-parameter uncertainties, so σ is reported as unavailable for
published diameters in the population model; the candidate profile queries the per-object SBDB record,
which does include them.

## 5. Normalisation

Min–max, per criterion, over the analysed population:

```
benefit:  z_i = (x_i - x_min) / (x_max - x_min)
cost:     z_i = (x_max - x_i) / (x_max - x_min)
```

Percentile normalisation uses the average-rank percentile `(rank − 1)/(n − 1)` and inverts cost
criteria. Constant columns map to 0.5. Compare both methods in the robustness or research workspace.

## 6. Composite score

```
S_i = sum_j w_j z_ij,     w_j >= 0,   sum_j w_j = 1
```

Weights are validated by the API (`ValueError` → HTTP 422). When the client requests
`renormalize_weights=true`, the backend clips negatives, rejects an all-zero vector and rescales the
remaining weights to sum to one. Baseline ranks use equal weights over the same active criteria and
normalisation.

## 7. Pareto dominance

With normalised, direction-corrected values:

```
a dominates b  iff  (for all j: a_j >= b_j) and (exists j: a_j > b_j)
```

Non-dominated candidates form the frontier. Frontier membership means the trade-off cannot be improved
on every active criterion simultaneously; it is not a mission recommendation.

## 8. Monte Carlo robustness

Weights are sampled from a Dirichlet distribution:

```
X_j ~ Gamma(alpha_j, 1) independently
w = X / sum(X)  ~  Dirichlet(alpha_1, ..., alpha_m)
```

Each sample is constrained to the simplex. Every candidate is re-scored and re-ranked for every
simulation. Reported statistics are observed from those simulations:

- `top1_count` and `top1_freq = top1_count / simulations`;
- top-3, top-5 and top-k inclusion frequencies;
- mean rank from accumulated rank sums;
- median rank from an exact rank histogram for the top 50 candidates by mean rank and the top 50 by
  Top-1 frequency (`median_rank_exact = true`); other candidates report `null`, never an estimate;
- rank standard deviation from rank sums of squares;
- best and worst observed rank from the per-simulation extrema;
- mean and standard deviation of sampled scores;
- rank-distribution matrix for the leading candidates;
- leader share, distinct winners, and normalised Top-1 entropy.

Identical dataset and seed reproduce identical statistics (covered by tests).

## 9. Rank statistics

- **Spearman ρ** — Pearson correlation of average ranks, tie corrected.
- **Kendall τ-b** — pair enumeration with tie corrections in both variables.
- **Top-k overlap** — the fraction of the reference top-k set present in the comparison top-k set.
- **Normalisation sensitivity** — ranking correlation and maximum/mean rank shift between min–max and
  percentile normalisation.
- **Filter sensitivity** — top-k overlap between the full population and defined subsets.
- **Weight sensitivity** — one-at-a-time sweeps across the simplex with Spearman correlation against
  the configured weights at each step.

## 10. Worked example (live)

The methodology workspace computes a real substitution for a selected candidate. Example from the
current snapshot (equal weights, min–max, candidate `2015 BG92`, rank 5):

```
Δv        z = 0.309098, w = 1/3, contribution 0.103033
duration  z = 1.000000, w = 1/3, contribution 0.333333
diameter  z = 0.334654, w = 1/3, contribution 0.111551
S = 0.547917
```

Values change with the dataset and configuration; the workspace always recomputes them.

## 11. What is not modelled

- Trajectory propagation. No Lambert solver or ephemeris propagation is implemented; all mission
  values are JPL's.
- Propellant mass or spacecraft design. The rocket equation is explained but not inverted without
  propulsion assumptions.
- Navigation risk. OCC is an orbit-fit quality code, not a targeting-error model.
- Mission success probability. Monte Carlo frequencies are preference-sensitivity statistics.
