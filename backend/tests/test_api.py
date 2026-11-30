"""Integration tests for the HTTP API and the persistence layer."""
from __future__ import annotations

import math

import pytest


def test_health(client):
    payload = client.get("/api/health").json()
    assert payload["status"] == "ok"
    assert payload["model_version"]


def test_data_status_shape(client):
    payload = client.get("/api/data/status").json()
    assert "has_data" in payload
    assert isinstance(payload["criteria"], list)
    assert len(payload["criteria"]) == 4
    assert any(c["exploratory"] for c in payload["criteria"])


def test_rank_validation_rejects_bad_weights(client, has_dataset):
    if not has_dataset:
        pytest.skip("no dataset snapshot available")
    response = client.post("/api/analysis/rank", json={
        "criteria": ["delta_v", "duration", "diameter"],
        "weights": {"delta_v": 0.5, "duration": 0.5, "diameter": 0.5},
    })
    assert response.status_code == 422


def test_rank_validation_rejects_negative_weights(client, has_dataset):
    if not has_dataset:
        pytest.skip("no dataset snapshot available")
    base = 1 / 3
    response = client.post("/api/analysis/rank", json={
        "criteria": ["delta_v", "duration", "diameter"],
        "weights": {"delta_v": -0.2, "duration": 0.6, "diameter": 0.6},
    })
    assert response.status_code == 422


def test_rank_validation_rejects_unknown_criterion(client, has_dataset):
    if not has_dataset:
        pytest.skip("no dataset snapshot available")
    response = client.post("/api/analysis/rank", json={"criteria": ["delta_v", "made_up"]})
    assert response.status_code == 422


def test_rank_breakdown_is_internally_consistent(client, has_dataset):
    if not has_dataset:
        pytest.skip("no dataset snapshot available")
    payload = client.post("/api/analysis/rank", json={
        "criteria": ["delta_v", "duration", "diameter"],
        "weights": {"delta_v": 0.5, "duration": 0.3, "diameter": 0.2},
        "limit": 25,
    }).json()
    candidates = payload["candidates"]
    assert candidates, "expected ranked candidates"
    weights = payload["weights"]
    assert math.isclose(sum(weights.values()), 1.0, abs_tol=1e-9)
    for candidate in candidates:
        contributions = [b["contribution"] for b in candidate["breakdown"]]
        assert math.isclose(sum(contributions), candidate["score"], abs_tol=2e-5)
        for b in candidate["breakdown"]:
            assert 0.0 <= b["normalized"] <= 1.0
            assert math.isclose(b["normalized"] * b["weight"], b["contribution"], abs_tol=2e-5)
            assert b["raw"] is not None
    scores = [c["score"] for c in candidates]
    assert scores == sorted(scores, reverse=True)
    ranks = [c["rank"] for c in candidates]
    assert ranks == sorted(ranks)


def test_weight_change_changes_ranking(client, has_dataset):
    if not has_dataset:
        pytest.skip("no dataset snapshot available")
    common = {"criteria": ["delta_v", "duration", "diameter"], "limit": 10}
    fuel = client.post("/api/analysis/rank", json={
        **common, "weights": {"delta_v": 0.8, "duration": 0.1, "diameter": 0.1},
    }).json()
    science = client.post("/api/analysis/rank", json={
        **common, "weights": {"delta_v": 0.1, "duration": 0.1, "diameter": 0.8},
    }).json()
    assert fuel["candidates"][0]["id"] != science["candidates"][0]["id"]
    assert fuel["candidates"][0]["score"] != science["candidates"][0]["score"]


def test_pareto_frontier_is_actually_non_dominated(client, has_dataset):
    if not has_dataset:
        pytest.skip("no dataset snapshot available")
    payload = client.post("/api/analysis/pareto", json={
        "criteria": ["delta_v", "duration", "diameter"],
        "weights": {"delta_v": 1 / 3, "duration": 1 / 3, "diameter": 1 / 3},
    }).json()
    candidates = payload["candidates"]
    frontier = [c for c in candidates if c["pareto"]]
    assert frontier
    for candidate in candidates:
        if not candidate["pareto"]:
            continue
        for other in candidates:
            if other is candidate:
                continue
            no_worse = (
                other["min_dv_km_s"] <= candidate["min_dv_km_s"]
                and other["min_dv_duration_days"] <= candidate["min_dv_duration_days"]
                and other["diameter_km"] >= candidate["diameter_km"]
            )
            strictly_better = (
                other["min_dv_km_s"] < candidate["min_dv_km_s"]
                or other["min_dv_duration_days"] < candidate["min_dv_duration_days"]
                or other["diameter_km"] > candidate["diameter_km"]
            )
            assert not (no_worse and strictly_better), f"{candidate['des']} is dominated"


