"""Export generation: CSV, JSON, Markdown research report, reproducibility ZIP."""
from __future__ import annotations

import csv
import io
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import APP_VERSION, EXPORT_DIR, EXPORT_RETENTION_COUNT, ROOT
from app.models import AnalysisRun, Asteroid, ExportArtifact, Snapshot
from app.services import analysis, experiments, math_engine as me


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _write(name: str, content: bytes) -> Path:
    path = EXPORT_DIR / name
    path.write_bytes(content)
    return path


def prune_exports(db: Session, keep: int | None = None) -> list[str]:
    """Delete every export except the newest ``keep`` records.

    Export bytes live in the database, so an unbounded export history would grow
    the database without limit. The newest records are kept (default controlled
    by ``EXPORT_RETENTION_COUNT``), older rows are removed, and any file still on
    disk for a removed row is deleted too. Returns the removed uids.
    """
    limit = EXPORT_RETENTION_COUNT if keep is None else int(keep)
    if limit < 0:
        return []
    stale = (
        db.query(ExportArtifact)
        .order_by(ExportArtifact.created_at.desc(), ExportArtifact.id.desc())
        .offset(limit)
        .all()
    )
    if not stale:
        return []
    export_root = EXPORT_DIR.resolve()
    removed: list[str] = []
    for artifact in stale:
        recorded = Path(artifact.path)
        path = recorded.resolve() if recorded.is_absolute() else (ROOT / recorded).resolve()
        if path.parent == export_root or export_root in path.parents:
            try:
                path.unlink()
            except FileNotFoundError:
                pass
        removed.append(artifact.uid)
        db.delete(artifact)
    db.commit()
    return removed


def register_export(db: Session, *, kind: str, fmt: str, filename: str, path: Path,
                    content: bytes, media_type: str, run_uid: str | None,
                    meta: dict) -> ExportArtifact:
    artifact = ExportArtifact(
        kind=kind,
        format=fmt,
        filename=filename,
        path=str(path.resolve()),
        size_bytes=len(content),
        content=content,
        run_uid=run_uid,
        meta={**meta, "media_type": media_type},
    )
    db.add(artifact)
    db.commit()
    db.refresh(artifact)
    prune_exports(db)
    return artifact


def ranking_csv(payload: dict) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    criteria = payload["active_criteria"]
    header = ["rank", "designation", "fullname", "score"] + [
        f"{c}_raw" for c in criteria
    ] + [f"{c}_normalized" for c in criteria] + [
        f"{c}_weight" for c in criteria
    ] + [f"{c}_contribution" for c in criteria] + [
        "pareto", "diameter_source", "baseline_rank", "rank_delta", "quality_flags"
    ]
    writer.writerow(header)
    for c in payload["candidates"]:
        breakdown = {b["criterion"]: b for b in c["breakdown"]}
        row = [c["rank"], c["des"], c["fullname"], c["score"]]
        row += [breakdown[k]["raw"] for k in criteria]
        row += [breakdown[k]["normalized"] for k in criteria]
        row += [breakdown[k]["weight"] for k in criteria]
        row += [breakdown[k]["contribution"] for k in criteria]
        row += [c["pareto"], c["diameter_source"], c.get("baseline_rank"), c.get("rank_delta"),
                ";".join(c.get("quality_flags") or [])]
        writer.writerow(row)
    return buffer.getvalue().encode("utf-8")


