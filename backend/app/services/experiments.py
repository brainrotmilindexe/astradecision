"""Recorded experiment results.

Experiments that require two different acquisitions cannot be recomputed inside a
single running instance (one active snapshot at a time, and two full populations
do not fit the free deployment's memory). The measured results are therefore
stored as a versioned resource next to the code and served read-only, with the
snapshot identifiers and generated timestamp so every number can be traced back
to the acquisition that produced it.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

RESOURCE_DIR = Path(__file__).resolve().parents[1] / "resources"

SLUG = "accessibility-constraints"


def _pct(count: int, total: int) -> float:
    return round(100.0 * count / total, 2) if total else 0.0


def chart_data(data: dict) -> dict:
    """Chart-ready rows derived from the recorded histograms."""
    f_n = data["focused"]["ranked_count"]
    b_n = data["broader"]["ranked_count"]
    hist = data["histograms"]
    dv_bins = hist["dv_bins"]
    dv_rows = [
        {
            "bin": f"{dv_bins[i]:g}–{dv_bins[i + 1]:g}",
            "focused": _pct(hist["focused_dv_counts"][i], f_n),
            "broader": _pct(hist["broader_dv_counts"][i], b_n),
        }
        for i in range(len(hist["focused_dv_counts"]))
    ]
    dur_bins = hist["duration_bins"]
    dur_rows = [
        {
            "bin": f"{dur_bins[i]}–{dur_bins[i + 1]}",
            "focused": _pct(hist["focused_duration_counts"][i], f_n),
            "broader": _pct(hist["broader_duration_counts"][i], b_n),
        }
        for i in range(len(hist["focused_duration_counts"]))
    ]
    p = data["pareto"]
    return {
        "dv": dv_rows,
        "duration": dur_rows,
        "pareto": [
            {"name": "Focused only", "count": p["focused_only"]},
            {"name": "Shared", "count": p["shared"]},
            {"name": "Broader only", "count": p["broader_only"]},
        ],
    }


@lru_cache(maxsize=1)
def experiment_one() -> dict:
    """Return the recorded Experiment 1 result bundle."""
    path = RESOURCE_DIR / "experiment1.json"
    return json.loads(path.read_text(encoding="utf-8"))


def experiment_one_summary() -> dict:
    data = experiment_one()
    return {
        "slug": SLUG,
        "title": "Experiment 1 — Accessibility Constraints Analysis",
        "kind": "population-comparison",
        "recorded_at": data["generated_at"],
        "objective": (
            "Measure how changing the mission accessibility envelope affects the eligible "
            "asteroid population and its prioritisation."
        ),
        "focused_params": data["focused"]["params"],
        "broader_params": data["broader"]["params"],
        "focused_ranked": data["focused"]["ranked_count"],
        "broader_ranked": data["broader"]["ranked_count"],
        "focused_pareto": data["pareto"]["focused_count"],
        "broader_pareto": data["pareto"]["broader_count"],
        "focused_median_dv": data["distributions"]["focused_dv"]["median"],
        "broader_median_dv": data["distributions"]["broader_dv"]["median"],
        "focused_median_duration": data["distributions"]["focused_duration"]["median"],
        "broader_median_duration": data["distributions"]["broader_duration"]["median"],
        "pareto_shared": data["pareto"]["shared"],
        "pareto_focused_only": data["pareto"]["focused_only"],
        "pareto_broader_only": data["pareto"]["broader_only"],
        "top5_overlap": data["rankings"]["top_overlap"]["5"],
        "top10_overlap": data["rankings"]["top_overlap"]["10"],
        "rank_correlation": data["rankings"]["spearman_common"],
        "observations": [
            "A 2× Δv cap and 25% duration increase multiply the eligible population 11.5× (630 → 7,242).",
            "Median minimum Δv rises 79% (5.24 → 9.37 km/s) while median duration rises only 4.6% "
            "(354 → 370 days): wider access buys reachability cost, not faster missions.",
            "Only 3 of the top 10 objects survive the change of envelope; rank correlation across the "
            "shared population is ρ ≈ 0.33 because scores are normalised within each population.",
            "Pareto membership is largely re-drawn: 18 shared, 10 focused-only, 50 broader-only. "
            "2021 GB, 2025 UD5 and 2017 BN93 stay top-five and Pareto-efficient under both profiles.",
        ],
        "charts": chart_data(data),
    }


def experiment_one_markdown() -> list[str]:
    """Report section for the generated Markdown research report."""
    data = experiment_one()
    f = data["focused"]
    b = data["broader"]
    p = data["pareto"]
    rankings = data["rankings"]
    lines = [
        "## 9. Accessibility constraints experiment (Experiment 1)",
        "",
        f"Recorded {data['generated_at']} from two dedicated acquisitions "
        f"(focused `{f['snapshot_uid']}`, broader `{b['snapshot_uid']}`). Decision model: "
        "minimum Δv, duration and diameter, equal weights, min–max normalisation, Pareto on the "
        "same three criteria.",
        "",
        "| Measure | Focused (Δv ≤ 6 km/s, ≤ 360 d) | Broader (Δv ≤ 12 km/s, ≤ 450 d) |",
        "|---|---|---|",
        f"| NHATS objects | {f['nhats_count']} | {b['nhats_count']} |",
        f"| Eligible / ranked | {f['ranked_count']} | {b['ranked_count']} |",
        f"| Pareto-efficient | {p['focused_count']} | {p['broader_count']} |",
        f"| Median minimum Δv (km/s) | {data['distributions']['focused_dv']['median']:.2f} | "
        f"{data['distributions']['broader_dv']['median']:.2f} |",
        f"| Median opportunity duration (d) | "
        f"{data['distributions']['focused_duration']['median']:.0f} | "
        f"{data['distributions']['broader_duration']['median']:.0f} |",
        "",
        f"- Pareto frontier: **{p['shared']}** shared, **{p['focused_only']}** focused-only, "
        f"**{p['broader_only']}** broader-only.",
        f"- Top-5 overlap: **{rankings['top_overlap']['5']} of 5**; top-10 overlap: "
        f"**{rankings['top_overlap']['10']} of 10**; rank correlation across the "
        f"{rankings['common_population']} shared objects: "
        f"**ρ = {rankings['spearman_common']:.2f}**.",
        "- Interpretation: widening the envelope multiplies the population and shifts the ranking; "
        "scores are normalised within each population, so ranks are not portable across profiles.",
        "",
    ]
    return lines
