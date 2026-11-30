"""Pytest configuration: make the backend package importable and provide a client."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def has_dataset(client) -> bool:
    response = client.get("/api/data/status")
    return response.status_code == 200 and response.json().get("has_data", False)


@pytest.fixture(scope="session")
def snapshot_uid(client, has_dataset) -> str | None:
    if not has_dataset:
        return None
    return client.get("/api/datasets/latest").json().get("snapshot_uid")