def candidates_csv(db: Session, snapshot: Snapshot) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([
        "designation", "fullname", "spkid", "orbit_class", "absolute_magnitude_h",
        "albedo", "diameter_km", "diameter_sigma_km", "diameter_source",
        "diameter_min_km", "diameter_max_km", "min_delta_v_km_s",
        "duration_of_min_dv_opportunity_days", "min_duration_days",
        "delta_v_of_min_duration_opportunity_km_s", "orbit_condition_code",
        "sbdb_condition_code", "n_via_traj", "matched_sbdb", "completeness",
        "missing_fields", "quality_flags", "exclusion_reason",
    ])
    for a in db.query(Asteroid).filter(Asteroid.snapshot_id == snapshot.id).order_by(Asteroid.des):
        writer.writerow([
            a.des, a.fullname, a.spkid, a.orbit_class, a.h_mag, a.albedo, a.diameter_km,
            a.diameter_sigma_km, a.diameter_source, a.diameter_min_km, a.diameter_max_km,
            a.min_dv_km_s, a.min_dv_duration_days, a.min_duration_days,
            a.min_duration_dv_km_s, a.occ, a.sbdb_condition_code, a.n_via_traj,
            a.matched_sbdb, a.completeness, ";".join(a.missing_fields or []),
            ";".join(a.quality_flags or []), a.exclusion_reason,
        ])
    return buffer.getvalue().encode("utf-8")


def monte_carlo_csv(result: dict) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([
        "designation", "fullname", "top1_count", "top1_frequency", "top3_frequency",
        "top5_frequency", "top_k_frequency", "mean_rank", "median_rank", "rank_std",
        "best_rank", "worst_rank", "mean_score", "score_std", "score_min", "score_max",
    ])
    for c in result.get("candidates", []):
        writer.writerow([
            c.get("des"), c.get("des_full"), c.get("top1_count"), c.get("top1_freq"),
            c.get("top3_freq"), c.get("top5_freq"), c.get(f"top{c.get('top_k', 10)}_freq"),
            c.get("mean_rank"), c.get("median_rank"), c.get("rank_std"),
            c.get("best_rank"), c.get("worst_rank"), c.get("mean_score"),
            c.get("score_std"), c.get("score_min"), c.get("score_max"),
        ])
    return buffer.getvalue().encode("utf-8")


