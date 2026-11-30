"""Live near-Earth object tracking endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.errors import to_http
from app.services import horizons, tracker

router = APIRouter()


@router.get("/tracker/feed")
def tracker_feed(
    start_date: str | None = Query(default=None, description="ISO date, defaults to today (UTC)"),
    end_date: str | None = Query(default=None, description="ISO date, at most 31 days after start"),
    refresh: bool = Query(default=False, description="Bypass the fresh cache for each window"),
):
    try:
        result = tracker.fetch_feed(start_date, end_date, refresh)
    except Exception as exc:  # noqa: BLE001
        raise to_http(exc)
    # Horizons sub-points are resolved after the NeoWs feed is returned; the
    # response already carries cached positions and pending placeholders.
    horizons.queue_missing(result["approaches"])
    return result


@router.get("/tracker/neo/{neo_id}")
def tracker_object(
    neo_id: str,
    epoch_ms: int | None = Query(default=None, description="Resolve the sub-point for this encounter epoch"),
):
    try:
        return tracker.fetch_object(neo_id, epoch_ms)
    except Exception as exc:  # noqa: BLE001
        raise to_http(exc)
