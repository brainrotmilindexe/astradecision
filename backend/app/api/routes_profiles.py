"""Mission profile presets and user-saved profiles."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.errors import to_http
from app.database.session import get_db
from app.models import MissionProfile
from app.schemas.requests import ProfileCreate, ProfileUpdate
from app.services import analysis

router = APIRouter()


def serialize(profile: MissionProfile) -> dict:
    return {
        "uid": profile.uid,
        "name": profile.name,
        "description": profile.description,
        "weights": profile.weights,
        "criteria": profile.criteria,
        "normalization": profile.normalization,
        "is_preset": profile.is_preset,
        "created_at": profile.created_at.isoformat() if profile.created_at else None,
        "updated_at": profile.updated_at.isoformat() if profile.updated_at else None,
    }


@router.get("/profiles")
def list_profiles(db: Session = Depends(get_db)):
    custom = db.query(MissionProfile).order_by(MissionProfile.created_at.desc()).all()
    return {
        "presets": analysis.PRESETS,
        "custom": [serialize(p) for p in custom],
    }


@router.post("/profiles", status_code=201)
def create_profile(body: ProfileCreate, db: Session = Depends(get_db)):
    profile = MissionProfile(
        name=body.name.strip(),
        description=body.description,
        weights=body.weights,
        criteria=body.criteria,
        normalization=body.normalization,
        is_preset=False,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return serialize(profile)


@router.put("/profiles/{uid}")
def update_profile(uid: str, body: ProfileUpdate, db: Session = Depends(get_db)):
    profile = db.query(MissionProfile).filter(MissionProfile.uid == uid).first()
    if profile is None:
        raise HTTPException(status_code=404, detail="profile not found")
    if profile.is_preset:
        raise HTTPException(status_code=403, detail="built-in presets cannot be modified; duplicate it instead")
    profile.name = body.name.strip()
    profile.description = body.description
    profile.weights = body.weights
    profile.criteria = body.criteria
    profile.normalization = body.normalization
    db.commit()
    db.refresh(profile)
    return serialize(profile)


@router.delete("/profiles/{uid}")
def delete_profile(uid: str, db: Session = Depends(get_db)):
    profile = db.query(MissionProfile).filter(MissionProfile.uid == uid).first()
    if profile is None:
        raise HTTPException(status_code=404, detail="profile not found")
    if profile.is_preset:
        raise HTTPException(status_code=403, detail="built-in presets cannot be deleted")
    db.delete(profile)
    db.commit()
    return {"deleted": uid}
