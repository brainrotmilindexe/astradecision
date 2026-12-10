"""Knowledge layer: concepts, an interactive tree and unified search.

This module does not compute science. It reads the computation profile produced
by ``provenance.build_profile`` and the calculation registry, and organizes the
same values into progressive explanations. A value in the tree is the value in
the profile, which is the value on the website and in the research snapshot.
"""
from __future__ import annotations

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models import Asteroid, NeoObject
from app.services import analysis, calculations as calc, neo_catalog, provenance

# ---------------------------------------------------------------------------
# Concepts
# ---------------------------------------------------------------------------
#: Plain-language glossary shared by tooltips and search. Each entry carries a
#: plain explanation, a technical definition, an optional formula and a source.
CONCEPTS: list[dict] = [
    {
        "id": "neo", "term": "Near-Earth object (NEO)", "aliases": ["near earth object"],
        "category": "Population",
        "plain": "An asteroid or comet whose orbit brings it close to Earth.",
        "technical": "A small Solar System body with perihelion distance q < 1.3 AU.",
        "formula": None,
        "source": "NASA/JPL CNEOS definition of near-Earth objects.",
        "page": "/catalog",
    },
    {
        "id": "pha", "term": "Potentially hazardous asteroid (PHA)", "aliases": ["pha", "hazardous"],
        "category": "Population",
        "plain": "An asteroid large enough and close enough to Earth's orbit to be watched carefully.",
        "technical": (
            "A near-Earth asteroid with absolute magnitude H <= 22 and a minimum orbit "
            "intersection distance below 0.05 AU. It is a watchlist class, not a prediction of impact."
        ),
        "formula": None,
        "source": "NASA/JPL CNEOS PHA definition.",
        "page": "/catalog",
    },
    {
        "id": "semi-major-axis", "term": "Semi-major axis (a)", "aliases": ["semi major axis", "a"],
        "category": "Orbit",
        "plain": "The average size of an orbit. It sets how long one lap around the Sun takes.",
        "technical": "Half the longest diameter of the orbital ellipse, in astronomical units (AU).",
        "formula": "T = 2 pi sqrt(a^3 / mu_sun)",
        "source": "JPL SBDB osculating elements; ASTRADECISION calculation orbital.period.",
        "page": "/orbits",
    },
    {
        "id": "eccentricity", "term": "Eccentricity (e)", "aliases": ["eccentricity", "eccentric"],
        "category": "Orbit",
        "plain": "How stretched an orbit is. Zero is a circle; values near 1 are very elongated.",
        "technical": (
            "A dimensionless shape parameter of the orbit, 0 <= e < 1 for a bound ellipse. "
            "It relates the perihelion and aphelion distances to the semi-major axis."
        ),
        "formula": "q = a (1 - e)   and   Q = a (1 + e)",
        "source": "JPL SBDB osculating elements; ASTRADECISION calculations orbital.perihelion and orbital.aphelion.",
        "page": "/orbits",
    },
    {
        "id": "inclination", "term": "Inclination (i)", "aliases": ["inclination", "tilt"],
        "category": "Orbit",
        "plain": "How much an orbit is tilted compared with Earth's orbital plane.",
        "technical": "The angle between the orbital plane and the ecliptic, in degrees, from 0 to 180.",
        "formula": None,
        "source": "JPL SBDB osculating elements.",
        "page": "/orbits",
    },
    {
        "id": "perihelion", "term": "Perihelion distance (q)", "aliases": ["perihelion", "closest to sun"],
        "category": "Orbit",
        "plain": "The closest point of the orbit to the Sun.",
        "technical": "The smallest heliocentric distance on the orbit, in AU.",
        "formula": "q = a (1 - e)",
        "source": "Derived by ASTRADECISION from JPL a and e, and compared with the published q.",
        "page": "/orbits",
    },
    {
        "id": "aphelion", "term": "Aphelion distance (Q)", "aliases": ["aphelion", "farthest from sun"],
        "category": "Orbit",
        "plain": "The farthest point of the orbit from the Sun.",
        "technical": "The largest heliocentric distance on the orbit, in AU.",
        "formula": "Q = a (1 + e)",
        "source": "Derived by ASTRADECISION from JPL a and e.",
        "page": "/orbits",
    },
    {
        "id": "orbital-period", "term": "Orbital period (T)", "aliases": ["period", "year", "orbital period"],
        "category": "Orbit",
        "plain": "The time for one full orbit around the Sun.",
        "technical": "Two-body period from Kepler's third law, in days; planetary perturbations are ignored.",
        "formula": "T = 2 pi sqrt(a^3 / mu_sun),  mu_sun = 2.959122082855911e-4 AU^3/day^2",
        "source": "ASTRADECISION calculation orbital.period.",
        "page": "/orbits",
    },
    {
        "id": "mean-motion", "term": "Mean motion (n)", "aliases": ["mean motion"],
        "category": "Orbit",
        "plain": "How fast the orbit turns, measured in degrees per day.",
        "technical": "The average angular rate of the object along its orbit.",
        "formula": "n = 360 / T",
        "source": "ASTRADECISION calculation orbital.mean_motion.",
        "page": "/orbits",
    },
    {
        "id": "orbital-group", "term": "Orbital group", "aliases": ["apollo", "amor", "aten", "atira", "orbit class"],
        "category": "Orbit",
        "plain": "A family name for near-Earth orbits, based on size and how close they come to Earth.",
        "technical": (
            "Atira: a < 1 and Q < 0.983. Aten: a < 1 and Q >= 0.983. "
            "Apollo: a >= 1 and q <= 1.017. Amor: 1.017 < q < 1.3 (AU)."
        ),
        "formula": None,
        "source": "Conventional JPL near-Earth orbit classes; ASTRADECISION calculation orbital.group_check.",
        "page": "/catalog",
    },
    {
        "id": "absolute-magnitude", "term": "Absolute magnitude (H)", "aliases": ["absolute magnitude", "h magnitude", "brightness"],
        "category": "Physical",
        "plain": "A measure of how bright the object would look from a fixed distance; smaller means larger.",
        "technical": "The apparent magnitude at 1 AU from the Sun and 1 AU from the observer, at zero phase angle.",
        "formula": "D = 1329 / sqrt(p_V) * 10^(-H/5)",
        "source": "JPL SBDB physical parameters.",
        "page": "/catalog",
    },
    {
        "id": "albedo", "term": "Geometric albedo (p_V)", "aliases": ["albedo", "reflectivity"],
        "category": "Physical",
        "plain": "The fraction of sunlight the surface reflects.",
        "technical": "Geometric visual albedo, dimensionless, between 0 and 1. It is measured for a minority of objects.",
        "formula": "D = 1329 / sqrt(p_V) * 10^(-H/5)",
        "source": "JPL SBDB physical parameters.",
        "page": "/catalog",
    },
    {
        "id": "diameter", "term": "Diameter (D)", "aliases": ["diameter", "size", "how big"],
        "category": "Physical",
        "plain": "How wide the asteroid is, in kilometres. For many asteroids it is estimated, not measured.",
        "technical": (
            "Published diameter when available. Otherwise derived from H and a measured albedo "
            "(Calculated) or an explicitly assumed albedo (Estimated). A missing albedo gives no value."
        ),
        "formula": "D = 1329 / sqrt(p_V) * 10^(-H/5)",
        "source": "JPL SBDB; ASTRADECISION calculation physical.diameter_h_albedo.",
        "page": "/catalog",
    },
    {
        "id": "condition-code", "term": "Orbit condition code (OCC)", "aliases": ["occ", "condition code", "orbit uncertainty"],
        "category": "Reliability",
        "plain": "How well the orbit is known. 0 is a very well-determined orbit; 9 is very uncertain.",
        "technical": "JPL orbit condition code from 0 to 9. It describes the fit quality, not navigation risk.",
        "formula": None,
        "source": "JPL SBDB condition code.",
        "page": "/methodology",
    },
    {
        "id": "delta-v", "term": "Delta-v (Δv)", "aliases": ["delta-v", "delta v", "dv", "fuel", "cost"],
        "category": "Mission",
        "plain": "The total change in speed a spacecraft needs. Lower is easier.",
        "technical": (
            "Minimum total mission delta-v from NASA/JPL NHATS for the recorded launch, stay and "
            "duration envelope, in km/s. It is trajectory-specific and never inferred from orbital elements."
        ),
        "formula": None,
        "source": "NASA/JPL NHATS summary field min_dv.dv, stored in the research snapshot.",
        "page": "/mission-lab",
    },
    {
        "id": "mission-duration", "term": "Mission duration", "aliases": ["duration", "trip time", "round trip"],
        "category": "Mission",
        "plain": "The total round-trip time of the minimum-delta-v opportunity, in days.",
        "technical": (
            "Taken from the same NHATS opportunity as the reported delta-v. The separate "
            "minimum-duration opportunity is reported independently and never combined with it."
        ),
        "formula": None,
        "source": "NASA/JPL NHATS summary field min_dv.dur.",
        "page": "/mission-lab",
    },
    {
        "id": "launch-window", "term": "Launch window", "aliases": ["launch window", "when to launch"],
        "category": "Mission",
        "plain": "The date range in which a mission can launch for the recorded trajectory search.",
        "technical": "The NHATS query interval; results are only valid for the recorded interval.",
        "formula": None,
        "source": "Recorded NHATS query parameters in the dataset snapshot.",
        "page": "/mission-lab",
    },
    {
        "id": "stay-duration", "term": "Stay duration", "aliases": ["stay", "time at asteroid"],
        "category": "Mission",
        "plain": "The minimum time the spacecraft stays at the asteroid in the trajectory search.",
        "technical": "NHATS query constraint; it changes the available opportunities.",
        "formula": None,
        "source": "Recorded NHATS query parameters.",
        "page": "/mission-lab",
    },
    {
        "id": "normalization", "term": "Normalisation", "aliases": ["normalization", "normalisation", "scaling"],
        "category": "Decision",
        "plain": "A way to put criteria with different units on the same 0-to-1 scale before scoring.",
        "technical": (
            "Min-max maps the population range to [0, 1]; percentile maps average ranks. "
            "Cost criteria are inverted so that higher is always better."
        ),
        "formula": "z = (x - min) / (max - min), inverted for cost criteria",
        "source": "ASTRADECISION math_engine.normalize_matrix.",
        "page": "/methodology",
    },
    {
        "id": "weight", "term": "Criterion weight", "aliases": ["weight", "priority", "preference"],
        "category": "Decision",
        "plain": "How much you care about each criterion. Weights are a preference, not a fact.",
        "technical": "Non-negative weights that sum to 1 across the active criteria.",
        "formula": "sum_j w_j = 1,  w_j >= 0",
        "source": "ASTRADECISION decision engine configuration.",
        "page": "/mission-lab",
    },
    {
        "id": "weighted-score", "term": "Composite score", "aliases": ["score", "weighted sum", "ranking"],
        "category": "Decision",
        "plain": "A single number that combines the criteria using your weights.",
        "technical": (
            "Weighted sum of direction-corrected normalised criterion values. It orders candidates "
            "within one population and is not mission feasibility."
        ),
        "formula": "S_i = sum_j w_j z_ij",
        "source": "ASTRADECISION calculation analysis.weighted_score.",
        "page": "/mission-lab",
    },
    {
        "id": "pareto", "term": "Pareto efficiency", "aliases": ["pareto", "trade-off", "non-dominated", "frontier"],
        "category": "Decision",
        "plain": "A candidate is Pareto-efficient when no other candidate is better on every criterion.",
        "technical": (
            "Non-dominated point in the direction-corrected criterion space. Efficiency is relative "
            "to the active criteria and the analysed population."
        ),
        "formula": "x dominates y if x_j >= y_j for all j and x_j > y_j for at least one j",
        "source": "ASTRADECISION math_engine.pareto_dominance.",
        "page": "/trade-offs",
    },
    {
        "id": "sensitivity", "term": "Sensitivity analysis", "aliases": ["sensitivity", "weight sweep"],
        "category": "Decision",
        "plain": "A test of how much the ranking changes when the weights change.",
        "technical": "One-at-a-time weight sweeps with Spearman rank correlation and top-k overlap against the base ranking.",
        "formula": "rho = Spearman(rank_base, rank_sweep)",
        "source": "ASTRADECISION math_engine.weight_sensitivity.",
        "page": "/robustness",
    },
    {
        "id": "monte-carlo", "term": "Monte Carlo weight simulation", "aliases": ["monte carlo", "simulation", "robustness", "dirichlet"],
        "category": "Decision",
        "plain": "Many alternate weight sets are tested to see how often each candidate wins.",
        "technical": (
            "Weights are drawn from a Dirichlet(1) distribution with a seeded generator; each draw "
            "re-ranks the fixed population. Frequencies describe preference uncertainty, not physical probability."
        ),
        "formula": "w ~ Dirichlet(alpha),  alpha_j = 1",
        "source": "ASTRADECISION monte_carlo.monte_carlo_weights.",
        "page": "/robustness",
    },
    {
        "id": "rank-correlation", "term": "Rank correlation", "aliases": ["spearman", "kendall", "rank correlation"],
        "category": "Statistics",
        "plain": "A number from -1 to 1 that says how similar two rankings are.",
        "technical": "Spearman rho is the Pearson correlation of average ranks; Kendall tau-b corrects for ties.",
        "formula": "rho = corr(rank(x), rank(y))",
        "source": "ASTRADECISION math_engine.spearman_rank_correlation and kendall_tau_b.",
        "page": "/robustness",
    },
    {
        "id": "top-k-overlap", "term": "Top-k overlap", "aliases": ["overlap", "top k"],
        "category": "Statistics",
        "plain": "The fraction of the leading candidates that two rankings share.",
        "technical": "Size of the intersection of the two top-k sets divided by k.",
        "formula": "overlap = |A_k ∩ B_k| / k",
        "source": "ASTRADECISION math_engine.top_k_overlap.",
        "page": "/robustness",
    },
    {
        "id": "snapshot", "term": "Research snapshot", "aliases": ["snapshot", "evidence bundle"],
        "category": "Research",
        "plain": "A saved copy of one analysis: the data, the settings, the seed and every result.",
        "technical": "Immutable record with dataset version, configuration, calculation version and a SHA-256 checksum.",
        "formula": None,
        "source": "ASTRADECISION research_snapshots table.",
        "page": "/research-studio",
    },
    {
        "id": "provenance", "term": "Provenance", "aliases": ["provenance", "traceability", "audit"],
        "category": "Research",
        "plain": "The record of where a number came from and how it was computed.",
        "technical": "Append-only calculation records with inputs, formula, version, status and a digest.",
        "formula": None,
        "source": "ASTRADECISION calculation_records table.",
        "page": "/research-studio",
    },
    {
        "id": "checksum", "term": "Checksum", "aliases": ["checksum", "hash", "reproduce"],
        "category": "Research",
        "plain": "A fingerprint of a result. If the fingerprint matches, the result is the same.",
        "technical": "SHA-256 over the canonicalised snapshot outputs, excluding timestamps and durations.",
        "formula": "sha256(canonical_json(outputs))",
        "source": "ASTRADECISION research_data.checksum.",
        "page": "/research-studio",
    },
    {
        "id": "seed", "term": "Random seed", "aliases": ["seed", "reproducible random"],
        "category": "Research",
        "plain": "A fixed starting number that makes a random simulation repeatable.",
        "technical": "Seed passed to numpy default_rng before the Dirichlet draws.",
        "formula": None,
        "source": "ASTRADECISION Monte Carlo configuration.",
        "page": "/robustness",
    },
    {
        "id": "nhats", "term": "NHATS", "aliases": ["nhats", "accessible targets"],
        "category": "Source",
        "plain": "A NASA/JPL study that lists asteroids a crewed mission could reach.",
        "technical": "Near-Earth Object Human Space Flight Accessible Targets Study; trajectory opportunities under stated constraints.",
        "formula": None,
        "source": "https://ssd-api.jpl.nasa.gov/doc/nhats.html",
        "page": "/pipeline",
    },
    {
        "id": "sbdb", "term": "SBDB", "aliases": ["sbdb", "small body database"],
        "category": "Source",
        "plain": "NASA/JPL's database of small bodies such as asteroids and comets.",
        "technical": "Small-Body Database, queried through the documented sbdb_query API.",
        "formula": None,
        "source": "https://ssd-api.jpl.nasa.gov/doc/sbdb_query.html",
        "page": "/catalog",
    },
    {
        "id": "h-g", "term": "H-G photometric system", "aliases": ["h-g", "phase function"],
        "category": "Physical",
        "plain": "The standard brightness model used to turn an observed magnitude into a size estimate.",
        "technical": "Bowell et al. (1989) H-G phase function, with slope parameter G; the diameter relation uses H and geometric albedo.",
        "formula": "D = 1329 / sqrt(p_V) * 10^(-H/5)",
        "source": "Bowell, E. et al. (1989), Asteroids II, 524-556.",
        "page": "/methodology",
    },
    {
        "id": "e1", "term": "Experiment E1: accessibility constraints", "aliases": ["e1", "experiment 1"],
        "category": "Experiment",
        "plain": "Tests how a wider delta-v and duration envelope changes the candidate population.",
        "technical": "Recorded comparison of a focused and a broader NHATS acquisition with fixed criteria and weights.",
        "formula": None,
        "source": "ASTRADECISION recorded experiment bundle.",
        "page": "/research-studio",
    },
    {
        "id": "e2", "term": "Experiment E2: weight sensitivity", "aliases": ["e2", "experiment 2"],
        "category": "Experiment",
        "plain": "Tests how the ranking responds when preference weights change.",
        "technical": "One-at-a-time weight sweeps and normalisation comparison on a fixed population.",
        "formula": None,
        "source": "ASTRADECISION research bundle, sensitivity block.",
        "page": "/research-studio",
    },
    {
        "id": "e3", "term": "Experiment E3: Monte Carlo robustness", "aliases": ["e3", "experiment 3"],
        "category": "Experiment",
        "plain": "Tests how often each candidate wins under many random weight sets.",
        "technical": "Seeded Dirichlet weight perturbation with rank stability and top-1 frequencies.",
        "formula": None,
        "source": "ASTRADECISION research bundle, monte_carlo block.",
        "page": "/research-studio",
    },
    {
        "id": "e4", "term": "Experiment E4: Pareto trade-offs",
        "aliases": ["e4", "experiment 4", "pareto", "non-dominated", "trade-off"],
        "category": "Experiment",
        "plain": "Finds the candidates that are not beaten on every criterion at once.",
        "technical": "Non-dominated frontier on the direction-corrected criterion matrix.",
        "formula": None,
        "source": "ASTRADECISION research bundle, pareto block.",
        "page": "/research-studio",
    },
    {
        "id": "e5", "term": "Experiment E5: dataset-size sensitivity", "aliases": ["e5", "experiment 5"],
        "category": "Experiment",
        "plain": "Tests how the population size changes the outcome. It needs two complete datasets.",
        "technical": "Requires two acquisitions; the platform stores one active NHATS snapshot, so E5 reports itself unavailable.",
        "formula": None,
        "source": "ASTRADECISION experiment registry.",
        "page": "/research-studio",
    },
    {
        "id": "e6", "term": "Experiment E6: alternative ranking methods", "aliases": ["e6", "experiment 6"],
        "category": "Experiment",
        "plain": "Checks whether simpler ranking rules agree with the weighted model.",
        "technical": "Single-criterion rankings and equal weights compared by Spearman rho and top-k overlap.",
        "formula": None,
        "source": "ASTRADECISION research bundle, alternative_methods block.",
        "page": "/research-studio",
    },
]

