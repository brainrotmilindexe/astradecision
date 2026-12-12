"""Pydantic request models with explicit validation and safe defaults."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.services.math_engine import CRITERIA, DEFAULT_CRITERIA

CriterionKey = Literal["delta_v", "duration", "diameter", "occ"]
Normalization = Literal["minmax", "percentile"]


class Filters(BaseModel):
    search: str | None = Field(default=None, max_length=120)
    min_dv: float | None = Field(default=None, ge=0, le=100)
    max_dv: float | None = Field(default=None, ge=0, le=100)
    min_duration: float | None = Field(default=None, ge=0, le=5000)
    max_duration: float | None = Field(default=None, ge=0, le=5000)
    min_diameter: float | None = Field(default=None, ge=0, le=5000)
    max_diameter: float | None = Field(default=None, ge=0, le=5000)
    occ_max: int | None = Field(default=None, ge=0, le=9)
    orbit_class: str | None = Field(default=None, max_length=24)
    matched_only: bool = False
    data_quality: Literal["any", "complete", "partial"] = "any"
    candidate_ids: list[int] | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def check_ranges(self):
        for low, high, label in (
            (self.min_dv, self.max_dv, "delta-v"),
            (self.min_duration, self.max_duration, "duration"),
            (self.min_diameter, self.max_diameter, "diameter"),
        ):
            if low is not None and high is not None and low > high:
                raise ValueError(f"{label} minimum must not exceed maximum")
        return self


class WeightsMixin(BaseModel):
    weights: dict[str, float] | None = None
    renormalize_weights: bool = False

    @field_validator("weights")
    @classmethod
    def validate_weight_values(cls, value):
        if value is None:
            return value
        for key, weight in value.items():
            if key not in CRITERIA:
                raise ValueError(f"unknown criterion '{key}'")
            if not isinstance(weight, (int, float)) or weight < 0:
                raise ValueError(f"weight for '{key}' must be a non-negative number")
        return value


class AnalysisRequest(WeightsMixin):
    snapshot_uid: str | None = None
    criteria: list[CriterionKey] = Field(default_factory=lambda: list(DEFAULT_CRITERIA))
    normalization: Normalization = "minmax"
    filters: Filters = Field(default_factory=Filters)

    @field_validator("criteria")
    @classmethod
    def validate_criteria(cls, value):
        if not value:
            raise ValueError("at least one criterion must be active")
        if len(set(value)) != len(value):
            raise ValueError("criteria must not contain duplicates")
        return value


class RankingRequest(AnalysisRequest):
    include_baseline: bool = True
    pareto_only: bool = False
    persist: bool = False
    limit: int = Field(default=1000, ge=1, le=20000)
    offset: int = Field(default=0, ge=0)


class SnapshotComparisonRequest(WeightsMixin):
    base_snapshot_uid: str = Field(min_length=1, max_length=64)
    target_snapshot_uid: str = Field(min_length=1, max_length=64)
    criteria: list[CriterionKey] = Field(default_factory=lambda: list(DEFAULT_CRITERIA))
    normalization: Normalization = "minmax"
    top_k: int = Field(default=10, ge=1, le=50)

    @field_validator("criteria")
    @classmethod
    def validate_criteria(cls, value):
        if not value:
            raise ValueError("at least one criterion must be active")
        return value


class ParetoRequest(AnalysisRequest):
    pass


class MonteCarloRequest(AnalysisRequest):
    simulations: int = Field(default=10000, ge=100, le=50000)
    seed: int = Field(default=20261129, ge=0, le=2**32 - 1)
    alpha: dict[str, float] | None = None
    top_k: int = Field(default=10, ge=1, le=100)

    @field_validator("alpha")
    @classmethod
    def validate_alpha(cls, value):
        if value is None:
            return value
        for key, alpha in value.items():
            if key not in CRITERIA:
                raise ValueError(f"unknown criterion '{key}'")
            if alpha <= 0:
                raise ValueError(f"Dirichlet parameter for '{key}' must be positive")
        return value


class FindingsRequest(AnalysisRequest):
    simulations: int = Field(default=1000, ge=100, le=5000)
    seed: int = Field(default=20261129, ge=0, le=2**32 - 1)
    top_n: int = Field(default=5, ge=3, le=10)


class SensitivityRequest(AnalysisRequest):
    top_k: int = Field(default=10, ge=1, le=50)
    steps: int = Field(default=11, ge=3, le=51)


class StatisticsRequest(AnalysisRequest):
    pass


class CompareRequest(AnalysisRequest):
    candidate_ids: list[int] = Field(min_length=2, max_length=6)


class ProfileCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=2000)
    weights: dict[str, float]
    criteria: list[CriterionKey] = Field(default_factory=lambda: list(DEFAULT_CRITERIA))
    normalization: Normalization = "minmax"

    @model_validator(mode="after")
    def check_weights(self):
        total = sum(self.weights.values())
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"weights must sum to 1.0 (received {total:.6f})")
        if any(w < 0 for w in self.weights.values()):
            raise ValueError("weights must be non-negative")
        if len(self.criteria) != len(self.weights):
            raise ValueError("weights must contain exactly one entry per active criterion")
        if set(self.criteria) != set(self.weights):
            raise ValueError("weights keys must match the active criteria")
        return self


class ProfileUpdate(ProfileCreate):
    pass


class ExportRequest(BaseModel):
    kind: Literal["rankings", "dataset", "audit", "research", "monte_carlo", "reproducibility"]
    format: Literal["csv", "json", "md", "zip"] = "csv"
    snapshot_uid: str | None = None
    analysis_uid: str | None = None
    criteria: list[CriterionKey] = Field(default_factory=lambda: list(DEFAULT_CRITERIA))
    weights: dict[str, float] | None = None
    normalization: Normalization = "minmax"
    filters: Filters = Field(default_factory=Filters)


class RefreshRequest(BaseModel):
    dv: Literal[4, 5, 6, 7, 8, 9, 10, 11, 12] = 6
    dur: Literal[60, 90, 120, 150, 180, 210, 240, 270, 300, 330, 360, 390, 420, 450] = 360
    stay: Literal[8, 16, 24, 32] = 8
    launch: Literal[
        "2020-2025", "2025-2030", "2030-2035", "2035-2040", "2040-2045", "2020-2045"
    ] = "2020-2045"


class JobRequest(BaseModel):
    kind: Literal["acquire", "connectivity", "rank", "pareto", "monte_carlo", "sensitivity"]
    config: dict = Field(default_factory=dict)
