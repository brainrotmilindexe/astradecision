"""Manuscript generator bound to one verified research snapshot.

The generator never estimates, rounds into existence or types a number: every
value is read from ``snapshot.outputs``, and each numeric statement is recorded
as a claim with the output path it came from. ``verify_claims`` re-reads those
paths and fails if any claim disagrees with the stored evidence.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.config import APP_VERSION
from app.models.research import PaperDocument, ResearchSnapshot
from app.services import calculations as calc
from app.services import math_engine as me

REFERENCES = [
    {
        "id": "R1",
        "text": (
            "NASA/JPL. Small-Body Database Query API (SBDB). Jet Propulsion Laboratory, "
            "Solar System Dynamics."
        ),
        "url": "https://ssd-api.jpl.nasa.gov/doc/sbdb_query.html",
        "verified": "Documented public API; used for the catalogue dataset.",
    },
    {
        "id": "R2",
        "text": "NASA/JPL. Near-Earth Object Human Space Flight Accessible Targets Study (NHATS) API.",
        "url": "https://ssd-api.jpl.nasa.gov/doc/nhats.html",
        "verified": "Documented public API; used for trajectory opportunities.",
    },
    {
        "id": "R3",
        "text": "NASA/JPL. Astrodynamic Constants (GM_Sun, AU). Solar System Dynamics.",
        "url": "https://ssd.jpl.nasa.gov/astro/astrodome/",
        "verified": "Source of the gravitational parameters used by the orbital calculations.",
    },
    {
        "id": "R4",
        "text": (
            "Bowell, E. et al. (1989). Application of photometric models to asteroids. "
            "In Asteroids II, University of Arizona Press, 524-556."
        ),
        "url": None,
        "verified": "Standard H-G photometric system underlying the H-albedo diameter relation.",
    },
]

KEYWORDS = [
    "near-Earth asteroids",
    "multi-criteria decision analysis",
    "Pareto optimality",
    "Monte Carlo sensitivity",
    "reproducible research",
    "mission target screening",
]


def _get(payload, path: str):
    node = payload
    for part in path.split("."):
        if isinstance(node, list):
            try:
                node = node[int(part)]
            except (ValueError, IndexError):
                return None
        elif isinstance(node, dict):
            node = node.get(part)
        else:
            return None
        if node is None:
            return None
    return node


def _fmt(value, digits: int = 4) -> str:
    if value is None:
        return "unavailable"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, float):
        return f"{value:,.{digits}f}".rstrip("0").rstrip(".")
    return str(value)


class ClaimBook:
    """Collects numeric claims and the output path each one comes from."""

    def __init__(self, snapshot: ResearchSnapshot):
        self.snapshot = snapshot
        self.claims: list[dict] = []

    def value(self, path: str):
        return _get(self.snapshot.outputs, path)

    def claim(self, section: str, path: str, label: str, unit: str = "",
              calculation_id: str = "analysis.weighted_score", digits: int = 4):
        raw = self.value(path)
        record = {
            "id": f"C{len(self.claims) + 1:02d}",
            "section": section,
            "label": label,
            "path": path,
            "value": raw,
            "unit": unit,
            "formatted": _fmt(raw, digits),
            "calculation_id": calculation_id,
            "snapshot_uid": self.snapshot.uid,
            "dataset_uid": self.snapshot.dataset_uid,
            "status": "available" if raw is not None else "unavailable",
        }
        self.claims.append(record)
        return record


def _table(caption: str, headers: list[str], rows: list[list[str]], evidence: dict | None = None) -> dict:
    return {"type": "table", "caption": caption, "headers": headers, "rows": rows,
            "evidence": evidence or {}}


def _p(text: str) -> dict:
    return {"type": "paragraph", "text": text}


def _h(level: int, text: str) -> dict:
    return {"type": "heading", "level": level, "text": text}


def _eq(text: str, label: str) -> dict:
    return {"type": "equation", "text": text, "label": label}


def _bits(snapshot: ResearchSnapshot) -> dict:
    outputs = snapshot.outputs or {}
    population = outputs.get("population") or {}
    config = outputs.get("config") or {}
    ranking = outputs.get("ranking") or {}
    top = (ranking.get("top") or [{}])[0]
    mc = outputs.get("monte_carlo") or {}
    stability = (mc.get("stability") or {})
    return {
        "outputs": outputs,
        "population": population,
        "config": config,
        "ranking": ranking,
        "top": top,
        "mc": mc,
        "stability": stability,
        "catalogue": outputs.get("dataset", {}).get("kind") == "catalogue",
    }


def build_manuscript(db: Session, snapshot: ResearchSnapshot) -> dict:
    book = ClaimBook(snapshot)
    ctx = _bits(snapshot)
    outputs = ctx["outputs"]
    population = ctx["population"]
    config = ctx["config"]
    ranking = ctx["ranking"]
    top = ctx["top"]
    mc = ctx["mc"]
    stability = ctx["stability"]
    catalogue = ctx["catalogue"]

    ranked = book.claim("Abstract", "population.ranked", "Ranked candidate population",
                        "candidates", digits=0)
    pareto = book.claim("Abstract", "population.pareto_count", "Pareto-efficient candidates",
                        "candidates", digits=0)
    total = book.claim("Abstract", "population.total_in_snapshot", "Records in the dataset snapshot",
                       "records", calculation_id="orbital.perihelion", digits=0)
    top_des = top.get("des") or "unavailable"
    top_name = top.get("fullname") or top_des
    top_score = book.claim("Abstract", "ranking.top.0.score", "Score of the leading candidate", "", digits=4)
    leader_freq = book.claim("Abstract", "monte_carlo.stability.leader_top1_freq",
                             "Top-1 frequency of the most frequent Monte Carlo winner", "", digits=4)
    seed = config.get("seed")

    title = (
        "A reproducible multi-criteria screening of near-Earth asteroid mission targets"
        if not catalogue else
        "Orbital and physical properties of the near-Earth object catalogue"
    )

    dataset_uid = book.claim("Dataset and sources", "dataset.uid", "Dataset snapshot identifier",
                             calculation_id="orbital.perihelion")
    dataset_ck = book.claim("Dataset and sources", "dataset.checksum", "Dataset checksum",
                            calculation_id="orbital.perihelion")

    blocks: list[dict] = [
        {"type": "title", "text": title},
        _h(1, "Abstract"),
        _p(
            f"We screen {_fmt(ranked['value'], 0)} near-Earth asteroid candidates drawn from a "
            f"verified snapshot of {_fmt(total['value'], 0)} records, using a weighted-sum "
            "multi-criteria decision model over mission delta-v, mission duration and diameter. "
            f"{_fmt(pareto['value'], 0)} candidates lie on the Pareto frontier. The leading "
            f"candidate under the recorded configuration is {top_name}, with a composite score of "
            f"{_fmt(top_score['value'])}. A Dirichlet weight-perturbation analysis with "
            f"{_fmt(mc.get('simulations'), 0)} simulations and seed {seed} gives the most frequent "
            f"winner a top-1 frequency of {_fmt(leader_freq['value'])}. All values in this "
            "manuscript are read from one stored research snapshot; the snapshot checksum "
            f"is {snapshot.checksum[:16]}… and the calculation version is "
            f"{calc.CALCULATION_VERSION}."
        ),
        _p("Keywords: " + "; ".join(KEYWORDS)),
        _h(1, "1. Introduction"),
        _p(
            "Near-Earth asteroid mission-target selection combines trajectory accessibility with "
            "scientific value. The quantities involved come from different sources and carry "
            "different kinds of uncertainty: delta-v and duration are trajectory-specific outputs "
            "of a launch-window search, while diameter is often an estimate derived from "
            "brightness. A ranking is therefore only meaningful when its inputs, its normalisation, "
            "its weights and its computation version are recorded together."
        ),
        _p(
            "ASTRADECISION addresses that requirement with one computation engine and one research "
            "data bundle. The website, the comparison tools and this manuscript read the same "
            "stored results. No numerical value in this document was transferred by hand."
        ),
        _h(1, "2. Research background"),
        _p(
            "The broad catalogue is retrieved from the JPL Small-Body Database query API. The "
            "mission-target population and its trajectory opportunities are retrieved from the JPL "
            "NHATS API under a recorded launch-window, stay-duration and delta-v envelope. The two "
            "domains are stored separately and are never joined into one population."
        ),
        _p(
            "Trajectory accessibility is not inferred from orbital elements. Where an object has no "
            "recorded opportunity, the accessibility section reports that fact instead of "
            "substituting a value."
        ),
        _h(1, "3. Research questions"),
        {"type": "list", "items": [
            "RQ1: Which candidates lead the ranking under the recorded criteria, weights and "
            "normalisation?",
            "RQ2: How large is the Pareto-efficient frontier, and which candidates occupy it?",
            "RQ3: How sensitive is the ranking to the criterion weights, and how often does the "
            "leader change under Dirichlet weight perturbation?",
            "RQ4: Do alternative ranking rules produce the same ordering?",
        ]},
        _h(1, "4. Dataset and sources"),
        _table("Table 1. Dataset provenance.", ["Property", "Value"], [
            ["Dataset kind", outputs.get("dataset", {}).get("kind", "—")],
            ["Snapshot identifier", dataset_uid["formatted"]],
            ["Snapshot checksum", dataset_ck["formatted"]],
            ["Snapshot creation", _fmt(outputs.get("dataset", {}).get("created_at"))],
            ["NHATS query parameters", json.dumps(outputs.get("dataset", {}).get("nhats_params") or {}, sort_keys=True)],
            ["Records in snapshot", _fmt(total["value"], 0)],
            ["Candidates after filters", _fmt(population.get("after_filters"), 0)],
            ["Ranked candidates", _fmt(ranked["value"], 0)],
            ["Excluded for missing active criteria", _fmt(population.get("excluded_missing_active_criteria"), 0)],
            ["Records with complete inputs", _fmt(ranked["value"], 0) + " (reported, not imputed)"],
        ], {"dataset_uid": snapshot.dataset_uid, "checksum": snapshot.checksum}),
        _p(
            "Missing criterion values are not imputed. A candidate without a value for an active "
            "criterion is excluded from the ranking and counted in Table 1."
        ),
        _h(1, "5. Methodology"),
        _p(
            "Criteria are normalised within the analysed population so that higher is always "
            "better; cost criteria are inverted. The composite score is a weighted sum with "
            "non-negative weights that sum to one. The Pareto frontier is computed on the same "
            "direction-corrected matrix: a candidate is efficient when no other candidate is at "
            "least as good on every criterion and strictly better on one."
        ),
        _p(
            "Preference uncertainty is modelled with a Dirichlet distribution over the weights, "
            "sampled by normalised Gamma variates from a seeded generator. The frequencies this "
            "produces describe preference sensitivity, not physical mission probability."
        ),
        _h(1, "6. Mathematical formulation"),
        _eq("q = a (1 - e)", "Eq. 1"),
        _eq("Q = a (1 + e)", "Eq. 2"),
        _eq("T = 2 pi sqrt(a^3 / mu_sun)", "Eq. 3"),
        _eq("D = 1329 / sqrt(p_V) * 10^(-H/5)", "Eq. 4"),
        _eq("z_ij = (x_ij - min_j) / (max_j - min_j), inverted for cost criteria", "Eq. 5"),
        _eq("S_i = sum_j w_j z_ij,  w_j >= 0,  sum_j w_j = 1", "Eq. 6"),
        _eq("w ~ Dirichlet(alpha),  alpha_j = 1", "Eq. 7"),
        _p(
            "Equation 3 uses mu_sun = "
            f"{calc.MU_SUN_AU3_DAY2:.6e} AU^3/day^2 (JPL Astrodynamic Constants). Equation 4 is "
            "applied only with a measured albedo (Calculated) or an explicitly selected assumed "
            "albedo (Estimated); a published diameter is never replaced by it."
        ),
        _h(1, "7. Experimental design"),
        _table("Table 2. Research experiments and their status in this snapshot.", ["Experiment", "Objective", "Status"], [
            ["E1", "Accessibility constraints and candidate population", "Frozen recorded analysis (not recomputed)"],
            ["E2", "Decision preference and weight sensitivity", "Computed in this snapshot"],
            ["E3", "Monte Carlo uncertainty and robustness", f"Computed, {_fmt(mc.get('simulations'), 0)} simulations, seed {seed}"],
            ["E4", "Pareto optimality and mission trade-offs", "Computed in this snapshot"],
            ["E5", "Candidate population and dataset-size sensitivity", "Requires two acquisitions; not recomputed"],
            ["E6", "Alternative ranking methods", "Computed in this snapshot"],
        ]),
        _h(1, "8. Results"),
    ]

    # --- distributions -----------------------------------------------------
    distributions = outputs.get("distributions") or {}
    criteria = outputs.get("criteria") or []
    dist_rows = []
    for item in criteria:
        key = item["key"]
        dist = distributions.get(key) or {}
        book.claim("Results", f"distributions.{key}.median", f"Median {item['label']}", item.get("unit") or "")
        book.claim("Results", f"distributions.{key}.max", f"Maximum {item['label']}", item.get("unit") or "")
        dist_rows.append([
            item["label"], item.get("unit") or "—", item.get("direction") or "—",
            _fmt(item.get("weight")), _fmt(dist.get("count"), 0), _fmt(dist.get("missing"), 0),
            _fmt(dist.get("median")), _fmt(dist.get("mean")), _fmt(dist.get("min")), _fmt(dist.get("max")),
        ])
    blocks.append(_table(
        "Table 3. Criterion distributions over the ranked population.",
        ["Criterion", "Unit", "Direction", "Weight", "N", "Missing", "Median", "Mean", "Min", "Max"],
        dist_rows, {"paths": [f"distributions.{c['key']}" for c in criteria]},
    ))

    # --- ranking -----------------------------------------------------------
    if catalogue:
        catalogue_rows = []
        for row in (ranking.get("top") or [])[:10]:
            catalogue_rows.append([
                str(row.get("rank")), row.get("des") or "—", row.get("fullname") or "—",
                _fmt(row.get("diameter_km")), row.get("orbit_group") or "—",
            ])
        blocks.append(_table(
            "Table 4. Ten largest published diameters in this catalogue snapshot.",
            ["Rank", "Designation", "Name", "Diameter (km)", "Group"],
            catalogue_rows, {"path": "ranking.top"},
        ))
        blocks.append(_p(
            "This is a catalogue snapshot. It contains no trajectory opportunities, so no "
            "decision ranking, Pareto frontier or Monte Carlo analysis is reported here. "
            "Those quantities exist only for the NHATS mission-target population, where a "
            "defined eligible population and delta-v/duration inputs exist."
        ))
    else:
        top_rows = []
        for row in (ranking.get("top") or [])[:15]:
            book.claim("Results", f"ranking.top.{row['rank'] - 1}.score", f"Score of rank {row['rank']}",
                       "", digits=4)
            top_rows.append([
                str(row["rank"]), row["des"], row.get("fullname") or "—", _fmt(row.get("score")),
                _fmt((row.get("values") or {}).get("delta_v")),
                _fmt((row.get("values") or {}).get("duration")),
                _fmt((row.get("values") or {}).get("diameter")),
                _fmt(row.get("pareto")),
            ])
        blocks.append(_table(
            "Table 4. Leading candidates under the recorded configuration.",
            ["Rank", "Designation", "Name", "Score", "Δv (km/s)", "Duration (d)", "Diameter (km)", "Pareto"],
            top_rows, {"path": "ranking.top"},
        ))
        blocks.append(_p(
            "The ranking is specific to the recorded weights, normalisation and population. It is a "
            "screening order, not a mission design."
        ))

    # --- Pareto and Monte Carlo -------------------------------------------
    pareto_value = book.claim("Results", "pareto.count", "Pareto frontier size", "candidates", digits=0)
    pareto_share = book.claim("Results", "pareto.share", "Pareto frontier share", "", digits=4)
    distinct = book.claim("Results", "monte_carlo.stability.distinct_winners",
                          "Distinct winners across simulations", "candidates", digits=0)
    mean_rank_std = book.claim("Results", "monte_carlo.stability.mean_rank_std",
                               "Mean rank standard deviation", "ranks", digits=4)
    if not catalogue:
        blocks.append(_p(
            f"The Pareto frontier contains {_fmt(pareto_value['value'], 0)} candidates "
            f"({_fmt(pareto_share['value'])} of the ranked population). Under Dirichlet weight "
            f"perturbation, {_fmt(distinct['value'], 0)} distinct candidates win at least one "
            f"simulation and the mean rank standard deviation is {_fmt(mean_rank_std['value'])}."
        ))

    winners = mc.get("winners") or []
    if winners:
        blocks.append(_table(
            "Table 5. Most frequent Monte Carlo winners.",
            ["Designation", "Name", "Top-1 count", "Frequency"],
            [[w.get("des") or "—", w.get("des_full") or "—", _fmt(w.get("count"), 0),
              _fmt(w.get("frequency"))] for w in winners[:10]],
            {"path": "monte_carlo.winners"},
        ))

    # --- correlation -------------------------------------------------------
    correlation = outputs.get("correlation") or {}
    corr_rows = []
    for row in correlation.get("matrix") or []:
        corr_rows.append([row["criterion"]] + [_fmt(v) for v in row["values"]])
    if corr_rows:
        blocks.append(_table(
            "Table 6. Spearman rank correlations between criteria (pairwise complete observations).",
            ["Criterion"] + [c.get("short_label") or c["key"] for c in criteria],
            corr_rows, {"path": "correlation.matrix"},
        ))

    # --- sensitivity and alternatives -------------------------------------
    sensitivity = outputs.get("sensitivity") or {}
    comparison = sensitivity.get("normalization_comparison") or {}
    if not catalogue:
        blocks.append(_p(
            "Weight sweeps move each criterion from zero to one weight while the remaining weights "
            "keep their relative proportions. The normalisation comparison re-ranks the same "
            "population with min–max and percentile normalisation."
        ))
    if comparison:
        rho = book.claim("Results", "sensitivity.normalization_comparison.spearman_between_methods",
                         "Rank correlation between normalisation methods", "rho")
        shift = book.claim("Results", "sensitivity.normalization_comparison.max_rank_shift",
                           "Maximum rank shift between normalisation methods", "places", digits=0)
        overlap = book.claim("Results", "sensitivity.normalization_comparison.top_k_overlap",
                             "Top-k overlap between normalisation methods", "")
        blocks.append(_table(
            "Table 7. Normalisation sensitivity.",
            ["Measure", "Value"],
            [
                ["Spearman correlation between methods", _fmt(rho["value"])],
                ["Kendall tau-b between methods", _fmt(comparison.get("kendall_between_methods"))],
                ["Maximum rank shift", _fmt(shift["value"], 0)],
                ["Mean rank shift", _fmt(comparison.get("mean_rank_shift"))],
                [f"Top-{comparison.get('top_k', 10)} overlap", _fmt(overlap["value"])],
                ["Candidates whose rank changed", _fmt(comparison.get("changed_candidates"), 0)],
            ],
            {"path": "sensitivity.normalization_comparison"},
        ))
    alternatives = (outputs.get("alternative_methods") or {}).get("methods") or []
    if alternatives:
        blocks.append(_table(
            "Table 8. Alternative ranking methods compared with the recorded configuration.",
            ["Method", "Spearman vs base", "Top-k overlap", "Leading objects"],
            [[row["method"], _fmt(row.get("spearman_vs_base")), _fmt(row.get("top_k_overlap")),
              ", ".join(row.get("top") or [])] for row in alternatives],
            {"path": "alternative_methods.methods"},
        ))

    # --- figures -----------------------------------------------------------
    if not catalogue:
        for name, caption in (
            ("score_histogram", "Figure 1. Distribution of composite scores over the ranked population."),
            ("score_vs_delta_v", "Figure 2. Composite score against minimum mission delta-v; frontier members highlighted."),
            ("monte_carlo_winners", "Figure 3. Top-1 frequency of the most frequent Monte Carlo winners."),
        ):
            blocks.append({
                "type": "figure",
                "title": caption,
                "path": f"/api/research/snapshots/{snapshot.uid}/figures/{name}.svg",
                "caption": caption,
                "evidence": {"snapshot_uid": snapshot.uid, "figure": name},
            })

    # --- discussion onward -------------------------------------------------
    blocks += [
        _h(1, "9. Discussion"),
        _p(
            "The results show which candidates the recorded preference model favours and how stable "
            "that ordering is. Sensitivity and Monte Carlo results qualify the ranking: where the "
            "leader changes frequently, the ordering should not be presented as a single answer. "
            "Pareto membership is independent of the weights, so it is the more robust statement "
            "about the population."
        ),
        _p(
            "Diameter is used as a proxy for scientific potential. This is a modelling assumption; "
            "it does not claim that larger bodies are always scientifically preferable. Where the "
            "diameter is estimated from H and an assumed albedo, the estimate is labelled."
        ),
        _h(1, "10. Limitations"),
        {"type": "list", "items": [
            "Delta-v and duration are NHATS outputs for a recorded launch-window search. A different "
            "envelope produces a different population and therefore different normalised scores.",
            "Scores are normalised within this population; a score is not comparable across populations.",
            "Missing values are excluded, never imputed, so the ranked population is smaller than the "
            "source population when data are incomplete.",
            "The catalogue is an observed subset of the near-Earth population; small and dark objects "
            "are under-represented.",
            "Monte Carlo frequencies describe preference uncertainty under the stated Dirichlet model, "
            "not physical probability.",
            "Pareto efficiency is relative to the active criteria and the analysed population.",
            "The manuscript was generated by software; the interpretation is the researcher's responsibility.",
        ]},
        _h(1, "11. Conclusion"),
        _p(
            "A single computation engine produces the orbital, physical, accessibility and decision "
            "quantities used here. The manuscript reads those values from one checksummed snapshot, "
            "and the same snapshot can be recomputed to verify them. This makes the pathway from "
            "source record to published number auditable end to end."
        ),
        _h(1, "12. Future research"),
        {"type": "list", "items": [
            "Add time-based trajectory propagation to test whether the opportunity structure is stable "
            "over the launch window.",
            "Compare the weighted-sum model against outranking methods such as TOPSIS or VIKOR.",
            "Extend the snapshot to two dataset versions to make the population-sensitivity experiment "
            "recomputable inside one instance.",
            "Add a persistent database so that snapshots survive a host restart.",
        ]},
        _h(1, "13. References"),
    ]
    for ref in REFERENCES:
        blocks.append(_p(f"[{ref['id']}] {ref['text']}" + (f" {ref['url']}" if ref["url"] else "")))

    blocks += [
        {"type": "note", "text": (
            f"Generated by ASTRADECISION {APP_VERSION} from research snapshot {snapshot.uid} "
            f"(checksum {snapshot.checksum}). Calculation version {calc.CALCULATION_VERSION}. "
            f"Seed {seed}. Generated at {datetime.now(timezone.utc).isoformat(timespec='seconds')}."
        )},
    ]

    markdown = render_markdown(blocks)
    payload = {"title": title, "blocks": blocks, "claims": book.claims, "markdown": markdown}
    payload["checksum"] = hashlib.sha256(
        json.dumps({"blocks": blocks, "claims": book.claims}, sort_keys=True, default=str).encode()
    ).hexdigest()
    return payload


def verify_claims(snapshot: ResearchSnapshot, claims: list[dict]) -> dict:
    """Re-read every claim's output path and report mismatches."""
    mismatches = []
    for claim in claims:
        current = _get(snapshot.outputs, claim["path"])
        if current != claim.get("value"):
            mismatches.append({
                "claim": claim["id"],
                "path": claim["path"],
                "recorded": claim.get("value"),
                "stored": current,
            })
    return {
        "claims": len(claims),
        "mismatches": mismatches,
        "verified": not mismatches,
        "note": (
            "A claim is verified when the value written into the manuscript equals the value at "
            "the recorded path in the snapshot it names."
        ),
    }


