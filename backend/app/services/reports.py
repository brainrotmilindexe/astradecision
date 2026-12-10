"""Report generation from stored analysis runs.

A report is built from the recorded run: its configuration, its dataset
provenance and its stored result. Nothing is invented. If a value was not
recorded, the report says so instead of filling the gap.

Formats: Markdown (readable, printable to PDF from the browser) and JSON
(machine-readable). CSV of a ranking is already served by ``/api/exports``.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.config import APP_VERSION
from app.models import AnalysisRun, Snapshot
from app.services import math_engine as me

LIMITATIONS = [
    "This report describes a screening and prioritisation result. It is not a "
    "mission design, a trajectory solution or a statement of mission feasibility.",
    "Delta-v and mission duration come from NASA/JPL NHATS under the recorded "
    "query constraints. They are not recomputed or optimised here.",
    "Diameter is a proxy for scientific interest. Where SBDB publishes no "
    "diameter, the value may be an estimate; the per-candidate source field "
    "states which.",
    "Weights express a preference. A different weight vector can change the "
    "ranking, and the sensitivity and Monte Carlo analyses quantify that.",
    "A Pareto-efficient candidate is not universally superior. Pareto efficiency "
    "only means that no other candidate in this population is at least as good "
    "on every active criterion.",
    "The orbit condition code, where used, describes orbit-fit quality. It is "
    "not navigation risk or mission success probability.",
]


def _fmt(value, digits: int = 4) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return f"{value:.{digits}f}".rstrip("0").rstrip(".")
    return str(value)


def _table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |",
             "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(cell.replace("|", "\\|") for cell in row) + " |")
    return "\n".join(lines)


def _dataset_section(snapshot: Snapshot | None) -> list[str]:
    if snapshot is None:
        return ["## 3. Dataset", "", "The dataset snapshot for this run is no longer stored.", ""]
    return [
        "## 3. Dataset",
        "",
        _table(["Property", "Value"], [
            ["Snapshot UID", snapshot.uid],
            ["Status", snapshot.status],
            ["Created", _fmt(snapshot.created_at.isoformat() if snapshot.created_at else None)],
            ["NHATS endpoint", snapshot.nhats_endpoint or "—"],
            ["NHATS query", json.dumps(snapshot.nhats_params or {}, sort_keys=True)],
            ["NHATS version", snapshot.nhats_version or "—"],
            ["SBDB endpoint", snapshot.sbdb_endpoint or "—"],
            ["NHATS records", str(snapshot.nhats_count)],
            ["SBDB records", str(snapshot.sbdb_count)],
            ["Matched", str(snapshot.matched_count)],
            ["Eligible", str(snapshot.eligible_count)],
            ["Excluded", str(snapshot.excluded_count)],
            ["Checksum", snapshot.checksum or "—"],
        ]),
        "",
    ]


def build_markdown(db: Session, run: AnalysisRun, title: str | None = None) -> str:
    snapshot = db.query(Snapshot).filter(Snapshot.id == run.snapshot_id).first() if run.snapshot_id else None
    config = run.config or {}
    result = run.result or {}
    criteria = config.get("criteria") or []
    weights = config.get("weights") or {}
    normalization = config.get("normalization") or "minmax"
    filters = config.get("filters") or {}

    heading = title or f"ASTRADECISION {run.kind.replace('_', ' ')} report"
    lines: list[str] = [
        f"# {heading}",
        "",
        f"Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} · "
        f"analysis run `{run.uid}` · software {APP_VERSION} · model {run.model_version}",
        "",
        "## 1. Objective",
        "",
        "Reproduce and document one recorded multi-criteria screening of near-Earth "
        "asteroid mission targets. The result ranks candidates by a weighted sum of "
        "normalised criteria. It does not establish mission feasibility.",
        "",
        "## 2. Method",
        "",
        "Criteria are normalised within the analysed population, cost criteria are "
        "inverted so that higher is always better, and the score is the weighted sum",
        "",
        "```",
        "S_i = sum_j w_j * z_ij        with w_j >= 0 and sum_j w_j = 1",
        "```",
        "",
        f"Normalisation method: **{normalization}**.",
        "",
        me.MISSING_POLICY,
        "",
    ]
    lines += _dataset_section(snapshot)

    lines += [
        "## 4. Candidate selection",
        "",
        _table(["Filter", "Value"], [
            [key, json.dumps(value, sort_keys=True) if isinstance(value, (dict, list)) else _fmt(value)]
            for key, value in (filters.items() or [("none", "no filters applied")])
        ]),
        "",
    ]

    lines += [
        "## 5. Criteria and weights",
        "",
        _table(
            ["Criterion", "Direction", "Unit", "Weight", "Source"],
            [[me.CRITERIA[c].label if c in me.CRITERIA else c,
              me.CRITERIA[c].direction if c in me.CRITERIA else "—",
              me.CRITERIA[c].unit if c in me.CRITERIA else "—",
              _fmt(weights.get(c)),
              me.CRITERIA[c].source if c in me.CRITERIA else "—"] for c in criteria],
        ),
        "",
    ]

    if run.kind == "ranking":
        summary = result.get("summary") or {}
        top = result.get("top") or []
        lines += [
            "## 6. Results",
            "",
            _table(["Measure", "Value"], [
                ["Ranked candidates", _fmt(summary.get("ranked"))],
                ["Pareto-efficient candidates", _fmt(summary.get("pareto_count"))],
                ["Score minimum", _fmt(summary.get("score_min"))],
                ["Score median", _fmt(summary.get("score_median"))],
                ["Score maximum", _fmt(summary.get("score_max"))],
                ["Score standard deviation", _fmt(summary.get("score_std"))],
            ]),
            "",
            "### Top candidates",
            "",
            _table(["Rank", "Designation", "Name", "Score", "Pareto"],
                   [[_fmt(row.get("rank")), row.get("des", "—"), row.get("fullname") or "—",
                     _fmt(row.get("score")), _fmt(bool(row.get("pareto")))] for row in top]),
            "",
            "Only the first 25 candidates are stored with the run. The full ranking is "
            "available from the analysis endpoint with the same configuration.",
            "",
        ]
    elif run.kind == "monte_carlo":
        stability = result.get("stability") or {}
        winners = result.get("scenario_winners") or []
        lines += [
            "## 6. Results",
            "",
            _table(["Measure", "Value"], [
                ["Simulations", _fmt(result.get("simulations"))],
                ["Random seed", _fmt(result.get("seed"))],
                ["Candidates", _fmt(result.get("candidate_count"))],
                ["Distinct winners", _fmt(stability.get("distinct_winners"))],
                ["Leader Top-1 frequency", _fmt(stability.get("leader_top1_freq"))],
                ["Mean rank standard deviation", _fmt(stability.get("mean_rank_std"))],
                ["Top-1 entropy (normalised)", _fmt(stability.get("top1_entropy_normalised"))],
            ]),
            "",
            "### Most frequent winners",
            "",
            _table(["Designation", "Name", "Top-1 count", "Frequency"],
                   [[row.get("des", "—"), row.get("des_full") or "—",
                     _fmt(row.get("count")), _fmt(row.get("frequency"))] for row in winners]),
            "",
            "Frequencies describe preference uncertainty under the chosen weight "
            "distribution. They are not physical probabilities.",
            "",
        ]
    else:
        lines += [
            "## 6. Results",
            "",
            "```json",
            json.dumps(result, indent=2, default=str)[:6000],
            "```",
            "",
        ]

    lines += [
        "## 7. Reproducibility",
        "",
        _table(["Item", "Value"], [
            ["Analysis run UID", run.uid],
            ["Run kind", run.kind],
            ["Created", _fmt(run.created_at.isoformat() if run.created_at else None)],
            ["Random seed", _fmt(run.seed)],
            ["Input digest (SHA-256)", run.input_digest or "—"],
            ["Software version", run.software_version or APP_VERSION],
            ["Model version", run.model_version or me.MODEL_VERSION],
            ["Duration (ms)", _fmt(run.duration_ms)],
        ]),
        "",
        "To reproduce: open the analysis endpoint with the configuration above and "
        "the same snapshot UID. The input digest identifies the exact candidate "
        "rows used.",
        "",
        "## 8. Limitations",
        "",
    ]
    lines += [f"{i}. {text}" for i, text in enumerate(LIMITATIONS, start=1)]
    lines += [
        "",
        "---",
        "",
        "Generated by ASTRADECISION from a recorded analysis run. Values are not "
        "edited by hand.",
        "",
    ]
    return "\n".join(lines)


def build_json(db: Session, run: AnalysisRun, title: str | None = None) -> dict:
    snapshot = db.query(Snapshot).filter(Snapshot.id == run.snapshot_id).first() if run.snapshot_id else None
    return {
        "report": {
            "title": title or f"ASTRADECISION {run.kind} report",
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "software_version": APP_VERSION,
            "model_version": run.model_version or me.MODEL_VERSION,
        },
        "run": {
            "uid": run.uid, "kind": run.kind,
            "created_at": run.created_at.isoformat() if run.created_at else None,
            "seed": run.seed, "input_digest": run.input_digest,
            "duration_ms": run.duration_ms,
        },
        "config": run.config or {},
        "result": run.result or {},
        "dataset": None if snapshot is None else {
            "uid": snapshot.uid, "status": snapshot.status,
            "created_at": snapshot.created_at.isoformat() if snapshot.created_at else None,
            "nhats_endpoint": snapshot.nhats_endpoint,
            "nhats_params": snapshot.nhats_params,
            "nhats_version": snapshot.nhats_version,
            "sbdb_endpoint": snapshot.sbdb_endpoint,
            "counts": {
                "nhats": snapshot.nhats_count, "sbdb": snapshot.sbdb_count,
                "matched": snapshot.matched_count, "eligible": snapshot.eligible_count,
                "excluded": snapshot.excluded_count,
            },
            "checksum": snapshot.checksum,
        },
        "limitations": LIMITATIONS,
    }