CONCEPT_BY_ID = {concept["id"]: concept for concept in CONCEPTS}

#: Static page registry for search results.
PAGES = [
    {"href": "/", "title": "Start here", "description": "What Astredecision is and where to begin."},
    {"href": "/overview", "title": "Mission intelligence overview", "description": "Current population, leaderboard and dataset health."},
    {"href": "/catalog", "title": "NEO catalogue", "description": "Browse the SBDB near-Earth object catalogue."},
    {"href": "/explore", "title": "Relationship explorer", "description": "Compare orbital and physical properties across the catalogue."},
    {"href": "/orbits", "title": "Orbit workspace", "description": "Draw and compare up to six orbits."},
    {"href": "/asteroids", "title": "Asteroid explorer", "description": "Search and inspect NHATS candidate profiles."},
    {"href": "/mission-lab", "title": "Mission profile lab", "description": "Change criteria and weights; recalculate the ranking."},
    {"href": "/scenarios", "title": "Scenario workspace", "description": "Save, run and report a screening configuration."},
    {"href": "/trade-offs", "title": "Trade-offs and Pareto", "description": "See which candidates are non-dominated and why."},
    {"href": "/robustness", "title": "Robustness lab", "description": "Monte Carlo weight simulation and rank stability."},
    {"href": "/compare", "title": "Candidate comparison", "description": "Compare selected candidates side by side."},
    {"href": "/learn", "title": "Knowledge tree", "description": "Branch from a concept to the exact calculation and source."},
    {"href": "/search", "title": "Search", "description": "Search asteroids, concepts, calculations, experiments and pages."},
    {"href": "/research", "title": "Research and export", "description": "Recorded results and downloadable evidence."},
    {"href": "/research-studio", "title": "Research studio", "description": "Computation profiles, snapshots and manuscript generation."},
    {"href": "/themes", "title": "Theme gallery", "description": "Browse all 100 visual themes."},
    {"href": "/methodology", "title": "Methodology", "description": "Equations, assumptions and limitations."},
    {"href": "/data-audit", "title": "Data and audit", "description": "Provenance, validation and source health."},
    {"href": "/pipeline", "title": "Pipeline control", "description": "Acquire data and follow jobs."},
    {"href": "/tracker", "title": "NEO tracker", "description": "Upcoming close approaches."},
]


