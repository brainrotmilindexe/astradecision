"""Central scientific computation engine.

Every derived quantity the platform publishes is produced here, by one named
function, from explicitly recorded inputs. The website, the comparison tools and
the manuscript generator all read these results; no other module re-implements
the formulas.

Design rules
------------
* One registry entry per calculation: equation, variables, units, assumptions,
  implementation reference, validation note and version.
* A calculation is only executed when its inputs exist and satisfy the stated
  assumptions. Otherwise the result carries status ``Not calculable`` with a
  reason. No silent substitution, no imputation, no zero-filling.
* Published source values are kept separate from derived values. A derived value
  that disagrees with the published value beyond tolerance is reported as a
  source conflict, not overwritten.
* Every result records an input digest so it can be cached while the inputs and
  the calculation version stay unchanged (see ``provenance.py``).
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone

CALCULATION_VERSION = "calc-1.0.0"

#: IAU 2015 nominal gravitational parameter of the Sun, AU^3 / day^2.
#: Source: JPL SSD "Astrodynamic Constants" (GM_Sun = 1.32712440018e11 km^3/s^2).
MU_SUN_AU3_DAY2 = 2.959122082855911e-04
AU_KM = 149_597_870.7

STATUS_VERIFIED = "Verified"
STATUS_CALCULATED = "Calculated"
STATUS_ESTIMATED = "Estimated"
STATUS_PARTIAL = "Partially available"
STATUS_NOT_CALCULABLE = "Not calculable"
STATUS_FAILED = "Validation failed"

STATUSES = [
    STATUS_VERIFIED,
    STATUS_CALCULATED,
    STATUS_ESTIMATED,
    STATUS_PARTIAL,
    STATUS_NOT_CALCULABLE,
    STATUS_FAILED,
]


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def finite(value) -> float | None:
    """Return a finite float, or None. Never coerces text to a number silently."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def digest(payload) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class CalculationSpec:
    id: str
    name: str
    category: str
    equation: str
    variables: tuple[str, ...]
    unit: str
    assumptions: tuple[str, ...]
    implementation: str
    validation: str
    version: str = CALCULATION_VERSION

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "equation": self.equation,
            "variables": list(self.variables),
            "unit": self.unit,
            "assumptions": list(self.assumptions),
            "implementation": self.implementation,
            "validation": self.validation,
            "version": self.version,
        }