def research_markdown(db: Session, snapshot: Snapshot, base_weights: dict | None = None) -> bytes:
    criteria = ["delta_v", "duration", "diameter"]
    dataset = analysis.build_dataset(db, snapshot, criteria, None)
    rows = dataset["rows"]
    matrix = dataset["matrix"]
    meta = analysis.dataset_meta(db, snapshot)

    # Baseline ranking (balanced) and preset scenario comparison.
    baseline_weights = {"delta_v": 1 / 3, "duration": 1 / 3, "diameter": 1 / 3}
    baseline = analysis.compute_ranking(rows, matrix, criteria, baseline_weights, "minmax")
    import numpy as np
    base_scores = np.array([c["score"] for c in baseline["candidates"]])
    base_rank_by_id = {c["id"]: c["rank"] for c in baseline["candidates"]}

    lines: list[str] = []
    lines.append("# ASTRADECISION — Generated Research Report")
    lines.append("")
    lines.append(f"Generated: {datetime.now(timezone.utc).isoformat()}  ")
    lines.append(f"Software version: `{APP_VERSION}` · Model version: `{me.MODEL_VERSION}`  ")
    lines.append(f"Dataset snapshot: `{meta['snapshot_uid']}` (retrieved {meta['created_at']})  ")
    lines.append(f"Snapshot checksum: `{meta['checksum']}`")
    lines.append("")
    lines.append("> This report is generated from the dataset snapshot above. Every number is "
                 "computed by the analysis engine; no values are transcribed or invented. "
                 "Sections that depend on analyses that have not been run are marked **pending**.")
    lines.append("")
    lines.append("## 1. Dataset description")
    lines.append("")
    lines.append(f"- NHATS summary records retrieved: **{meta['nhats_count']}**")
    lines.append(f"- SBDB NEO records retrieved: **{meta['sbdb_count']}**")
    lines.append(f"- Matched candidates: **{meta['matched_count']}** "
                 f"({meta['matched_count']/meta['nhats_count']:.1%} of NHATS records)")
    lines.append(f"- Candidates with all three primary criteria: **{meta['eligible_count']}**")
    lines.append(f"- Excluded for missing core criteria: **{meta['excluded_count']}**")
    lines.append(f"- NHATS query parameters: `{json.dumps(meta['nhats_params'], sort_keys=True)}`")
    lines.append(f"- NHATS API version: `{meta['nhats_version']}` · SBDB API version: `{meta['sbdb_version']}`")
    lines.append("")
    lines.append("### 1.1 Descriptive statistics (primary criteria)")
    lines.append("")
    lines.append("| Criterion | Unit | Direction | n | Missing | Min | Median | Mean | Max |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for j, key in enumerate(criteria):
        col = matrix[:, j]
        c = me.CRITERIA[key]
        lines.append(
            f"| {c.label} | {c.unit} | {c.direction} | {int((~np.isnan(col)).sum())} | "
            f"{int(np.isnan(col).sum())} | {np.nanmin(col):.4g} | {np.nanmedian(col):.4g} | "
            f"{np.nanmean(col):.4g} | {np.nanmax(col):.4g} |"
        )
    lines.append("")
    sources = {}
    for a in db.query(Asteroid).filter(Asteroid.snapshot_id == snapshot.id):
        key = a.diameter_source or "unavailable"
        sources[key] = sources.get(key, 0) + 1
    lines.append("### 1.2 Diameter provenance")
    lines.append("")
    for key, count in sorted(sources.items(), key=lambda kv: -kv[1]):
        lines.append(f"- `{key}`: {count} candidates")
    lines.append("")
    lines.append("## 2. Baseline ranking (equal weights, min-max normalisation)")
    lines.append("")
    lines.append("| Rank | Designation | Score | Δv (km/s) | Duration (d) | Diameter (km) | Pareto |")
    lines.append("|---|---|---|---|---|---|---|")
    for c in baseline["candidates"][:20]:
        b = {x["criterion"]: x for x in c["breakdown"]}
        lines.append(
            f"| {c['rank']} | {c['des']} | {c['score']:.4f} | {b['delta_v']['raw']} | "
            f"{b['duration']['raw']} | {b['diameter']['raw']} | {'yes' if c['pareto'] else 'no'} |"
        )
    lines.append("")
    lines.append(f"Pareto-efficient candidates in this population: **{baseline['summary']['pareto_count']}** "
                 f"of {baseline['summary']['ranked']}.")
    lines.append("")
    lines.append("## 3. Scenario comparison")
    lines.append("")
    lines.append("| Scenario | Top candidate | Top 5 | Spearman vs balanced | Top-10 overlap |")
    lines.append("|---|---|---|---|---|")
    for preset in analysis.PRESETS[:4]:
        if preset["criteria"] != criteria:
            continue
        result = analysis.compute_ranking(rows, matrix, criteria, preset["weights"], "minmax")
        ranks = np.array([c["rank"] for c in result["candidates"]])
        base_ranks = np.array([base_rank_by_id[c["id"]] for c in result["candidates"]])
        rho = me.spearman_rank_correlation(base_ranks, ranks)
        top10 = {c["id"] for c in result["candidates"][:10]}
        overlap = len(top10 & {c["id"] for c in baseline["candidates"][:10]}) / 10
        lines.append(
            f"| {preset['name']} | {result['candidates'][0]['des']} | "
            f"{', '.join(c['des'] for c in result['candidates'][:5])} | {rho:.3f} | {overlap:.2f} |"
        )
    lines.append("")
    mc_run = (db.query(AnalysisRun).filter(AnalysisRun.snapshot_id == snapshot.id,
                                          AnalysisRun.kind == "monte_carlo")
              .order_by(AnalysisRun.created_at.desc()).first())
    lines.append("## 4. Monte Carlo robustness")
    lines.append("")
    if mc_run and mc_run.result:
        result = mc_run.result
        lines.append(f"Configuration: {result.get('simulations')} simulations, seed "
                     f"`{result.get('seed')}`, Dirichlet alpha `{json.dumps(result.get('alpha'), sort_keys=True)}`, "
                     f"normalisation `{result.get('normalization')}`.")
        lines.append("")
        lines.append("| Designation | Top-1 frequency | Top-3 | Mean rank | Median rank | Rank SD |")
        lines.append("|---|---|---|---|---|---|")
        top = sorted(result.get("candidates", []), key=lambda c: -c.get("top1_freq", 0))[:10]
        for c in top:
            lines.append(
                f"| {c.get('des')} | {c.get('top1_freq', 0):.3f} | {c.get('top3_freq', 0):.3f} | "
                f"{c.get('mean_rank', 0):.2f} | {c.get('median_rank', 0):.1f} | {c.get('rank_std', 0):.2f} |"
            )
        stability = result.get("stability", {})
        lines.append("")
        lines.append(f"Distinct Top-1 winners across simulations: **{stability.get('distinct_winners')}**; "
                     f"leader share {stability.get('leader_top1_freq', 0):.3f}; normalised Top-1 entropy "
                     f"{stability.get('top1_entropy_normalised', 0):.3f}.")
        lines.append("")
        lines.append("These frequencies are conditional on the sampled weight distribution and are not "
                     "physical mission success probabilities.")
    else:
        lines.append("**Pending** — no Monte Carlo run has been recorded for this snapshot. Run the "
                     "robustness analysis to populate this section.")
    lines.append("")
    lines.append("## 5. Pareto analysis")
    lines.append("")
    lines.append(f"With the three primary criteria, **{baseline['summary']['pareto_count']}** of "
                 f"{baseline['summary']['ranked']} candidates are non-dominated. Pareto efficiency means no "
                 "other candidate is simultaneously at least as good on every criterion and strictly better "
                 "on one; it is a statement about trade-offs, not a recommendation.")
    lines.append("")
    lines.append("## 6. Normalisation sensitivity")
    lines.append("")
    comparison = me.normalization_comparison(matrix, dataset["directions"], criteria, baseline_weights, 10)
    lines.append(f"- Spearman correlation between min-max and percentile rankings: "
                 f"**{comparison['spearman_between_methods']:.4f}**")
    lines.append(f"- Kendall tau-b: **{comparison['kendall_between_methods']:.4f}**")
    lines.append(f"- Maximum rank shift: **{comparison['max_rank_shift']}** positions; "
                 f"mean absolute shift **{comparison['mean_rank_shift']:.2f}**")
    lines.append(f"- Top-10 overlap: **{comparison['top_k_overlap']:.2f}**")
    lines.append("")
    lines.append("## 7. Limitations")
    lines.append("")
    lines.append("- NHATS opportunities are constrained by the recorded query (Δv limit, duration limit, "
                 "stay time and launch window); they are not a global trajectory optimum.")
    lines.append("- Delta-v and duration are taken from the *same* NHATS opportunity record. The separate "
                 "minimum-duration opportunity is reported but not combined into an artificial profile.")
    lines.append("- Mission duration is treated as a cost criterion; shorter is not universally better for "
                 "all science objectives.")
    lines.append("- Diameter is a coarse proxy for scientific potential. Where no published diameter exists, "
                 "the value is derived from H and albedo or from the NHATS size interval, and is flagged as "
                 "derived with an uncertainty bound.")
    lines.append("- The orbit condition code measures orbit-fit quality, not navigation risk. It is only "
                 "available in the explicitly exploratory four-criterion profile.")
    lines.append("- Weighted-sum scoring assumes additive, preference-independent criteria and compensates "
                 "between them; the mission profiles are decision aids, not objective truths.")
    lines.append("- Monte Carlo robustness describes sensitivity to the chosen preference distribution, not "
                 "physical probability of mission success.")
    lines.append("")
    lines.append("## 8. Reproducibility metadata")
    lines.append("")
    lines.append(f"- Snapshot: `{meta['snapshot_uid']}`")
    lines.append(f"- Retrieval timestamp: `{meta['created_at']}`")
    lines.append(f"- Raw NHATS payload: `{meta['raw_nhats_path']}`")
    lines.append(f"- Raw SBDB payload: `{meta['raw_sbdb_path']}`")
    lines.append(f"- Snapshot checksum: `{meta['checksum']}`")
    lines.append(f"- Analysis input digest: `{analysis._input_digest(rows)}`")
    lines.append(f"- Software version: `{APP_VERSION}` · Model version: `{me.MODEL_VERSION}`")
    lines.append(f"- Normalisation: min-max (inverted for cost criteria)")
    lines.append(f"- Weights (baseline): `{json.dumps(baseline_weights, sort_keys=True)}`")
    lines.append("")
    # Recorded experiments are appended as their own sections. They come from
    # separate acquisitions, so they are served from the versioned resource
    # rather than recomputed against the active snapshot.
    try:
        lines.extend(experiments.experiment_one_markdown())
    except Exception:  # noqa: BLE001 - a missing experiment must not break the report
        lines.append("## 9. Accessibility constraints experiment (Experiment 1)")
        lines.append("")
        lines.append("Pending — the recorded experiment resource is unavailable.")
        lines.append("")
    return "\n".join(lines).encode("utf-8")


def reproducibility_bundle(db: Session, snapshot: Snapshot, run_uid: str | None = None) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        manifest = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "software_version": APP_VERSION,
            "model_version": me.MODEL_VERSION,
            "dataset": analysis.dataset_meta(db, snapshot),
            "runs": [],
            "note": (
                "Raw API payloads are included verbatim together with their request metadata. "
                "Re-running the pipeline parameters against the same API versions reproduces the "
                "cleaned dataset; API-side updates after the retrieval timestamp can change future "
                "downloads, which is why the raw payloads are included."
            ),
        }
        query = db.query(AnalysisRun).filter(AnalysisRun.snapshot_id == snapshot.id)
        if run_uid:
            query = query.filter(AnalysisRun.uid == run_uid)
        for run in query.order_by(AnalysisRun.created_at.desc()).all():
            manifest["runs"].append({
                "uid": run.uid,
                "kind": run.kind,
                "created_at": run.created_at.isoformat(),
                "config": run.config,
                "seed": run.seed,
                "model_version": run.model_version,
                "software_version": run.software_version,
                "input_digest": run.input_digest,
                "duration_ms": run.duration_ms,
            })
            zf.writestr(f"runs/{run.kind}_{run.uid}.json",
                        json.dumps({"config": run.config, "result": run.result}, indent=1, default=str))
        zf.writestr("manifest.json", json.dumps(manifest, indent=2, default=str))
        zf.writestr("dataset/candidates.csv", candidates_csv(db, snapshot))
        zf.writestr("README.md", (
            "# ASTRADECISION reproducibility package\n\n"
            f"Snapshot `{snapshot.uid}` retrieved {snapshot.created_at.isoformat()}.\n\n"
            "Contents: manifest.json (parameters, seeds, software versions), runs/ (full analysis "
            "configurations and results), dataset/candidates.csv (cleaned dataset), raw/ (verbatim "
            "API payloads and request metadata).\n"
        ).encode("utf-8"))
        raw_dir = snapshot.raw_nhats_path
        if raw_dir:
            raw_root = ROOT
            for candidate in (snapshot.raw_nhats_path, snapshot.raw_sbdb_path):
                if not candidate:
                    continue
                path = raw_root / candidate
                if path.exists():
                    zf.write(path, f"raw/{path.name}")
                    checksum_file = path.with_suffix(path.suffix + ".sha256")
                    if checksum_file.exists():
                        zf.write(checksum_file, f"raw/{checksum_file.name}")
            requests_file = raw_root / "data" / "raw" / snapshot.uid / "requests.json"
            if requests_file.exists():
                zf.write(requests_file, "raw/requests.json")
    return buffer.getvalue()


