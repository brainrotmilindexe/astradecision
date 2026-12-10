# Calculation Registry

The registry is the authoritative list of what ASTRADECISION computes. It is
served by `GET /api/compute/registry` and defined in
`backend/app/services/calculations.py` (`REGISTRY`, `CALCULATION_VERSION`).

Every entry has: identifier, name, category, equation, variables, unit,
assumptions, implementation reference, validation note and version.

## Constants

| Constant | Value | Source |
|---|---|---|
| `mu_sun_au3_day2` | `2.959122082855911e-04` | JPL SSD Astrodynamic Constants, GM_Sun = 1.32712440018e11 km^3/s^2 |
| `au_km` | `149 597 870.7` | IAU 2012 definition of the astronomical unit |

## Registered calculations

### 1. `orbital.perihelion`

- Equation: `q = a (1 - e)`
- Unit: AU
- Inputs: semi-major axis a, eccentricity e
- Assumptions: bound Keplerian orbit, 0 <= e < 1, same epoch for a and e
- Implementation: `calculations.kepler_perihelion`
- Validation: recomputed for 433 Eros, compared with the published q = 1.133 AU

### 2. `orbital.aphelion`

- Equation: `Q = a (1 + e)`
- Unit: AU
- Validation: recomputed for 433 Eros, compared with the published ad = 1.780 AU

### 3. `orbital.period`

- Equation: `T = 2 pi sqrt(a^3 / mu_sun)`
- Unit: days
- Assumptions: two-body motion; perturbations ignored
- Validation: 433 Eros recomputes to 643 days, matching the published period

### 4. `orbital.mean_motion`

- Equation: `n = 360 / T`
- Unit: degrees/day

### 5. `orbital.specific_energy`

- Equation: `epsilon = -mu_sun / (2 a)`
- Unit: AU^2/day^2
- Assumptions: bound orbit, specific energy per unit mass

### 6. `physical.diameter_h_albedo`

- Equation: `D = 1329 / sqrt(p_V) * 10^(-H/5)`
- Unit: km
- Assumptions: IAU H-G diameter relation; measured albedo gives Calculated, an
  explicitly selected assumed albedo gives Estimated; a published diameter wins
- Validation: round-trip checked for H = 18, p_V = 0.14

### 7. `orbital.group_check`

- Rule: Atira (a < 1, Q < 0.983), Aten (a < 1, Q >= 0.983),
  Apollo (a >= 1, q <= 1.017), Amor (1.017 < q < 1.3)
- Unit: group label
- Validation: compared with the published JPL class for catalogue objects;
  disagreements are reported, not hidden

### 8. `accessibility.min_dv`

- Source value: `min_dv.dv` from NASA/JPL NHATS
- Unit: km/s
- Assumptions: trajectory-specific; valid only for the recorded query envelope
- Validation: compared with the NHATS summary record stored in the snapshot
- Not executable without a trajectory record: status `Not calculable`

### 9. `analysis.weighted_score`

- Equation: `S_i = sum_j w_j z_ij`, with `w_j >= 0` and `sum_j w_j = 1`
- Unit: dimensionless (0–1)
- Assumptions: normalisation within the analysed population; missing values
  exclude the candidate; a score is a preference ordering, not feasibility
- Implementation: `math_engine.composite_scores`
- Validation: `tests/test_math_engine.py`, `tests/test_computation_engine.py`

## Source pass-through records

Published fields are stored with identifiers `source.sbdb.NN` and
`source.nhats.NN`. They carry status `Verified` when present and
`Partially available` when absent. They are values from the source, not
calculations; the registry keeps them separate so derived and published values
can never be confused.

## Versioning

`CALCULATION_VERSION = "calc-1.0.0"`. A change to a formula, its constants or
its assumptions requires a version bump. Stored calculation records keep the
version they were computed with; a new version supersedes them instead of
overwriting them.