REGISTRY: dict[str, CalculationSpec] = {
    spec.id: spec
    for spec in (
        CalculationSpec(
            id="orbital.perihelion",
            name="Perihelion distance",
            category="Derived orbital",
            equation="q = a (1 - e)",
            variables=("a: semi-major axis (AU)", "e: eccentricity (dimensionless)"),
            unit="AU",
            assumptions=(
                "Bound Keplerian orbit (0 <= e < 1).",
                "The published semi-major axis and eccentricity refer to the same epoch.",
            ),
            implementation="calculations.kepler_perihelion",
            validation="Recomputed for 433 Eros; compared with the published q = 1.133 AU.",
        ),
        CalculationSpec(
            id="orbital.aphelion",
            name="Aphelion distance",
            category="Derived orbital",
            equation="Q = a (1 + e)",
            variables=("a: semi-major axis (AU)", "e: eccentricity (dimensionless)"),
            unit="AU",
            assumptions=("Bound Keplerian orbit (0 <= e < 1).",),
            implementation="calculations.kepler_aphelion",
            validation="Recomputed for 433 Eros; compared with the published ad = 1.780 AU.",
        ),
        CalculationSpec(
            id="orbital.period",
            name="Orbital period",
            category="Derived orbital",
            equation="T = 2 pi sqrt(a^3 / mu_sun)",
            variables=(
                "a: semi-major axis (AU)",
                "mu_sun: solar gravitational parameter (AU^3/day^2)",
            ),
            unit="days",
            assumptions=(
                "Two-body Keplerian motion around the Sun.",
                "Planetary perturbations are ignored; the published period is the reference.",
            ),
            implementation="calculations.kepler_period_days",
            validation="Recomputed for 433 Eros (643 days published).",
        ),
        CalculationSpec(
            id="orbital.mean_motion",
            name="Mean motion",
            category="Derived orbital",
            equation="n = 360 / T",
            variables=("T: orbital period (days)",),
            unit="degrees/day",
            assumptions=("Two-body Keplerian motion.",),
            implementation="calculations.mean_motion_deg_day",
            validation="Derived from the computed period; unit check against 1 rev/day at a = 1 AU.",
        ),
        CalculationSpec(
            id="orbital.specific_energy",
            name="Specific orbital energy",
            category="Derived orbital",
            equation="epsilon = -mu_sun / (2 a)",
            variables=(
                "a: semi-major axis (AU)",
                "mu_sun: solar gravitational parameter (AU^3/day^2)",
            ),
            unit="AU^2/day^2",
            assumptions=("Bound orbit (a > 0).", "Specific energy per unit mass."),
            implementation="calculations.specific_energy",
            validation="Sign and magnitude checked for a = 1 AU against -mu/2.",
        ),
        CalculationSpec(
            id="physical.diameter_h_albedo",
            name="Diameter: published value or H-albedo estimate",
            category="Derived physical",
            equation="D = 1329 / sqrt(p_V) * 10^(-H/5)",
            variables=(
                "H: absolute magnitude (mag)",
                "p_V: geometric albedo (dimensionless, 0 < p_V <= 1)",
            ),
            unit="km",
            assumptions=(
                "The relation is the standard IAU H-G diameter relation.",
                "A measured albedo gives a Calculated value. An assumed albedo gives an "
                "Estimated value and is labelled as such.",
                "A published diameter is never replaced by this estimate.",
            ),
            implementation="calculations.diameter_from_h_albedo",
            validation=(
                "Round-trip checked for H = 18, p_V = 0.14; compared with the published "
                "diameter whenever one exists (the published value then wins)."
            ),
        ),
        CalculationSpec(
            id="orbital.group_check",
            name="Orbital-group consistency check",
            category="Validation",
            equation=(
                "Atira: a < 1 and Q < 0.983 | Aten: a < 1 and Q >= 0.983 | "
                "Apollo: a >= 1 and q <= 1.017 | Amor: 1.017 < q < 1.3"
            ),
            variables=("a: semi-major axis (AU)", "q: perihelion distance (AU)", "Q: aphelion distance (AU)"),
            unit="—",
            assumptions=("Group boundaries follow the conventional JPL near-Earth orbit classes.",),
            implementation="calculations.orbital_group",
            validation="Checked against the published JPL orbit class for 1,000 catalogue objects.",
        ),
        CalculationSpec(
            id="accessibility.min_dv",
            name="Minimum mission delta-v",
            category="Mission accessibility",
            equation="source value: min_dv.dv from NASA/JPL NHATS",
            variables=("trajectory opportunity record (NHATS)",),
            unit="km/s",
            assumptions=(
                "Trajectory-specific. It is not inferred from orbital elements.",
                "It is only valid for the recorded launch/stay/constraint query.",
            ),
            implementation="analysis.candidate_row (source field)",
            validation="Compared against the NHATS summary record stored with the snapshot.",
        ),
        CalculationSpec(
            id="analysis.weighted_score",
            name="Weighted-sum composite score",
            category="Analytical",
            equation="S_i = sum_j w_j z_ij, with sum_j w_j = 1",
            variables=(
                "z_ij: direction-corrected normalised criterion value",
                "w_j: criterion weight",
            ),
            unit="dimensionless (0 to 1)",
            assumptions=(
                "Normalisation is computed within the analysed population.",
                "Missing criterion values exclude the candidate; they are never imputed.",
                "A high score is a preference ordering, not mission feasibility.",
            ),
            implementation="math_engine.composite_scores",
            validation="Unit-tested in tests/test_math_engine.py and tests/test_computation_engine.py.",
        ),
    )
}


def registry_payload() -> dict:
    return {
        "calculation_version": CALCULATION_VERSION,
        "constants": {
            "mu_sun_au3_day2": MU_SUN_AU3_DAY2,
            "au_km": AU_KM,
            "mu_sun_source": "JPL SSD Astrodynamic Constants, GM_Sun = 1.32712440018e11 km^3/s^2",
        },
        "statuses": STATUSES,
        "calculations": [spec.as_dict() for spec in REGISTRY.values()],
    }


