"""Pydantic v2 request/response contracts (adapt fields after 10:00 topic lock)."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field, field_validator


class RawRecordInput(BaseModel):
    source_key: str = Field(..., min_length=1, max_length=120, description="Unique ID for deduplication")
    title: str = Field(..., min_length=1, max_length=200)
    category: str = Field(default="general", max_length=80)
    metric_a: float = Field(..., ge=0.0, le=100.0, description="Primary metric (0-100)")
    metric_b: float = Field(..., ge=0.0, le=100.0, description="Secondary metric (0-100)")
    raw_note: str = Field(default="", max_length=1000)

    @field_validator("source_key", "title", "category", mode="before")
    @classmethod
    def strip_text(cls, v: Any) -> str:
        if v is None:
            return ""
        return str(v).strip()


class IngestBatchRequest(BaseModel):
    source_name: str = Field(default="api_json")
    records: list[dict[str, Any]] = Field(default_factory=list)


class RowError(BaseModel):
    row_index: int
    source_key: str = ""
    reason: str


class IngestJobResponse(BaseModel):
    job_id: int
    source_name: str
    status: str
    total_rows: int
    valid_rows: int
    duplicate_rows: int
    invalid_rows: int
    errors: list[RowError]
    created_at: datetime


class RecordItemResponse(BaseModel):
    id: int
    job_id: int
    source_key: str
    title: str
    category: str
    metric_a: float
    metric_b: float
    raw_note: str
    risk_score: float
    risk_level: str
    rule_reasons: list[str]
    ai_summary: str
    ai_recommendation: str
    ai_source: str
    created_at: datetime


class DashboardSummaryResponse(BaseModel):
    total_items: int
    high_risk_count: int
    medium_risk_count: int
    low_risk_count: int
    avg_risk_score: float
    total_jobs: int
    total_rejected_or_dup_rows: int
    by_category: dict[str, int]
    by_risk_level: dict[str, int]