def build_export(db: Session, kind: str, fmt: str, payload_request: dict) -> ExportArtifact:
    snapshot = analysis.resolve_snapshot(db, payload_request.get("snapshot_uid"))
    stamp = _stamp()
    run_uid = payload_request.get("analysis_uid")
    if kind == "rankings":
        ranking = analysis.run_ranking(db, {**payload_request, "persist": True, "limit": 5000})
        if fmt == "csv":
            content = ranking_csv(ranking)
            media = "text/csv"
            name = f"astradecision_rankings_{stamp}.csv"
        elif fmt == "json":
            content = json.dumps(ranking, indent=2, default=str).encode("utf-8")
            media = "application/json"
            name = f"astradecision_rankings_{stamp}.json"
        else:
            raise ValueError("rankings export supports csv or json")
        path = _write(name, content)
        return register_export(db, kind=kind, fmt=fmt, filename=name, path=path, content=content,
                               media_type=media, run_uid=ranking.get("analysis_uid"),
                               meta={"snapshot_uid": snapshot.uid, "records": len(ranking["candidates"])})
    if kind == "dataset":
        if fmt == "csv":
            content = candidates_csv(db, snapshot)
            media = "text/csv"
            name = f"astradecision_dataset_{stamp}.csv"
        elif fmt == "json":
            rows = [analysis.candidate_row(a) for a in db.query(Asteroid)
                    .filter(Asteroid.snapshot_id == snapshot.id).all()]
            content = json.dumps({"dataset": analysis.dataset_meta(db, snapshot), "candidates": rows},
                                 indent=2, default=str).encode("utf-8")
            media = "application/json"
            name = f"astradecision_dataset_{stamp}.json"
        else:
            raise ValueError("dataset export supports csv or json")
        path = _write(name, content)
        return register_export(db, kind=kind, fmt=fmt, filename=name, path=path, content=content,
                               media_type=media, run_uid=None,
                               meta={"snapshot_uid": snapshot.uid, "records": snapshot.nhats_count})
    if kind == "audit":
        audit = analysis.data_audit(db, snapshot.uid)
        content = json.dumps(audit, indent=2, default=str).encode("utf-8")
        name = f"astradecision_data_audit_{stamp}.json"
        path = _write(name, content)
        return register_export(db, kind=kind, fmt="json", filename=name, path=path, content=content,
                               media_type="application/json", run_uid=None,
                               meta={"snapshot_uid": snapshot.uid})
    if kind == "research":
        content = research_markdown(db, snapshot)
        name = f"astradecision_research_report_{stamp}.md"
        path = _write(name, content)
        return register_export(db, kind=kind, fmt="md", filename=name, path=path, content=content,
                               media_type="text/markdown", run_uid=None,
                               meta={"snapshot_uid": snapshot.uid})
    if kind == "monte_carlo":
        if not run_uid:
            raise ValueError("monte_carlo export requires analysis_uid")
        run = db.query(AnalysisRun).filter(AnalysisRun.uid == run_uid).first()
        if run is None or run.kind != "monte_carlo":
            raise ValueError("analysis run not found or is not a Monte Carlo run")
        if fmt == "csv":
            content = monte_carlo_csv(run.result)
            media = "text/csv"
            name = f"astradecision_monte_carlo_{stamp}.csv"
        else:
            content = json.dumps({"config": run.config, "result": run.result}, indent=2,
                                 default=str).encode("utf-8")
            media = "application/json"
            name = f"astradecision_monte_carlo_{stamp}.json"
        path = _write(name, content)
        return register_export(db, kind=kind, fmt=fmt, filename=name, path=path, content=content,
                               media_type=media, run_uid=run_uid,
                               meta={"snapshot_uid": snapshot.uid, "simulations": run.config.get("simulations")})
    if kind == "reproducibility":
        content = reproducibility_bundle(db, snapshot, run_uid)
        name = f"astradecision_reproducibility_{stamp}.zip"
        path = _write(name, content)
        return register_export(db, kind=kind, fmt="zip", filename=name, path=path, content=content,
                               media_type="application/zip", run_uid=run_uid,
                               meta={"snapshot_uid": snapshot.uid})
    raise ValueError(f"unsupported export kind: {kind}")
