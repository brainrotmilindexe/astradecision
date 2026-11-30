"""Consistent HTTP error translation for service-layer exceptions."""
from __future__ import annotations

from fastapi import HTTPException

from app.services.jobs import JobConflict
from app.services.tracker import TrackerError


def to_http(exc: Exception) -> HTTPException:
    if isinstance(exc, TrackerError):
        return HTTPException(status_code=502, detail=str(exc))
    if isinstance(exc, LookupError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, JobConflict):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, PermissionError):
        return HTTPException(status_code=403, detail=str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(status_code=422, detail=str(exc))
    return HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}")