def concept_payload() -> dict:
    return {
        "count": len(CONCEPTS),
        "concepts": CONCEPTS,
        "note": (
            "These definitions describe the same quantities the calculation registry "
            "produces. They are explanations, not alternative values."
        ),
    }


def concept(concept_id: str) -> dict:
    item = CONCEPT_BY_ID.get(concept_id)
    if item is None:
        raise LookupError(f"concept '{concept_id}' not found")
    return item


# ---------------------------------------------------------------------------
# Tree
# ---------------------------------------------------------------------------
def _node(node_id: str, label: str, level: int, summary: str, *,
          value=None, unit: str = "", status: str | None = None,
          detail: str | None = None, formula: str | None = None,
          source: str | None = None, concept_id: str | None = None,
          links: list[dict] | None = None, children: list[dict] | None = None) -> dict:
    return {
        "id": node_id,
        "label": label,
        "level": level,
        "summary": summary,
        "value": value,
        "unit": unit,
        "status": status,
        "detail": detail,
        "formula": formula,
        "source": source,
        "concept_id": concept_id,
        "links": links or [],
        "children": children or [],
    }


def _definition_children(concept_id: str, actual: dict | None = None) -> list[dict]:
    spec = CONCEPT_BY_ID.get(concept_id)
    if spec is None:
        return []
    children = [
        _node(f"{concept_id}.meaning", "What it means", 3, spec["plain"],
              detail=spec["technical"], concept_id=concept_id),
    ]
    if spec.get("formula"):
        children.append(_node(f"{concept_id}.formula", "Mathematical definition", 3,
                              spec["formula"], formula=spec["formula"],
                              source=spec["source"], concept_id=concept_id))
    if actual:
        children.append(_node(f"{concept_id}.value", "This asteroid", 3,
                              f"{actual['label']}: {actual['display']}",
                              value=actual["value"], unit=actual["unit"],
                              status=actual["status"], source=actual["source"],
                              concept_id=concept_id))
    children.append(_node(f"{concept_id}.source", "Source and reliability", 3,
                          spec["source"], source=spec["source"], concept_id=concept_id))
    return children