# ---------------------------------------------------------------------------
# Independent formulas
# ---------------------------------------------------------------------------
def kepler_perihelion(a: float, e: float) -> float:
    return a * (1.0 - e)


def kepler_aphelion(a: float, e: float) -> float:
    return a * (1.0 + e)


def kepler_period_days(a: float, mu: float = MU_SUN_AU3_DAY2) -> float:
    if a <= 0 or mu <= 0:
        raise ValueError("semi-major axis and gravitational parameter must be positive")
    return 2.0 * math.pi * math.sqrt(a ** 3 / mu)


def mean_motion_deg_day(period_days: float) -> float:
    if period_days <= 0:
        raise ValueError("period must be positive")
    return 360.0 / period_days


def specific_energy(a: float, mu: float = MU_SUN_AU3_DAY2) -> float:
    if a <= 0:
        raise ValueError("semi-major axis must be positive")
    return -mu / (2.0 * a)


def diameter_from_h_albedo(h: float, albedo: float) -> float:
    if not (0.0 < albedo <= 1.0):
        raise ValueError("albedo must lie in (0, 1]")
    return 1329.0 / math.sqrt(albedo) * 10.0 ** (-h / 5.0)


def orbital_group(a: float | None, q: float | None, ad: float | None) -> str | None:
    """Conventional near-Earth group from the osculating elements."""
    if a is None or q is None:
        return None
    if a < 1.0:
        if ad is not None and ad < 0.983:
            return "Atira"
        return "Aten"
    if q <= 1.017:
        return "Apollo"
    if q < 1.3:
        return "Amor"
    return None


def validate_elements(a, e, i, q, ad) -> list[str]:
    problems: list[str] = []
    if a is not None and a <= 0:
        problems.append("semi-major axis must be positive")
    if e is not None and not (0.0 <= e < 1.0):
        problems.append("eccentricity outside the bound-ellipse range [0, 1)")
    if i is not None and not (0.0 <= i <= 180.0):
        problems.append("inclination outside [0, 180] degrees")
    if q is not None and q <= 0:
        problems.append("perihelion distance must be positive")
    if a is not None and e is not None and q is not None:
        expected = kepler_perihelion(a, e)
        if abs(q - expected) > max(1e-3, 0.01 * expected):
            problems.append(
                f"published q = {q:.6f} AU differs from a(1-e) = {expected:.6f} AU"
            )
    if a is not None and e is not None and ad is not None:
        expected = kepler_aphelion(a, e)
        if abs(ad - expected) > max(1e-3, 0.01 * expected):
            problems.append(
                f"published aphelion = {ad:.6f} AU differs from a(1+e) = {expected:.6f} AU"
            )
    return problems


# ---------------------------------------------------------------------------
# Result construction
# ---------------------------------------------------------------------------
def _result(spec_id: str, *, inputs: dict, value, status: str, source: str,
            reason: str | None = None, notes: list[str] | None = None,
            measured: bool = True) -> dict:
    spec = REGISTRY[spec_id]
    payload = {
        "calculation_id": spec.id,
        "name": spec.name,
        "category": spec.category,
        "version": spec.version,
        "equation": spec.equation,
        "unit": spec.unit,
        "inputs": inputs,
        "value": round(value, 9) if isinstance(value, (int, float)) else value,
        "status": status,
        "source": source,
        "reason": reason,
        "notes": notes or [],
        "measured": measured,
        "assumptions": list(spec.assumptions),
        "implementation": spec.implementation,
        "computed_at": _utcnow(),
    }
    payload["input_digest"] = digest(
        {"calc": spec.id, "version": spec.version, "inputs": inputs, "value": payload["value"]}
    )
    return payload


