"""The JPL clients must refuse silently truncated populations."""
from __future__ import annotations

import pytest

from app.services import nhats, sbdb


class FakeResult:
    def __init__(self, payload):
        self.payload = payload


def test_nhats_accepts_complete_response(monkeypatch):
    monkeypatch.setattr(
        nhats,
        "fetch_json",
        lambda *args, **kwargs: FakeResult({"count": "2", "data": [{"des": "A"}, {"des": "B"}]}),
    )
    result = nhats.fetch_summary({"dv": 12, "dur": 450})
    assert len(result.payload["data"]) == 2


def test_nhats_rejects_truncated_response(monkeypatch):
    monkeypatch.setattr(
        nhats,
        "fetch_json",
        lambda *args, **kwargs: FakeResult({"count": "2", "data": [{"des": "A"}]}),
    )
    with pytest.raises(ValueError, match="incomplete"):
        nhats.fetch_summary({"dv": 12, "dur": 450})


def test_sbdb_accepts_complete_response(monkeypatch):
    monkeypatch.setattr(
        sbdb,
        "fetch_json",
        lambda *args, **kwargs: FakeResult({"count": 1, "fields": ["pdes"], "data": [["A"]]}),
    )
    assert sbdb.fetch_neo_population() is not None


def test_sbdb_rejects_truncated_response(monkeypatch):
    monkeypatch.setattr(
        sbdb,
        "fetch_json",
        lambda *args, **kwargs: FakeResult({"count": 2, "fields": ["pdes"], "data": [["A"]]}),
    )
    with pytest.raises(ValueError, match="incomplete"):
        sbdb.fetch_neo_population()
