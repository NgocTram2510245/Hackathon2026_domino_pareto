"""
Core Data-Centric Pipeline:
Ingest -> Pydantic Validate (isolate bad rows) -> Deduplicate (idempotency) ->
Hybrid SQL/Rule Scoring -> DB-Cached AI Enrichment -> Persist + Audit Trail.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from typing import Any
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.ai_service import enrich_with_ai
from backend.models import AiCache, AuditLog, IngestionJob, RecordItem
from backend.schemas import IngestJobResponse, RawRecordInput, RowError


def compute_rule_score(rec: RawRecordInput) -> tuple[float, str, list[str]]:
    """
    Transparent deterministic scoring (customize thresholds after 10:00 topic lock).
    Example semantics:
      - metric_a: health/performance score (0-100, lower = higher risk)
      - metric_b: anomaly/delay/absence indicator (0-100, higher = higher risk)
    """
    score = round(0.55 * (100.0 - rec.metric_a) + 0.45 * rec.metric_b, 2)
    reasons: list[str] = []
    if rec.metric_a < 50:
        reasons.append(f"Chỉ số A thấp ({rec.metric_a:.1f} < 50)")
    if rec.metric_b >= 60:
        reasons.append(f"Chỉ số cảnh báo B cao ({rec.metric_b:.1f} ≥ 60)")
    if rec.raw_note and any(k in rec.raw_note.lower() for k in ("khẩn", "lỗi", "nguy cơ", "vắng", "chậm")):
        score = min(100.0, round(score + 10.0, 2))
        reasons.append("Ghi chú có từ khóa tín hiệu rủi ro")

    if score >= 65:
        level = "HIGH"
    elif score >= 40:
        level = "MEDIUM"
    else:
        level = "LOW"
    return score, level, reasons


def make_ai_hash(rec: RawRecordInput, score: float, level: str) -> str:
    canonical = json.dumps(
        {
            "title": rec.title,
            "category": rec.category,
            "metric_a": round(rec.metric_a, 2),
            "metric_b": round(rec.metric_b, 2),
            "raw_note": rec.raw_note,
            "score": score,
            "level": level,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def get_or_compute_ai(
    db: Session, rec: RawRecordInput, score: float, level: str, reasons: list[str]
) -> dict[str, Any]:
    input_hash = make_ai_hash(rec, score, level)
    cached = db.get(AiCache, input_hash)
    if cached:
        data = json.loads(cached.response_json)
        data["source"] = "cache"
        return data

    result = enrich_with_ai(rec.model_dump(), score, level, reasons)
    db.add(
        AiCache(
            input_hash=input_hash,
            response_json=json.dumps(result, ensure_ascii=False),
            source=result.get("source", "fallback"),
        )
    )
    return result


def ingest_records(db: Session, raw_rows: list[dict[str, Any]], source_name: str = "upload") -> IngestJobResponse:
    job = IngestionJob(source_name=source_name, status="PROCESSING", total_rows=len(raw_rows))
    db.add(job)
    db.flush()

    errors: list[RowError] = []
    valid_count = 0
    dup_count = 0
    invalid_count = 0

    # Track keys already seen in DB + current batch for strict idempotency
    existing_keys = set(db.scalars(select(RecordItem.source_key)).all())
    seen_in_batch: set[str] = set()

    for idx, row in enumerate(raw_rows, start=1):
        raw_key = str(row.get("source_key", "") or "").strip()
        try:
            validated = RawRecordInput(**row)
        except ValidationError as exc:
            invalid_count += 1
            first_err = exc.errors()[0]
            loc = ".".join(str(x) for x in first_err.get("loc", []))
            errors.append(
                RowError(row_index=idx, source_key=raw_key, reason=f"Sai schema tại '{loc}': {first_err.get('msg')}")
            )
            continue

        if validated.source_key in existing_keys or validated.source_key in seen_in_batch:
            dup_count += 1
            errors.append(
                RowError(row_index=idx, source_key=validated.source_key, reason="Bản ghi trùng source_key (đã chặn)")
            )
            continue

        seen_in_batch.add(validated.source_key)
        score, level, reasons = compute_rule_score(validated)
        ai_out = get_or_compute_ai(db, validated, score, level, reasons)

        db.add(
            RecordItem(
                job_id=job.id,
                source_key=validated.source_key,
                title=validated.title,
                category=validated.category,
                metric_a=validated.metric_a,
                metric_b=validated.metric_b,
                raw_note=validated.raw_note,
                risk_score=score,
                risk_level=level,
                rule_reasons_json=json.dumps(reasons, ensure_ascii=False),
                ai_summary=ai_out["summary"],
                ai_recommendation=ai_out["recommendation"],
                ai_source=ai_out["source"],
            )
        )
        valid_count += 1

    job.valid_rows = valid_count
    job.duplicate_rows = dup_count
    job.invalid_rows = invalid_count
    job.error_report_json = json.dumps([e.model_dump() for e in errors], ensure_ascii=False)
    job.status = "DONE"

    db.add(
        AuditLog(
            action="INGEST_BATCH",
            entity_ref=f"job:{job.id}",
            detail=f"source={source_name} total={len(raw_rows)} valid={valid_count} dup={dup_count} invalid={invalid_count}",
        )
    )
    db.commit()
    db.refresh(job)

    return IngestJobResponse(
        job_id=job.id,
        source_name=job.source_name,
        status=job.status,
        total_rows=job.total_rows,
        valid_rows=job.valid_rows,
        duplicate_rows=job.duplicate_rows,
        invalid_rows=job.invalid_rows,
        errors=errors,
        created_at=job.created_at,
    )


def parse_csv_bytes(content: bytes) -> list[dict[str, Any]]:
    text = content.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    return [dict(row) for row in reader]


def build_dashboard_summary(db: Session) -> dict[str, Any]:
    total_items = db.scalar(select(func.count(RecordItem.id))) or 0
    avg_score = db.scalar(select(func.avg(RecordItem.risk_score))) or 0.0
    level_rows = db.execute(select(RecordItem.risk_level, func.count(RecordItem.id)).group_by(RecordItem.risk_level)).all()
    cat_rows = db.execute(select(RecordItem.category, func.count(RecordItem.id)).group_by(RecordItem.category)).all()

    by_level = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for lvl, cnt in level_rows:
        by_level[str(lvl)] = int(cnt)

    by_category = {str(cat): int(cnt) for cat, cnt in cat_rows}
    total_jobs = db.scalar(select(func.count(IngestionJob.id))) or 0
    rejected = db.scalar(select(func.coalesce(func.sum(IngestionJob.duplicate_rows + IngestionJob.invalid_rows), 0))) or 0

    return {
        "total_items": int(total_items),
        "high_risk_count": by_level["HIGH"],
        "medium_risk_count": by_level["MEDIUM"],
        "low_risk_count": by_level["LOW"],
        "avg_risk_score": round(float(avg_score), 2),
        "total_jobs": int(total_jobs),
        "total_rejected_or_dup_rows": int(rejected),
        "by_category": by_category,
        "by_risk_level": by_level,
    }
