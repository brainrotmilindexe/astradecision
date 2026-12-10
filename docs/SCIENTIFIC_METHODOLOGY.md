# Scientific methodology

This document covers the two calculation domains and states exactly what each
number means. The mission-target scoring methodology is unchanged from the
published research package; the catalogue methodology is new.

## 1. Catalogue: orbital group classification

Definitions used (heliocentric osculating elements, AU):

| Group | Criterion |
| --- | --- |
| Atira (IEO) | Q < 0.983 |
| Aten | a < 1.0 and Q > 0.983 |
| Apollo | a ≥ 1.0 and q ≤ 1.017 |
| Amor | 1.017 < q < 1.3 |

where q = a(1 − e) and Q = a(1 + e). The thresholds 0.983 and 1.017 AU are
Earth's perihelion and aphelion distances.

The published JPL class code (APO/AMO/ATE/IEO) is stored beside the derived
group. When they disagree the object is flagged (`class_mismatch`), counted in
the dashboard, and both values are shown. 71 of 43,552 objects disagree, all at
the boundaries.

## 2. Catalogue: derived quantities

| Quantity | Formula | Status |
| --- | --- | --- |
| Perihelion q | a(1 − e) | published by JPL; used as given |
| Aphelion Q | a(1 + e) | published by JPL; used as given |
| Period (years) | P_days / 365.25 | from JPL's period field |
| Period fallback | a^1.5 years | Kepler's third law, heliocentric two-body; used only when JPL's period is absent |
| Mean orbital speed | 2πa / P | circular approximation, labelled as such |
| Perihelion / aphelion in km | q × 149,597,870.7 | unit conversion only |

The mean orbital speed is **not** an instantaneous velocity and is not used in
any ranking.

## 3. Catalogue: what is deliberately not computed

- No orbit propagation. The elements are shown at the epoch JPL reports.
- No close-approach computation. That is the tracker module's job, using JPL's
  own close-approach data.
- No impact probability, no Palermo or Torino scale, no risk statement.
- No diameter estimate. If SBDB has no diameter, the field is empty.
- No trajectory or delta-v. Those exist only in the NHATS domain.

## 4. Orbit drawing

The SVG curve is the Keplerian ellipse r(ν) = a(1 − e²) / (1 + e cos ν) for
ν ∈ [0, 2π), drawn in the orbital plane and foreshortened by cos(i) about the
line of nodes. The Sun sits at the focus. Earth's orbit is a 1 AU circle.

This is a **static representation of orbital elements**. It is not a projection
onto the sky, not an epoch position, and not a propagation. The interface says so
under every plot. Two curves crossing on screen carries no physical meaning: the
third dimension and the position along each orbit are not shown.

## 5. Mission-target scoring (unchanged)

Criteria: minimum mission delta-v (cost), mission duration (cost), diameter
(benefit). Normalisation is min-max within the analysed population; cost
criteria are inverted so higher is always better. Score is the weighted sum
S = Σ wⱼ zⱼ with wⱼ ≥ 0 and Σ wⱼ = 1.

Missing values are never imputed: a candidate missing an active criterion is
excluded and the exclusion is reported.

Pareto dominance: a dominates b when a is at least as good on every active
criterion and strictly better on at least one. The frontier is invariant to
normalisation and to weights, which is why it is reported beside the ranking.

Monte Carlo: weights are drawn from a Dirichlet distribution via normalised Gamma
variates, and every candidate is re-scored and re-ranked per draw. Frequencies
describe **preference uncertainty**, not physical probability.

## 6. Validation of the calculations

| Check | Method | Result |
| --- | --- | --- |
| Normalisation | hand-computed matrices | pass |
| Percentile ties | average-rank definition | pass |
| Spearman | hand example (ρ = 0.3) and SciPy comparison with ties | pass |
| Kendall tau-b | SciPy comparison, 4 seeds plus a tie case | pass |
| Pareto | hand-built dominance cases including duplicates | pass |
| Dirichlet | rows sum to 1, seed reproducibility, invalid α rejected | pass |
| Ranking ties | competition ranking [1,2,2,4] | pass |
| Baseline reproduction | application ranking vs research baseline | 0 mismatches over the 7,236 eligible candidates |
| Group classification | boundary cases at 0.983, 1.017, 1.3 AU | pass |
| Period | JPL period precedence and Kepler fallback | pass |
| Catalogue ingest | 43,552 rows, 0 rejected, checksum stored | pass |
| Apophis elements | a 0.9224 AU, e 0.1911, i 3.34°, P 324 d | matches JPL SBDB |

## 7. Approximations and their limits

1. Osculating elements change with epoch; the epoch is displayed with the values.
2. Diameter is a proxy for scientific interest, not a measure of it.
3. The weighted sum assumes additive preference independence between criteria.
4. Mean orbital speed assumes a circular orbit.
5. The catalogue is a snapshot; newly published objects are absent until the next
   ingest.
6. Group boundaries are conventions. Objects exactly on a boundary can be
   classified differently by different sources, which is why the published class
   is retained and mismatches are flagged.
