"""Report generation from recorded analysis runs."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import AnalysisRun
from app.services import reports

router = APIRouter()


@router.get("/reports")
def list_reports(kind: str | None = None, limit: int = Query(default=30, ge=1, le=200),
                 db: Session = Depends(get_db)):
    """Runs that can be turned into a report, newest first."""
    query = db.query(AnalysisRun)
    if kind:
        query = query.filter(AnalysisRun.kind == kind)
    runs = query.order_by(AnalysisRun.created_at.desc()).limit(limit).all()
    return {
        "reports": [
            {
                "analysis_uid": run.uid,
                "kind": run.kind,
                "created_at": run.created_at.isoformat() if run.created_at else None,
                "model_version": run.model_version,
                "seed": run.seed,
                "markdown": f"/api/reports/{run.uid}.md",
                "json": f"/api/reports/{run.uid}.json",
            }
            for run in runs
        ],
        "formats": {
            "markdown": "full narrative report, printable to PDF from the browser",
            "json": "the same run as structured data",
            "pdf": "not generated on the server; use the browser print dialog on the Markdown report",
        },
    }


@router.get("/reports/{uid}.md", response_class=PlainTextResponse)
def report_markdown(uid: str, title: str | None = Query(default=None, max_length=160),
                    db: Session = Depends(get_db)):
    run = db.query(AnalysisRun).filter(AnalysisRun.uid == uid).first()
    if run is None:
        raise HTTPException(status_code=404, detail=f"analysis run {uid} not found")
    return PlainTextResponse(
        reports.build_markdown(db, run, title),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="astradecision-report-{uid[:8]}.md"'},
    )


@router.get("/reports/{uid}.json")
def report_json(uid: str, title: str | None = Query(default=None, max_length=160),
                db: Session = Depends(get_db)):
    run = db.query(AnalysisRun).filter(AnalysisRun.uid == uid).first()
    if run is None:
        raise HTTPException(status_code=404, detail=f"analysis run {uid} not found")
    return reports.build_json(db, run, title)
