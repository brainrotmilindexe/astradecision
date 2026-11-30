"""Export generation and download."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.api.errors import to_http
from app.core.config import EXPORT_DIR, ROOT
from app.database.session import get_db
from app.models import ExportArtifact
from app.schemas.requests import ExportRequest
from app.services import exports

router = APIRouter()


def serialize(artifact: ExportArtifact) -> dict:
    return {
        "uid": artifact.uid,
        "kind": artifact.kind,
        "format": artifact.format,
        "filename": artifact.filename,
        "path": artifact.path,
        "size_bytes": artifact.size_bytes,
        "run_uid": artifact.run_uid,
        "meta": artifact.meta,
        "created_at": artifact.created_at.isoformat() if artifact.created_at else None,
        "download_url": f"/api/exports/{artifact.uid}/download",
    }


@router.post("/exports", status_code=201)
def create_export(body: ExportRequest, db: Session = Depends(get_db)):
    try:
        artifact = exports.build_export(db, body.kind, body.format, body.model_dump())
    except Exception as exc:  # noqa: BLE001
        raise to_http(exc)
    return serialize(artifact)


@router.get("/exports")
def list_exports(limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)):
    artifacts = db.query(ExportArtifact).order_by(ExportArtifact.created_at.desc()).limit(limit).all()
    return {"exports": [serialize(a) for a in artifacts]}


@router.get("/exports/{uid}")
def get_export(uid: str, db: Session = Depends(get_db)):
    artifact = db.query(ExportArtifact).filter(ExportArtifact.uid == uid).first()
    if artifact is None:
        raise HTTPException(status_code=404, detail="export not found")
    return serialize(artifact)


@router.get("/exports/{uid}/download")
def download_export(uid: str, db: Session = Depends(get_db)):
    artifact = db.query(ExportArtifact).filter(ExportArtifact.uid == uid).first()
    if artifact is None:
        raise HTTPException(status_code=404, detail="export not found")
    media_type = (artifact.meta or {}).get("media_type", "application/octet-stream")
    # Exports are stored in the database, so the download survives an instance
    # restart even though the export directory itself does not.
    if artifact.content is not None:
        return Response(
            content=artifact.content,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{artifact.filename}"'},
        )
    # Older rows created before files were stored in the row fall back to disk.
    # Those rows hold a root-relative path; newer ones store an absolute path,
    # which also covers data directories mounted outside the project.
    recorded = Path(artifact.path)
    path = recorded.resolve() if recorded.is_absolute() else (ROOT / recorded).resolve()
    export_root = EXPORT_DIR.resolve()
    if export_root not in path.parents and path != export_root:
        raise HTTPException(status_code=403, detail="export path is outside the export directory")
    if not path.exists():
        raise HTTPException(status_code=404, detail="export file is missing from storage")
    return FileResponse(path, filename=artifact.filename, media_type=media_type)