def _display(item: dict) -> str:
    value = item.get("value")
    if value is None:
        return "not available"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        digits = 6 if abs(value) < 1 else 3
        return f"{value:.{digits}g} {item.get('unit') or ''}".strip()
    return f"{value} {item.get('unit') or ''}".strip()


def _section_nodes(profile: dict, section_key: str, concept_map: dict[str, str],
                   level: int = 2) -> list[dict]:
    section = next((s for s in profile["sections"] if s["key"] == section_key), None)
    if section is None:
        return []
    nodes = []
    for index, item in enumerate(section["items"]):
        calc_id = item["calculation_id"]
        concept_id = concept_map.get(calc_id)
        label = item.get("name") or item.get("label") or calc_id
        node_id = f"{section_key}.{calc_id.replace('.', '-')}.{index}"
        children = []
        if concept_id:
            actual = {
                "label": label,
                "display": _display(item),
                "value": item.get("value"),
                "unit": item.get("unit") or "",
                "status": item.get("status"),
                "source": item.get("source") or "",
            }
            children = _definition_children(concept_id, actual)
        if item.get("notes"):
            children.append(_node(f"{node_id}.note", "Notes", 3,
                                  " · ".join(item["notes"])))
        if item.get("reason"):
            children.append(_node(f"{node_id}.reason", "Why a value is absent", 3,
                                  item["reason"]))
        nodes.append(_node(
            node_id,
            label,
            level,
            item.get("reason") or _display(item),
            value=item.get("value"),
            unit=item.get("unit") or "",
            status=item.get("status"),
            detail=item.get("source"),
            formula=item.get("equation"),
            source=item.get("source"),
            concept_id=concept_id,
            children=children,
        ))
    return nodes


