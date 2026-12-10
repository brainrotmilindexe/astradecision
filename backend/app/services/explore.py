"""Catalogue analytics: property relationships, population statistics, similarity.

Everything here is computed from the stored SBDB catalogue snapshot. Nothing is
estimated, imputed or synthesised.

Two cautions are built into the payloads:

* The catalogue is an **observed** sample of the near-Earth population. A
  histogram of it describes what has been discovered and measured, not the true
  population. Every population payload carries that statement.
* A statistical similarity between two objects is a statement about the numbers
  in this catalogue. It is not evidence of a common origin, a family membership
  or a dynamical relationship.
"""
from __future__ import annotations

import math

import numpy as np
from sqlalchemy.orm import Session

from app.models import CatalogSnapshot, NeoObject
from app.services import math_engine as me

#: Catalogue variables that can be plotted or summarised.
#: ``kind`` distinguishes a value published by JPL from one this platform derives.
VARIABLES: dict[str, dict] = {
    "a_au": {"label": "Semi-major axis", "unit": "AU", "kind": "published",
             "note": "Osculating heliocentric semi-major axis at the reported epoch."},
    "e": {"label": "Eccentricity", "unit": "—", "kind": "published",
          "note": "Dimensionless; 0 is circular, values near 1 are highly elliptical."},
    "i_deg": {"label": "Inclination", "unit": "degrees", "kind": "published",
              "note": "Angle between the orbital plane and the ecliptic."},
    "q_au": {"label": "Perihelion distance", "unit": "AU", "kind": "published",
             "note": "Closest point of the orbit to the Sun."},
    "ad_au": {"label": "Aphelion distance", "unit": "AU", "kind": "published",
              "note": "Farthest point of the orbit from the Sun."},
    "period_years": {"label": "Orbital period", "unit": "years", "kind": "derived",
                     "note": "From JPL's period field; Kepler fallback when absent."},
    "h_mag": {"label": "Absolute magnitude H", "unit": "mag", "kind": "published",
              "note": "Brightness at 1 AU from the Sun and observer; smaller is larger."},
    "diameter_km": {"label": "Diameter", "unit": "km", "kind": "published",
                    "note": "Published by SBDB. Absent for most objects; never estimated here."},
    "albedo": {"label": "Albedo", "unit": "—", "kind": "published",
               "note": "Fraction of incident light reflected. Published for a minority."},
    "condition_code": {"label": "Orbit condition code", "unit": "code 0-9", "kind": "published",
                       "note": "0 = well-constrained orbit, 9 = very uncertain. Not a risk score."},
}

COLUMN = {
    "a_au": NeoObject.a_au,
    "e": NeoObject.e,
    "i_deg": NeoObject.i_deg,
    "q_au": NeoObject.q_au,
    "ad_au": NeoObject.ad_au,
    "period_years": NeoObject.period_years,
    "h_mag": NeoObject.h_mag,
    "diameter_km": NeoObject.diameter_km,
    "albedo": NeoObject.albedo,
    "condition_code": NeoObject.condition_code,
}

POPULATION_NOTE = (
    "These statistics describe the objects stored in this catalogue snapshot. "
    "The catalogue is an observed and measured subset of the near-Earth "
    "population: small and dark objects are under-represented because they are "
    "harder to detect, and diameter is missing for most records. Do not read "
    "these distributions as a complete description of the real population."
)

SIMILARITY_NOTE = (
    "Distance is the Euclidean distance between standardised orbital elements "
    "(log10 semi-major axis, eccentricity, inclination and perihelion distance), "
    "each divided by its population standard deviation. It measures numerical "
    "resemblance in this catalogue only. It is not evidence of a common origin, "
    "a collisional family or a dynamical relationship."
)


def _r(value, digits: int = 6):
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return round(number, digits)


def variables_payload() -> dict:
    return {
        "variables": [
            {"key": key, **meta} for key, meta in VARIABLES.items()
        ],
        "note": POPULATION_NOTE,
    }


def _rows(db: Session, snapshot: CatalogSnapshot, x: str, y: str,
          group: str | None, pha_only: bool):
    """Return (spkid, pdes, full_name, group, x, y) for rows with both values."""
    query = db.query(
        NeoObject.spkid, NeoObject.pdes, NeoObject.full_name,
        NeoObject.orbit_group, COLUMN[x].label("x"), COLUMN[y].label("y"),
    ).filter(
        NeoObject.catalog_id == snapshot.id,
        COLUMN[x].isnot(None),
        COLUMN[y].isnot(None),
    )
    if group and group != "all":
        query = query.filter(NeoObject.orbit_group == group)
    if pha_only:
        query = query.filter(NeoObject.pha.is_(True))
    return query.order_by(NeoObject.spkid).all()