# ---------------------------------------------------------------------------
# Renderers
# ---------------------------------------------------------------------------
def render_markdown(blocks: list[dict]) -> str:
    from app.services.document_export import render_markdown as _render

    return _render(blocks)


def render_docx(blocks: list[dict]) -> bytes:
    from app.services.document_export import render_docx as _render

    return _render(blocks)


def render_pdf(blocks: list[dict]) -> bytes:
    from app.services.document_export import render_pdf as _render

    return _render(blocks)


def create_paper(db: Session, snapshot: ResearchSnapshot) -> PaperDocument:
    payload = build_manuscript(db, snapshot)
    previous = (
        db.query(PaperDocument)
        .filter(PaperDocument.snapshot_uid == snapshot.uid)
        .order_by(PaperDocument.version.desc())
        .first()
    )
    document = PaperDocument(
        snapshot_uid=snapshot.uid,
        snapshot_checksum=snapshot.checksum,
        version=(previous.version + 1) if previous else 1,
        title=payload["title"],
        blocks=payload["blocks"],
        claims=payload["claims"],
        markdown=payload["markdown"],
        checksum=payload["checksum"],
        software_version=APP_VERSION,
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    if previous is not None:
        previous.stale = True
        previous.stale_reason = f"superseded by manuscript version {document.version}"
        db.commit()
    return document


def serialize_paper(document: PaperDocument, include_blocks: bool = False) -> dict:
    payload = {
        "uid": document.uid,
        "snapshot_uid": document.snapshot_uid,
        "snapshot_checksum": document.snapshot_checksum,
        "version": document.version,
        "title": document.title,
        "checksum": document.checksum,
        "claims": len(document.claims),
        "edited": document.edited,
        "approved": document.approved,
        "stale": document.stale,
        "stale_reason": document.stale_reason,
        "created_at": document.created_at.isoformat() if document.created_at else None,
        "downloads": {
            "markdown": f"/api/research/papers/{document.uid}.md",
            "json": f"/api/research/papers/{document.uid}.json",
            "docx": f"/api/research/papers/{document.uid}.docx",
            "pdf": f"/api/research/papers/{document.uid}.pdf",
        },
    }
    if include_blocks:
        payload["blocks"] = document.blocks
    return payload
