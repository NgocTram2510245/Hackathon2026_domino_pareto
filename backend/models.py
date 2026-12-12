"""Data-Centric Backend relational schema (4 core tables adaptable to any broad theme)."""

from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class IngestionJob(Base):
    """Tracks every batch upload / ingestion run with data-quality metrics."""
    __tablename__ = "ingestion_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    source_name: Mapped[str] = mapped_column(String(120), default="manual_upload")
    status: Mapped[str] = mapped_column(String(32), default="PENDING", index=True)
    total_rows: Mapped[int] = mapped_column(Integer, default=0)
    valid_rows: Mapped[int] = mapped_column(Integer, default=0)
    duplicate_rows: Mapped[int] = mapped_column(Integer, default=0)
    invalid_rows: Mapped[int] = mapped_column(Integer, default=0)
    error_report_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class RecordItem(Base):
    """Main normalized domain entity (rename/extend columns after 10:00 topic lock)."""
    __tablename__ = "record_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    job_id: Mapped[int] = mapped_column(Integer, ForeignKey("ingestion_jobs.id"), index=True)
    source_key: Mapped[str] = mapped_column(String(120), unique=True, index=True)  # Idempotency key
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(80), default="general", index=True)
    metric_a: Mapped[float] = mapped_column(Float, nullable=False)  # e.g., attendance %, score, usage
    metric_b: Mapped[float] = mapped_column(Float, nullable=False)  # e.g., trend, delay, error count
    raw_note: Mapped[str] = mapped_column(Text, default="")
    # Hybrid Rules + AI Enrichment fields
    risk_score: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    risk_level: Mapped[str] = mapped_column(String(24), default="LOW", index=True)  # LOW / MEDIUM / HIGH
    rule_reasons_json: Mapped[str] = mapped_column(Text, default="[]")
    ai_summary: Mapped[str] = mapped_column(Text, default="")
    ai_recommendation: Mapped[str] = mapped_column(Text, default="")
    ai_source: Mapped[str] = mapped_column(String(32), default="fallback")  # gemini | cache | fallback
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    __table_args__ = (
        Index("ix_record_category_level", "category", "risk_level"),
    )


class AiCache(Base):
    """Caches AI responses by normalized input hash to cut latency (p95) and API cost."""
    __tablename__ = "ai_cache"

    input_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    response_json: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="gemini")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AuditLog(Base):
    """Immutable audit trail for data lineage & system observability."""
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    action: Mapped[str] = mapped_column(String(64), index=True)
    entity_ref: Mapped[str] = mapped_column(String(120), default="")
    detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