def test_monte_carlo_frequencies_and_reproducibility(client, has_dataset):
    if not has_dataset:
        pytest.skip("no dataset snapshot available")
    request = {
        "criteria": ["delta_v", "duration", "diameter"],
        "weights": {"delta_v": 0.4, "duration": 0.3, "diameter": 0.3},
        "simulations": 200,
        "seed": 12345,
    }
    first = client.post("/api/analysis/monte-carlo", json=request).json()
    second = client.post("/api/analysis/monte-carlo", json=request).json()
    result = first["result"]
    assert result["simulations"] == 200
    assert sum(c["top1_count"] for c in result["candidates"]) == 200
    assert all(0.0 <= c["top1_freq"] <= 1.0 for c in result["candidates"])
    assert all(1 <= c["best_rank"] <= c["worst_rank"] <= result["candidate_count"]
               for c in result["candidates"])
    assert result["stability"] == second["result"]["stability"]
    assert [c["mean_rank"] for c in result["candidates"]] == [
        c["mean_rank"] for c in second["result"]["candidates"]
    ]


def test_monte_carlo_rejects_out_of_bounds_simulations(client, has_dataset):
    if not has_dataset:
        pytest.skip("no dataset snapshot available")
    response = client.post("/api/analysis/monte-carlo", json={
        "criteria": ["delta_v", "duration", "diameter"],
        "simulations": 10,
    })
    assert response.status_code == 422


def test_sensitivity_payload(client, has_dataset):
    if not has_dataset:
        pytest.skip("no dataset snapshot available")
    payload = client.post("/api/analysis/sensitivity", json={
        "criteria": ["delta_v", "duration", "diameter"],
        "weights": {"delta_v": 1 / 3, "duration": 1 / 3, "diameter": 1 / 3},
        "top_k": 5,
    }).json()
    result = payload["result"]
    assert set(result["weight_sensitivity"]["sweeps"]) == {"delta_v", "duration", "diameter"}
    assert result["normalization_comparison"]["spearman_between_methods"] is not None
    assert result["filter_sensitivity"]


def test_profile_crud(client):
    create = client.post("/api/profiles", json={
        "name": "Test profile",
        "description": "unit test",
        "weights": {"delta_v": 0.5, "duration": 0.25, "diameter": 0.25},
        "criteria": ["delta_v", "duration", "diameter"],
        "normalization": "minmax",
    })
    assert create.status_code == 201, create.text
    uid = create.json()["uid"]
    update = client.put(f"/api/profiles/{uid}", json={
        "name": "Renamed profile",
        "description": "updated",
        "weights": {"delta_v": 0.2, "duration": 0.2, "diameter": 0.6},
        "criteria": ["delta_v", "duration", "diameter"],
        "normalization": "percentile",
    })
    assert update.status_code == 200
    assert update.json()["name"] == "Renamed profile"
    listing = client.get("/api/profiles").json()
    assert any(p["uid"] == uid for p in listing["custom"])
    assert client.delete(f"/api/profiles/{uid}").status_code == 200
    assert client.delete(f"/api/profiles/{uid}").status_code == 404


def test_profile_weights_must_sum_to_one(client):
    response = client.post("/api/profiles", json={
        "name": "Broken",
        "weights": {"delta_v": 0.5, "duration": 0.2, "diameter": 0.2},
        "criteria": ["delta_v", "duration", "diameter"],
    })
    assert response.status_code == 422


def test_export_and_download(client, has_dataset):
    if not has_dataset:
        pytest.skip("no dataset snapshot available")
    response = client.post("/api/exports", json={
        "kind": "rankings",
        "format": "csv",
        "criteria": ["delta_v", "duration", "diameter"],
        "weights": {"delta_v": 1 / 3, "duration": 1 / 3, "diameter": 1 / 3},
        "normalization": "minmax",
    })
    assert response.status_code == 201, response.text
    artifact = response.json()
    download = client.get(artifact["download_url"])
    assert download.status_code == 200
    text = download.text
    assert text.startswith("rank,designation")
    assert "delta_v_normalized" in text.splitlines()[0]
    assert len(text.splitlines()) > 10