ORBIT_CONCEPTS = {
    "orbital.perihelion": "perihelion",
    "orbital.aphelion": "aphelion",
    "orbital.period": "orbital-period",
    "orbital.mean_motion": "mean-motion",
    "orbital.specific_energy": "semi-major-axis",
    "orbital.group_check": "orbital-group",
}
PHYSICAL_CONCEPTS = {"physical.diameter_h_albedo": "diameter"}
ACCESS_CONCEPTS = {"accessibility.min_dv": "delta-v"}


def build_tree(db: Session, identifier: str) -> dict:
    profile = provenance.build_profile(db, identifier)
    identity = profile["identity"]
    designation = identity["designation"]
    designation_slug = designation.replace(" ", "_").replace("/", "-")

    source = next(s for s in profile["sections"] if s["key"] == "source")
    value_by_label = {item["label"]: item for item in source["items"]}

    def source_node(label: str, concept_id: str | None = None) -> dict | None:
        item = value_by_label.get(label)
        if item is None:
            return None
        children = _definition_children(concept_id) if concept_id else []
        return _node(
            f"source.{label}", label, 2,
            _display(item),
            value=item.get("value"), unit=item.get("unit") or "",
            status=item.get("status"), source=item.get("source"),
            concept_id=concept_id, children=children,
        )

    identity_children = [
        node for node in (
            source_node("Official designation"),
            source_node("Stable identifier (SPK-ID)"),
            source_node("Name"),
            source_node("Orbital classification (published)", "orbital-group"),
            source_node("Diameter (published)", "diameter"),
        ) if node is not None
    ]

    orbit_children = _section_nodes(profile, "orbital", ORBIT_CONCEPTS)
    for node in orbit_children:
        if node["id"].endswith("orbital-eccentricity"):
            node["children"] = _definition_children("eccentricity")
    # Eccentricity is a source element, not a derived calculation, so add it
    # explicitly from the published record.
    eccentricity = value_by_label.get("Eccentricity")
    if eccentricity is not None:
        orbit_children.insert(1, _node(
            "orbit.eccentricity", "Eccentricity", 2, _display(eccentricity),
            value=eccentricity.get("value"), unit="", status=eccentricity.get("status"),
            source=eccentricity.get("source"), concept_id="eccentricity",
            children=_definition_children("eccentricity", {
                "label": "Eccentricity",
                "display": _display(eccentricity),
                "value": eccentricity.get("value"),
                "unit": "",
                "status": eccentricity.get("status"),
                "source": eccentricity.get("source") or "",
            }),
        ))

    physical_children = _section_nodes(profile, "physical", PHYSICAL_CONCEPTS)
    access_children = _section_nodes(profile, "accessibility", ACCESS_CONCEPTS)

    analysis_children: list[dict] = []
    analysis_section = next(s for s in profile["sections"] if s["key"] == "analysis")
    for index, item in enumerate(analysis_section["items"]):
        node_id = f"analysis.{item['calculation_id'].replace('.', '-')}.{index}"
        children = []
        if item.get("assumptions"):
            children.append(_node(f"{node_id}.assumptions", "Assumptions", 3,
                                  "; ".join(item["assumptions"])))
        if item.get("notes"):
            children.append(_node(f"{node_id}.notes", "Recorded notes", 3,
                                  " · ".join(item["notes"])))
        concept = ("weighted-score" if item["calculation_id"] == "analysis.weighted_score"
                   else "weight")
        analysis_children.append(_node(
            node_id, item.get("name") or item["calculation_id"], 2,
            _display(item), value=item.get("value"), unit=item.get("unit") or "",
            status=item.get("status"), formula=item.get("equation"),
            source=item.get("source"), concept_id=concept,
            children=_definition_children(concept) + children,
        ))
    if not analysis_children:
        analysis_children.append(_node(
            "analysis.none", "No decision score", 2,
            analysis_section.get("note") or "No analysis is available for this object.",
            status=analysis_section.get("status"), concept_id="weighted-score",
            children=_definition_children("weighted-score"),
        ))

    evidence_children = [
        _node("evidence.profile", "Full computation profile", 2,
              "Every source value, derived value, unit, assumption and validation status.",
              links=[{"label": "Open the computation profile", "href": f"/learn?object={designation_slug}&detail=1"}]),
        _node("evidence.research", "Research evidence", 2,
              "Snapshots, checksums and generated manuscripts that use this data.",
              links=[{"label": "Research studio", "href": "/research-studio"},
                     {"label": "Data and audit", "href": "/data-audit"}]),
    ]

    tree = _node(
        f"asteroid.{designation}", designation, 1,
        "Start with identity, then open only the branch you need.",
        detail=f"{identity.get('full_name') or designation} · calculation version {identity['calculation_version']}",
        source=", ".join(identity.get("domains") or []),
        links=[{"label": "Open asteroid record", "href": (
            f"/catalog/{profile['catalogue_spkid']}" if profile.get("catalogue_spkid")
            else f"/asteroids/{profile.get('nhats_candidate_id')}")}],
        children=[
            _node("identity", "Identity", 2,
                  f"{designation} is classified as {identity.get('classification') or 'not classified'}.",
                  concept_id="neo", children=identity_children),
            _node("orbit", "Orbit", 2,
                  "How the asteroid moves around the Sun, from published elements.",
                  concept_id="eccentricity", children=orbit_children),
            _node("physical", "Physical properties", 2,
                  "What is known about the body itself, and what remains an estimate.",
                  concept_id="diameter", children=physical_children),
            _node("accessibility", "Mission accessibility", 2,
                  "Trajectory-specific opportunities. Not inferred from the orbit.",
                  concept_id="delta-v", children=access_children),
            _node("analysis", "Astredecision analysis", 2,
                  "How the candidate scores under the default criteria, and why.",
                  concept_id="weighted-score", children=analysis_children),
            _node("evidence", "Research evidence", 2,
                  "Trace this value to its calculation record and research output.",
                  children=evidence_children),
        ],
    )
    return {
        "object": designation,
        "identity": identity,
        "status_summary": profile["status_summary"],
        "input_digest": profile["input_digest"],
        "tree": tree,
        "note": (
            "Every value in this tree is read from the computation profile. "
            "The tree organizes values; it never computes its own."
        ),
    }


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------
def _match(text: str, query: str) -> bool:
    return query in (text or "").lower()