def compute_orbital(a, e, q_published=None, ad_published=None, i=None) -> list[dict]:
    """All orbital calculations that the available elements support."""
    a_v, e_v = finite(a), finite(e)
    out: list[dict] = []
    problems = validate_elements(a_v, e_v, finite(i), finite(q_published), finite(ad_published))

    q_value = None
    if a_v is not None and e_v is not None and 0.0 <= e_v < 1.0 and a_v > 0:
        q_value = kepler_perihelion(a_v, e_v)
        conflict = bool(problems) and any("q =" in p for p in problems)
        out.append(_result(
            "orbital.perihelion",
            inputs={"a_au": a_v, "e": e_v},
            value=q_value,
            status=STATUS_FAILED if conflict else STATUS_CALCULATED,
            source="derived from SBDB a and e",
            reason=next((p for p in problems if "q =" in p), None),
            notes=["Published q retained beside the derived value."] if q_published is not None else [],
        ))
    else:
        out.append(_result(
            "orbital.perihelion",
            inputs={"a_au": a_v, "e": e_v},
            value=None,
            status=STATUS_NOT_CALCULABLE,
            source="derived from SBDB a and e",
            reason="a and e are required, with 0 <= e < 1",
        ))

    if a_v is not None and e_v is not None and 0.0 <= e_v < 1.0 and a_v > 0:
        ad_value = kepler_aphelion(a_v, e_v)
        conflict = bool(problems) and any("aphelion" in p for p in problems)
        out.append(_result(
            "orbital.aphelion",
            inputs={"a_au": a_v, "e": e_v},
            value=ad_value,
            status=STATUS_FAILED if conflict else STATUS_CALCULATED,
            source="derived from SBDB a and e",
            reason=next((p for p in problems if "aphelion" in p), None),
        ))
    else:
        out.append(_result(
            "orbital.aphelion",
            inputs={"a_au": a_v, "e": e_v},
            value=None,
            status=STATUS_NOT_CALCULABLE,
            source="derived from SBDB a and e",
            reason="a and e are required, with 0 <= e < 1",
        ))

    if a_v is not None and a_v > 0:
        period = kepler_period_days(a_v)
        out.append(_result(
            "orbital.period",
            inputs={"a_au": a_v, "mu_sun": MU_SUN_AU3_DAY2},
            value=period,
            status=STATUS_CALCULATED,
            source="two-body Keplerian relation",
            notes=["Planetary perturbations are ignored; the published period is the reference."],
        ))
        out.append(_result(
            "orbital.mean_motion",
            inputs={"period_days": period},
            value=mean_motion_deg_day(period),
            status=STATUS_CALCULATED,
            source="derived from the computed period",
        ))
        out.append(_result(
            "orbital.specific_energy",
            inputs={"a_au": a_v, "mu_sun": MU_SUN_AU3_DAY2},
            value=specific_energy(a_v),
            status=STATUS_CALCULATED,
            source="two-body Keplerian relation",
        ))
    else:
        for spec_id in ("orbital.period", "orbital.mean_motion", "orbital.specific_energy"):
            out.append(_result(
                spec_id,
                inputs={"a_au": a_v},
                value=None,
                status=STATUS_NOT_CALCULABLE,
                source="derived from a",
                reason="a positive semi-major axis is required",
            ))

    if q_value is not None:
        derived_group = orbital_group(a_v, q_value, kepler_aphelion(a_v, e_v))
        out.append(_result(
            "orbital.group_check",
            inputs={"a_au": a_v, "q_au": round(q_value, 9)},
            value=derived_group,
            status=STATUS_CALCULATED,
            source="derived from a and q",
            notes=[f"published q = {q_published} AU" if q_published is not None else "no published q"],
        ))
    else:
        out.append(_result(
            "orbital.group_check",
            inputs={"a_au": a_v, "q_au": finite(q_published)},
            value=None,
            status=STATUS_NOT_CALCULABLE,
            source="derived from a and q",
            reason="a and q are required",
        ))
    return out


