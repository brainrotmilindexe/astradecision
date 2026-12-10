# Scientific Validation Report

## Scope

This report covers the rules, tolerances and tests that guard the Phase IV
computation engine, research bundle and manuscript generator. It also states
what has not been validated.

## Validation rules implemented

| Rule | Implementation | Behaviour on failure |
|---|---|---|
| Positive semi-major axis | `validate_elements` | validation warning; dependent values `Not calculable` |
| Bound eccentricity `0 <= e < 1` | `validate_elements` | warning; orbital derivation skipped |
| Inclination in `[0, 180]` | `validate_elements` | warning |
| Positive perihelion distance | `validate_elements` | warning |
| Published q equals a(1-e) | `validate_elements`, tolerance `max(1e-3 AU, 1%)` | source conflict reported |
| Published aphelion equals a(1+e) | same tolerance | source conflict reported |
| Published class equals derived group | `orbital.group_check` | mismatch reported, not overwritten |
| Albedo in `(0, 1]` | `diameter_from_h_albedo` | `ValueError` |
| Diameter only from H and albedo | `compute_physical` | `Not calculable` when an input is absent |
| Published diameter is never replaced | `compute_physical` | status `Verified` |
| Assumed albedo is labelled | `compute_physical` | status `Estimated`, `measured: false` |
| No trajectory = no delta-v | `compute_accessibility` | `Not calculable`, reason recorded |
| Minimum delta-v and minimum duration not combined | result notes | both opportunities listed separately |
| Weights non-negative and sum to 1 | `math_engine.validate_weights` | `ValueError` |
| No NaN in ranking / Pareto / Monte Carlo | `math_engine` functions | `ValueError` |
| Snapshot checksum matches canonical outputs | `research_data.checksum` | reproduce returns `identical: false` |
| Claim value equals snapshot path | `paper.verify_claims` | approval refused (HTTP 409) |
| Missing value in manuscript | claim status `unavailable` | text says "unavailable" |

## Reference checks

| Quantity | Independent value | Engine value | Tolerance |
|---|---|---|---|
| q for a = 1.458 AU, e = 0.2229 | 1.13301 AU | 1.1330118 AU | 1e-4 AU |
| Q for the same elements | 1.78299 AU | 1.7829882 AU | 1e-4 AU |
| T for a = 1.458 AU | 643.0 d (published) | 643.0351 d | 1 d |
| T for a = 1 AU | 365.25 d | 365.256 d | 0.3 d |
| D for H = 18, p_V = 0.14 | 0.8921 km | 0.8921 km | 1e-3 km |
| epsilon for a = 1 AU | -mu/2 | -mu/2 | exact |
| n * T | 360 degrees | 360 degrees | 1e-9 |

The tolerance for the published-versus-derived comparison is deliberately loose
(1% or 1e-3 AU, whichever is larger) because JPL publishes rounded values.
Agreement is called `Verified`; disagreement is a recorded source conflict.

## Status audit

A profile of 433 Eros returns:

| Section | Status |
|---|---|
| Original observations | Verified |
| Calculated orbital properties | Calculated |
| Physical-property analysis | Verified (published diameter) |
| Mission accessibility | Partially available (no NHATS record for this catalogue object) |
| Astredecision analysis | Not calculable (no defined NHATS population membership) |

A profile of 2010 JK1 (NHATS) returns: accessibility Verified, analysis
Calculated, physical Partially available when no diameter or albedo exists.

## Test coverage

`backend/tests/test_computation_engine.py` — 39 tests:

- formula unit tests (7)
- diameter and status rules (6)
- registry contract (6)
- profile and provenance API (7)
- changed-data supersession (1)
- snapshot reproducibility and missing-data accounting (3)
- manuscript claims, exports, figures, approval, catalogue limitation (6)
- experiments and batch export (5)

Full suite: **201 passed** in 65 s (local, 7,234-record NHATS snapshot and
43,552-object catalogue).

## Not validated

- No comparison against an independent orbit propagator. The two-body period is
  a documented approximation; planetary perturbations are not modelled.
- No external review of the generated prose, only of its numbers.
- The PDF/DOCX layouts are checked for structural validity (valid zip, valid
  PDF header and trailer) and manual reading, not for typographic conformance to
  a journal template.
- Monte Carlo frequencies are a preference-sensitivity measure; they have no
  physical calibration and are not validated against mission outcomes.
- The orbital-group check is a conventional classification rule. It is not a
  dynamical family classification.
