"""Short-findings endpoint: ranking, Pareto and Monte Carlo must agree.

The test needs a completed NHATS snapshot. CI without a dataset skips it, the
same policy used by the other dataset-dependent suites.
"""
from __future__ import annotations

CONFIG = {
    "criteria": ["delta_v", "duration", "diameter"],
    "weights": {"delta_v": 1 / 3, "duration": 1 / 3, "diameter": 1 / 3},
    "normalization": "minmax",
    "simulations": 300,
    "top_n": 5,
    "seed": 20261129,
}


def test_findings_match_ranking_and_are_reproducible(client, has_dataset):
    if not has_dataset:
        return

    rank = client.post("/api/analysis/rank", json={**CONFIG, "limit": 5, "include_baseline": False})
    assert rank.status_code == 200
    expected = rank.json()["candidates"][:5]

    first = client.post("/api/analysis/findings", json=CONFIG)
    assert first.status_code == 200
    payload = first.json()
    assert payload["kind"] == "findings"
    assert payload["simulation"]["simulations"] == 300
    assert payload["simulation"]["seed"] == CONFIG["seed"]
    assert len(payload["findings"]) == 5

    for finding, candidate in zip(payload["findings"], expected):
        assert finding["id"] == candidate["id"]
        assert finding["rank"] == candidate["rank"]
        assert finding["pareto"] == candidate["pareto"]
        assert 0.0 <= finding["top1_freq"] <= 1.0
        assert 0.0 <= finding["top3_freq"] <= 1.0

    second = client.post("/api/analysis/findings", json=CONFIG)
    assert second.status_code == 200
    assert second.json()["cached"] is True
    assert second.json()["findings"] == payload["findings"]


def test_findings_reject_invalid_limits(client):
    bad = client.post("/api/analysis/findings", json={**CONFIG, "simulations": 10})
    assert bad.status_code == 422
    bad = client.post("/api/analysis/findings", json={**CONFIG, "top_n": 20})
    assert bad.status_code == 422