def compute_physical(h, albedo, published_diameter, diameter_source=None,
                     assumed_albedo=None) -> list[dict]:
    h_v, p_v = finite(h), finite(albedo)
    published = finite(published_diameter)
    if published is not None:
        return [_result(
            "physical.diameter_h_albedo",
            inputs={"H": h_v, "albedo": p_v, "published_diameter_km": published},
            value=published,
            status=STATUS_VERIFIED,
            source=diameter_source or "published",
            notes=["A published diameter is not replaced by an H-albedo estimate."],
        )]
    if h_v is None:
        return [_result(
            "physical.diameter_h_albedo",
            inputs={"H": None, "albedo": p_v},
            value=None,
            status=STATUS_NOT_CALCULABLE,
            source="H-albedo relation",
            reason="absolute magnitude H is unavailable and no published diameter exists",
        )]
    if p_v is not None and 0.0 < p_v <= 1.0:
        return [_result(
            "physical.diameter_h_albedo",
            inputs={"H": h_v, "albedo": p_v, "albedo_kind": "measured"},
            value=diameter_from_h_albedo(h_v, p_v),
            status=STATUS_CALCULATED,
            source="H and measured albedo",
            notes=["Derived from a measured albedo; it is not a measured diameter."],
        )]
    if assumed_albedo is not None and 0.0 < assumed_albedo <= 1.0:
        value = diameter_from_h_albedo(h_v, assumed_albedo)
        return [_result(
            "physical.diameter_h_albedo",
            inputs={"H": h_v, "albedo": assumed_albedo, "albedo_kind": "assumed"},
            value=value,
            status=STATUS_ESTIMATED,
            source="H and assumed albedo",
            reason=f"albedo assumed as {assumed_albedo:g}; this is an estimate, not a measurement",
            measured=False,
        )]
    return [_result(
        "physical.diameter_h_albedo",
        inputs={"H": h_v, "albedo": None},
        value=None,
        status=STATUS_NOT_CALCULABLE,
        source="H-albedo relation",
        reason=(
            "albedo is unavailable. A diameter estimate needs an assumed albedo; "
            "none is applied automatically."
        ),
    )]


def compute_accessibility(min_dv, min_dv_duration, min_duration, min_duration_dv) -> list[dict]:
    dv = finite(min_dv)
    duration = finite(min_dv_duration)
    if dv is None:
        return [_result(
            "accessibility.min_dv",
            inputs={"min_dv_km_s": None},
            value=None,
            status=STATUS_NOT_CALCULABLE,
            source="NASA/JPL NHATS",
            reason="no trajectory opportunity is recorded for this object under the query constraints",
        )]
    notes = []
    if min_duration is not None and min_duration_dv is not None:
        notes.append(
            "The minimum-duration opportunity is separate: its delta-v "
            f"({finite(min_duration_dv):g} km/s) belongs to a different trajectory."
        )
    return [_result(
        "accessibility.min_dv",
        inputs={
            "min_dv_km_s": dv,
            "min_dv_duration_days": finite(min_dv_duration),
            "min_duration_days": finite(min_duration),
            "min_duration_dv_km_s": finite(min_duration_dv),
        },
        value=dv,
        status=STATUS_VERIFIED,
        source="NASA/JPL NHATS summary (source value, not inferred)",
        notes=notes,
    )]


# ---------------------------------------------------------------------------
# Profile assembly
# ---------------------------------------------------------------------------
def _section(title: str, key: str, items: list[dict], note: str | None = None) -> dict:
    statuses = [item["status"] for item in items]
    if any(s == STATUS_FAILED for s in statuses):
        overall = STATUS_FAILED
    elif any(s == STATUS_NOT_CALCULABLE for s in statuses):
        overall = STATUS_PARTIAL
    elif any(s == STATUS_ESTIMATED for s in statuses):
        overall = STATUS_ESTIMATED
    elif items and all(s == STATUS_VERIFIED for s in statuses):
        overall = STATUS_VERIFIED
    elif items:
        overall = STATUS_CALCULATED
    else:
        overall = STATUS_NOT_CALCULABLE
    return {"key": key, "title": title, "status": overall, "note": note, "items": items}


