"""Knowledge endpoints: concepts, the interactive tree and unified search."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.services import knowledge

router = APIRouter()


@router.get("/knowledge/concepts")
def list_concepts():
    return knowledge.concept_payload()


@router.get("/knowledge/concepts/{concept_id}")
def get_concept(concept_id: str):
    try:
        return knowledge.concept(concept_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/knowledge/pages")
def list_pages():
    return {"count": len(knowledge.PAGES), "pages": knowledge.PAGES}


@router.get("/knowledge/tree/{identifier}")
def get_tree(identifier: str, db: Session = Depends(get_db)):
    try:
        return knowledge.build_tree(db, identifier)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/knowledge/search")
def search_knowledge(
    q: str = Query(min_length=2, max_length=80),
    limit: int = Query(default=8, ge=1, le=25),
    db: Session = Depends(get_db),
):
    try:
        return knowledge.search(db, q, limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
