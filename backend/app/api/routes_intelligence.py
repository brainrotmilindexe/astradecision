"""KHAGOLANVESH Intelligence endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.services import intelligence

router = APIRouter()


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    mode: str = Field(default="scientific", pattern="^(simple|scientific|research)$")


@router.get("/intelligence/meta")
def intelligence_meta():
    return intelligence.meta()


@router.post("/intelligence/ask")
def ask(body: AskRequest, db: Session = Depends(get_db)):
    try:
        result = intelligence.ask(db, body.question, body.mode)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        **result,
        "engine": intelligence.ENGINE,
        "disclaimer": (
            "Grounded answer from recorded platform data. It is not an independent scientific "
            "calculation and it does not replace the linked record."
        ),
    }