def scatter(db: Session, snapshot: CatalogSnapshot, x: str, y: str,
            group: str | None = None, limit: int = 3000,
            pha_only: bool = False) -> dict:
    """Relationship between two catalogue properties.

    Correlation and the least-squares line are computed on **every** matching
    record. Only the plotted points are reduced, by a systematic (every k-th)
    sample, and the payload states how many were drawn from how many.
    """
    if x not in VARIABLES or y not in VARIABLES:
        raise ValueError(f"unknown variable; choose from {sorted(VARIABLES)}")
    if x == y:
        raise ValueError("choose two different variables")
    rows = _rows(db, snapshot, x, y, group, pha_only)
    if not rows:
        return {
            "x": {"key": x, **VARIABLES[x]}, "y": {"key": y, **VARIABLES[y]},
            "matched": 0, "plotted": 0, "points": [],
            "correlation": None, "fit": None, "note": POPULATION_NOTE,
        }

    xs = np.array([float(r.x) for r in rows], dtype=float)
    ys = np.array([float(r.y) for r in rows], dtype=float)

    pearson = me._pearson(xs, ys)  # noqa: SLF001 - shared, tested helper
    spearman = me.spearman_rank_correlation(xs, ys)
    slope = intercept = None
    if xs.size >= 2 and float(xs.std()) > 0:
        slope, intercept = np.polyfit(xs, ys, 1)

    step = max(1, math.ceil(len(rows) / max(1, limit)))
    sampled = rows[::step]
    points = [
        {
            "spkid": r.spkid, "pdes": r.pdes, "full_name": r.full_name,
            "group": r.orbit_group, "x": _r(r.x), "y": _r(r.y),
        }
        for r in sampled
    ]
    return {
        "x": {"key": x, **VARIABLES[x]},
        "y": {"key": y, **VARIABLES[y]},
        "group": group or "all",
        "matched": len(rows),
        "plotted": len(points),
        "sampling": (
            "all matching records" if step == 1
            else f"systematic sample: every {step}th record by SPK-ID"
        ),
        "points": points,
        "correlation": {
            "pearson": _r(pearson, 4),
            "spearman": _r(spearman, 4),
            "n": int(xs.size),
            "note": (
                "Computed on every matching record, not on the plotted sample. "
                "Correlation describes this catalogue; it does not establish cause."
            ),
        },
        "fit": None if slope is None else {
            "slope": _r(slope, 6), "intercept": _r(intercept, 6),
            "equation": f"y = {_r(slope, 6)} x + {_r(intercept, 6)}",
            "note": "Ordinary least squares on all matching records.",
        },
        "note": POPULATION_NOTE,
    }


def _summary(values: np.ndarray) -> dict:
    if values.size == 0:
        return {"n": 0}
    return {
        "n": int(values.size),
        "min": _r(np.min(values)), "p25": _r(np.percentile(values, 25)),
        "median": _r(np.median(values)), "p75": _r(np.percentile(values, 75)),
        "max": _r(np.max(values)), "mean": _r(np.mean(values)),
        "std": _r(np.std(values)),
    }


def population(db: Session, snapshot: CatalogSnapshot) -> dict:
    """Per-variable statistics, completeness and robust outliers.

    Reads every needed column in one pass. Ten separate per-column queries cost
    about two seconds on a 43k-row SQLite table; one pass costs a fraction of it.
    """
    keys = list(VARIABLES)
    rows = (
        db.query(NeoObject.orbit_group, *[COLUMN[key] for key in keys])
        .filter(NeoObject.catalog_id == snapshot.id)
        .all()
    )
    total = len(rows)
    group_counts = {name: 0 for name in ("Apollo", "Amor", "Aten", "Atira", "Other")}
    for row in rows:
        group_counts[row[0]] = group_counts.get(row[0], 0) + 1

    summaries = []
    outliers = []
    for position, key in enumerate(keys):
        meta = VARIABLES[key]
        array = np.array(
            [float(row[position + 1]) for row in rows if row[position + 1] is not None],
            dtype=float,
        )
        entry = {
            "key": key, "label": meta["label"], "unit": meta["unit"], "kind": meta["kind"],
            "present": int(array.size),
            "missing": int(total - array.size),
            "coverage": _r(array.size / total, 4) if total else 0.0,
            **_summary(array),
        }
        summaries.append(entry)

        if array.size >= 20:
            median = float(np.median(array))
            mad = float(np.median(np.abs(array - median)))
            if mad > 0:
                score = np.abs(array - median) / (1.4826 * mad)
                count = int(np.count_nonzero(score > 3.5))
                if count:
                    outliers.append({
                        "variable": key, "label": meta["label"], "unit": meta["unit"],
                        "count": count, "share": _r(count / array.size, 4),
                        "median": _r(median), "mad": _r(mad),
                        "threshold": "modified z-score > 3.5",
                    })

    return {
        "object_count": total,
        "by_group": group_counts,
        "variables": summaries,
        "outliers": outliers,
        "outlier_method": (
            "Modified z-score using the median and the median absolute deviation. "
            "An outlier here is a numerically unusual record, not a data error."
        ),
        "note": POPULATION_NOTE,
    }