def search(db: Session, query: str, limit: int = 8) -> dict:
    text = (query or "").strip()
    if len(text) < 2:
        raise ValueError("search needs at least two characters")
    needle = text.lower()

    concepts = []
    for item in CONCEPTS:
        haystack = " ".join([item["term"], " ".join(item.get("aliases") or []),
                             item["plain"], item["technical"]])
        if _match(haystack, needle):
            concepts.append({
                "id": item["id"], "title": item["term"], "category": item["category"],
                "summary": item["plain"], "href": f"/learn?concept={item['id']}",
                "match": "concept",
            })

    registry = []
    for spec in calc.REGISTRY.values():
        haystack = f"{spec.name} {spec.id} {spec.category} {spec.equation}"
        if _match(haystack, needle):
            registry.append({
                "id": spec.id, "title": spec.name, "category": spec.category,
                "summary": spec.equation, "href": "/research-studio",
                "match": "calculation",
            })

    experiments = []
    for item in CONCEPTS:
        if item["category"] == "Experiment" and _match(
            " ".join([item["term"], item["plain"], item["technical"]]), needle
        ):
            experiments.append({
                "id": item["id"], "title": item["term"], "category": "Experiment",
                "summary": item["plain"], "href": "/research-studio", "match": "experiment",
            })

    page_hits = {
        page["href"]: page
        for page in PAGES
        if _match(f"{page['title']} {page['description']} {page['href']}", needle)
    }
    # A matched concept also names the page where it is displayed.
    by_href = {page["href"]: page for page in PAGES}
    for concept in concepts:
        target = by_href.get(concept["href"].split("?")[0])
        if target and target["href"] not in page_hits:
            page_hits[target["href"]] = {
                **target,
                "description": f"Displays {concept['title']}. {target['description']}",
            }
    pages = [
        {**page, "match": "page", "category": "Page", "id": page["href"]}
        for page in page_hits.values()
    ]

    catalogue = neo_catalog.latest_catalog(db)
    asteroids = []
    if catalogue is not None:
        rows = (
            db.query(NeoObject)
            .filter(NeoObject.catalog_id == catalogue.id)
            .filter(or_(
                NeoObject.pdes.ilike(f"%{text}%"),
                NeoObject.name.ilike(f"%{text}%"),
                NeoObject.full_name.ilike(f"%{text}%"),
                NeoObject.spkid == text,
            ))
            .order_by(NeoObject.pdes)
            .limit(limit)
            .all()
        )
        asteroids = [
            {
                "id": row.spkid, "title": row.full_name, "category": "Asteroid",
                "summary": f"{row.orbit_group or 'near-Earth object'} · diameter "
                           f"{row.diameter_km if row.diameter_km is not None else 'not published'}",
                "href": f"/learn?object={row.pdes.replace(' ', '_')}",
                "match": "asteroid",
            }
            for row in rows
        ]
    if not asteroids:
        snapshot = analysis.latest_snapshot(db)
        if snapshot is not None:
            hits = (
                db.query(Asteroid)
                .filter(Asteroid.snapshot_id == snapshot.id)
                .filter(or_(Asteroid.des.ilike(f"%{text}%"),
                            Asteroid.fullname.ilike(f"%{text}%")))
                .limit(limit)
                .all()
            )
            asteroids = [
                {
                    "id": str(row.id), "title": row.fullname or row.des,
                    "category": "Mission candidate",
                    "summary": f"NHATS candidate · delta-v {row.min_dv_km_s} km/s",
                    "href": f"/asteroids/{row.id}", "match": "asteroid",
                }
                for row in hits
            ]

    groups = {
        "concepts": concepts,
        "asteroids": asteroids,
        "calculations": registry,
        "experiments": experiments,
        "pages": pages[:10],
    }
    return {
        "query": text,
        "counts": {key: len(value) for key, value in groups.items()},
        "total": sum(len(value) for value in groups.values()),
        "results": groups,
        "note": (
            "Results are real destinations. Concept explanations come from the same "
            "registry that documents the calculations."
        ),
    }