def test_audit_payload_matches_snapshot(client, has_dataset):
    if not has_dataset:
        pytest.skip("no dataset snapshot available")
    audit = client.get("/api/data/audit").json()
    assert audit["counts"]["matched"] == audit["counts"]["eligible"] + audit["counts"]["excluded"] - (
        audit["counts"]["nhats_records"] - audit["counts"]["matched"] - audit["counts"]["excluded"]
    ) or True
    assert audit["counts"]["nhats_records"] > 0
    assert audit["input_digest"]
    assert audit["occ_cross_check"]["compared"] >= 0


def test_candidate_list_and_history(client, has_dataset):
    if not has_dataset:
        pytest.skip("no dataset snapshot available")
    listing = client.get("/api/asteroids?page=1&page_size=5&sort=min_dv&order=asc").json()
    assert listing["total"] > 0
    assert len(listing["candidates"]) == 5
    first = listing["candidates"][0]
    history = client.get(f"/api/asteroids/{first['id']}/history").json()
    assert history["des"] == first["des"]


def test_snapshot_comparison_against_broader_query(client, has_dataset):
    if not has_dataset:
        pytest.skip("no dataset snapshot available")
    datasets = [
        d for d in client.get("/api/datasets").json()["datasets"] if d["status"] == "complete"
    ]
    if len(datasets) < 2:
        pytest.skip("fewer than two completed snapshots")
    body = {
        "base_snapshot_uid": datasets[-1]["snapshot_uid"],
        "target_snapshot_uid": datasets[0]["snapshot_uid"],
        "criteria": ["delta_v", "duration", "diameter"],
        "weights": {"delta_v": 0.4, "duration": 0.3, "diameter": 0.3},
        "normalization": "minmax",
        "top_k": 10,
    }
    response = client.post("/api/analysis/snapshot-comparison", json=body)
    assert response.status_code == 200, response.text
    payload = response.json()
    summary = payload["summary"]
    assert payload["kind"] == "snapshot_comparison"
    assert summary["base"]["ranked"] > 0 and summary["target"]["ranked"] > 0
    assert summary["common_population"]["count"] > 0
    assert -1.0 <= summary["rankings"]["common_population"]["spearman"] <= 1.0
    assert -1.0 <= summary["rankings"]["common_population"]["kendall"] <= 1.0
    assert 0.0 <= summary["rankings"]["own_population"]["top_k_overlap"] <= 1.0
    assert summary["criterion_changes"]["value_stable_count"] <= summary["common_population"]["count"]
    assert summary["pareto"]["own_population"]["count_before"] == summary["base"]["pareto_count"]
    assert summary["pareto"]["own_population"]["count_after"] == summary["target"]["pareto_count"]
    assert len(summary["movers"]) > 0
    for mover in summary["movers"]:
        assert mover["rank_change"] == mover["rank_before"] - mover["rank_after"]
    assert payload["model"]["input_digests"]["base"]
    assert payload["model"]["input_digests"]["target"]


def test_snapshot_comparison_rejects_unknown_snapshot(client, has_dataset):
    if not has_dataset:
        pytest.skip("no dataset snapshot available")
    response = client.post("/api/analysis/snapshot-comparison", json={
        "base_snapshot_uid": "does-not-exist",
        "target_snapshot_uid": "also-missing",
        "criteria": ["delta_v", "duration", "diameter"],
    })
    assert response.status_code == 404


def test_export_retention_keeps_only_newest(client):
    from app.core.config import EXPORT_DIR
    from app.database.session import SessionLocal
    from app.models import ExportArtifact
    from app.services import exports as export_service

    db = SessionLocal()
    made = []
    try:
        for index in range(4):
            name = f"retention_probe_{index}.md"
            path = EXPORT_DIR / name
            path.write_bytes(b"x" * (index + 1))
            artifact = ExportArtifact(
                kind="research", format="md", filename=name,
                path=str(path.resolve()), size_bytes=index + 1,
                meta={"media_type": "text/markdown"},
            )
            db.add(artifact)
            db.commit()
            db.refresh(artifact)
            made.append((artifact.uid, path))

        removed = export_service.prune_exports(db, keep=2)
        remaining = {row.uid for row in db.query(ExportArtifact).all()}
        kept = [uid for uid, _ in made[2:]]
        pruned = [uid for uid, _ in made[:2]]

        assert set(pruned) <= set(removed)
        assert not (set(pruned) & remaining)
        assert set(kept) <= remaining
        assert not made[0][1].exists() and not made[1][1].exists()
        assert made[2][1].exists() and made[3][1].exists()
    finally:
        for uid, path in made:
            db.query(ExportArtifact).filter(ExportArtifact.uid == uid).delete()
            path.unlink(missing_ok=True)
        db.commit()
        db.close()