def similar(db: Session, snapshot: CatalogSnapshot, spkid: str, k: int = 8) -> dict:
    """Nearest catalogue neighbours of one object under a documented metric."""
    target = (
        db.query(NeoObject)
        .filter(NeoObject.catalog_id == snapshot.id, NeoObject.spkid == spkid)
        .first()
    )
    if target is None:
        target = (
            db.query(NeoObject)
            .filter(NeoObject.catalog_id == snapshot.id, NeoObject.pdes == spkid)
            .first()
        )
    if target is None:
        raise LookupError(f"no catalogue object matches '{spkid}'")

    # Column projection only: loading 43k full ORM entities costs seconds.
    rows = (
        db.query(
            NeoObject.spkid, NeoObject.pdes, NeoObject.full_name, NeoObject.orbit_group,
            NeoObject.a_au, NeoObject.e, NeoObject.i_deg, NeoObject.q_au,
        )
        .filter(
            NeoObject.catalog_id == snapshot.id,
            NeoObject.a_au.isnot(None), NeoObject.e.isnot(None),
            NeoObject.i_deg.isnot(None), NeoObject.q_au.isnot(None),
        )
        .all()
    )
    if len(rows) < 3:
        raise ValueError("the catalogue does not hold enough complete orbits for a comparison")

    a = np.array([float(r[4]) for r in rows], dtype=float)
    e = np.array([float(r[5]) for r in rows], dtype=float)
    inc = np.array([float(r[6]) for r in rows], dtype=float)
    q = np.array([float(r[7]) for r in rows], dtype=float)
    # log10 keeps the wide range of semi-major axis from dominating the metric.
    log_a = np.log10(np.clip(a, 1e-6, None))

    features = np.column_stack([log_a, e, inc, q])
    scale = features.std(axis=0)
    scale[scale <= 1e-12] = 1.0
    standardised = (features - features.mean(axis=0)) / scale

    index = next((i for i, r in enumerate(rows) if r[0] == target.spkid), None)
    if index is None:
        raise LookupError("the target object has an incomplete orbit and cannot be compared")
    distances = np.sqrt(((standardised - standardised[index]) ** 2).sum(axis=1))
    order = np.argsort(distances, kind="mergesort")

    neighbours = []
    for i in order:
        if int(i) == index:
            continue
        row = rows[int(i)]
        neighbours.append({
            "spkid": row[0], "pdes": row[1], "full_name": row[2],
            "orbit_group": row[3],
            "distance": _r(distances[int(i)], 4),
            "a_au": _r(row[4]), "e": _r(row[5]), "i_deg": _r(row[6]), "q_au": _r(row[7]),
            "delta_a_au": _r(float(row[4]) - float(target.a_au)),
            "delta_e": _r(float(row[5]) - float(target.e)),
            "delta_i_deg": _r(float(row[6]) - float(target.i_deg)),
        })
        if len(neighbours) >= max(1, min(int(k), 25)):
            break

    return {
        "target": {
            "spkid": target.spkid, "pdes": target.pdes, "full_name": target.full_name,
            "orbit_group": target.orbit_group,
            "a_au": _r(target.a_au), "e": _r(target.e),
            "i_deg": _r(target.i_deg), "q_au": _r(target.q_au),
        },
        "metric": {
            "features": ["log10(a / AU)", "e", "i / deg", "q / AU"],
            "scaling": "each feature divided by its population standard deviation",
            "distance": "Euclidean in the standardised space",
            "population": len(rows),
            "scale": {name: _r(value) for name, value in zip(
                ["log10_a", "e", "i_deg", "q_au"], scale)},
        },
        "neighbours": neighbours,
        "note": SIMILARITY_NOTE,
    }
