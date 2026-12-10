# Scientific Computation Engine (Phase IV)

## Purpose

ASTRADECISION now has one place where a scientific quantity is computed:
`backend/app/services/calculations.py`. The asteroid profile, the batch
comparison, the research bundle, the manuscript and every export read results
from this module or from a stored record that names it.

No page, report or manuscript re-implements a formula.

## Pipeline

Every asteroidal record passes through the same documented pipeline:

| Step | Implementation | Output |
|---|---|---|
| 1. Identify | `provenance.resolve_object` | stable SPK-ID, designation, domain |
| 2. Retrieve source data | latest SBDB catalogue snapshot; latest NHATS snapshot | published fields, verbatim |
| 3. Validate records | `calculations.validate_elements` | warnings, source conflicts |
| 4. Normalise units | source values stored in AU, days, km, degrees | no silent conversion |
| 5. Identify missing inputs | `missing_fields`, per-calculation reasons | explicit gaps |
| 6. Derive properties | `compute_orbital`, `compute_physical` | values with status |
| 7. Run analyses | decision engine (`math_engine`), Monte Carlo, sensitivity | analytical results |
| 8. Store results | `provenance.store_profile` | append-only calculation records |
| 9. Record methodology | calculation id, version, equation, inputs | provenance |
| 10. Publish | API, website, snapshot, manuscript | one consistent value |

## Calculation contract

Each calculation result carries:

- `calculation_id` and version (`calc-1.0.0`)
- name, category, equation, variables and assumptions
- input values and their unit
- output value and unit
- status (see below)
- source description and, when relevant, the reason a value is absent
- `input_digest` (SHA-256 over calculation id, version, inputs and value)

## Status vocabulary

| Status | Meaning |
|---|---|
| Verified | Published value, or a derived value that agrees with the published value within tolerance |
| Calculated | Derived from complete, valid inputs |
| Estimated | Derived using an explicitly selected assumption (for example an assumed albedo) |
| Partially available | Some quantities are available, others are not |
| Not calculable | An input or assumption is missing; no value is produced |
| Validation failed | Inputs are inconsistent (for example published q disagrees with a(1-e)) |

Missing data is never replaced by zero, a mean, or a default value.

## Orbital calculations

Implemented in pure Python with the JPL 2015 solar gravitational parameter
`mu = 2.959122082855911e-04 AU^3/day^2`:

- perihelion `q = a (1 - e)`
- aphelion `Q = a (1 + e)`
- period `T = 2 pi sqrt(a^3 / mu)`
- mean motion `n = 360 / T`
- specific orbital energy `epsilon = -mu / (2a)`
- near-Earth group consistency check (Atira, Aten, Apollo, Amor)

The period is a two-body value. Planetary perturbations are ignored; the
published period is retained as the reference.

## Physical calculations

`D = 1329 / sqrt(p_V) * 10^(-H/5)` is applied only when:

1. no published diameter exists (a published diameter is never replaced), and
2. H exists, and
3. either a measured albedo exists (status Calculated) or the caller selects an
   assumed albedo (status Estimated, `measured: false`).

With no albedo and no explicit assumption the result is `Not calculable`.

## Accessibility

Delta-v and duration are trajectory-specific NHATS values. They are stored as
`Verified` source values, never inferred from orbital elements. The
minimum-delta-v opportunity and the minimum-duration opportunity are reported
separately; their values are never combined.

## Decision analysis

`analysis.weighted_score` is produced by the existing decision engine
(`math_engine.composite_scores`) with the recorded criteria, weights and
normalisation. The profile includes each criterion's raw value, normalised
value, weight, contribution, the composite score, rank and Pareto status.

## API

| Endpoint | Purpose |
|---|---|
| `GET /api/compute/registry` | calculation registry, constants, status vocabulary |
| `GET /api/compute/asteroid/{identifier}` | full A–G profile, stored provenance |
| `POST /api/compute/batch` | multi-object comparison; `?format=csv` exports |
| `GET /api/compute/history/{identifier}` | append-only calculation history |

`identifier` accepts a designation (`433`), SPK-ID (`20000433`), name (`Eros`)
or NHATS designation (`2010 JK1`).

## Tests

`backend/tests/test_computation_engine.py` checks the formulas against
independent values, the status rules, the registry contract, the profile API,
provenance reuse and the batch export. Formula tests do not need a database.