def build_catalogue_profile(record, assumed_albedo: float | None = None) -> dict:
    """Profile for one broad-catalogue object (no trajectory data domain)."""
    a, e, i = finite(record.a_au), finite(record.e), finite(record.i_deg)
    q, ad = finite(record.q_au), finite(record.ad_au)
    h, albedo = finite(record.h_mag), finite(record.albedo)
    orbital = compute_orbital(a, e, q, ad, i)
    physical = compute_physical(h, albedo, record.diameter_km, record.diameter_source,
                                assumed_albedo=assumed_albedo)
    source_fields = [
        ("Official designation", record.pdes, "NASA/JPL SBDB"),
        ("Stable identifier (SPK-ID)", record.spkid, "NASA/JPL SBDB"),
        ("Name", record.name, "NASA/JPL SBDB"),
        ("Orbital classification (published)", record.orbit_class, "NASA/JPL SBDB"),
        ("Orbital group (derived)", record.orbit_group, "derived from a and q"),
        ("Semi-major axis", record.a_au, "AU"),
        ("Eccentricity", record.e, "—"),
        ("Inclination", record.i_deg, "degrees"),
        ("Longitude of ascending node", record.om_deg, "degrees"),
        ("Argument of perihelion", record.w_deg, "degrees"),
        ("Mean anomaly", record.ma_deg, "degrees"),
        ("Perihelion distance", record.q_au, "AU"),
        ("Aphelion distance", record.ad_au, "AU"),
        ("Orbital period", record.period_days, "days"),
        ("Absolute magnitude H", record.h_mag, "mag"),
        ("Diameter (published)", record.diameter_km, "km"),
        ("Geometric albedo", record.albedo, "—"),
        ("Orbit condition code", record.condition_code, "code 0-9"),
    ]
    source_values = [
        {
            "label": label,
            "value": value,
            "unit": unit,
            "status": STATUS_VERIFIED if value is not None else STATUS_PARTIAL,
            "source": "NASA/JPL SBDB catalogue snapshot",
            "measured": value is not None,
        }
        for label, value, unit in source_fields
    ]
    warnings = validate_elements(a, e, i, q, ad)
    mismatches = []
    derived_group = next((x["value"] for x in orbital if x["calculation_id"] == "orbital.group_check"), None)
    if derived_group and record.orbit_group and derived_group != record.orbit_group:
        mismatches.append(
            f"derived group {derived_group} differs from the published group {record.orbit_group}"
        )
    reliability = {
        "missing_inputs": list(record.missing_fields or []),
        "source_conflicts": mismatches,
        "validation_warnings": warnings,
        "calculations_without_inputs": [
            item["calculation_id"] for item in orbital + physical
            if item["status"] == STATUS_NOT_CALCULABLE
        ],
        "data_source": record.data_source,
        "catalogue_snapshot": None,
    }
    profile = {
        "identity": {
            "designation": record.pdes,
            "full_name": record.full_name,
            "stable_id": record.spkid,
            "domain": "SBDB near-Earth catalogue",
            "classification": record.orbit_class,
            "group": record.orbit_group,
            "pha": record.pha,
            "calculation_version": CALCULATION_VERSION,
        },
        "sections": [
            _section("Original observations and properties", "source", source_values),
            _section("Calculated orbital properties", "orbital", orbital),
            _section("Physical-property analysis", "physical", physical),
            _section(
                "Mission accessibility", "accessibility",
                compute_accessibility(None, None, None, None),
                note=(
                    "This object belongs to the broad SBDB catalogue. NHATS trajectory "
                    "opportunities are a separate dataset and are not inferred here."
                ),
            ),
            _section("Khagolanvesh analysis", "analysis", [], note=(
                "No decision score exists for catalogue objects: scores are computed "
                "only inside a defined NHATS mission-target population."
            )),
        ],
        "reliability": reliability,
        "status_summary": {},
        "assumed_albedo": assumed_albedo,
    }
    profile["status_summary"] = {s["key"]: s["status"] for s in profile["sections"]}
    profile["input_digest"] = digest({
        "spkid": record.spkid,
        "version": CALCULATION_VERSION,
        "orbital": [(x["calculation_id"], x["value"], x["status"]) for x in orbital],
        "physical": [(x["calculation_id"], x["value"], x["status"]) for x in physical],
        "assumed_albedo": assumed_albedo,
    })
    return profile
