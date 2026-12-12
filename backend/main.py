"""FastAPI entrypoint serving REST APIs, Swagger /docs, and Frontend UI directly on localhost:8000."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.database import get_db, init_db
from backend.models import AuditLog, IngestionJob, RecordItem
from backend.pipeline import build_dashboard_summary, ingest_records, parse_csv_bytes
from backend.schemas import (
    DashboardSummaryResponse,
    IngestBatchRequest,
    IngestJobResponse,
    RecordItemResponse,
    ScanRequest,
    ScanResponse,
    UniversitySummary,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT_DIR / "frontend"
DEMO_CSV = ROOT_DIR / "data" / "sample_seed.csv"
MOCK_RESPONSES = Path(__file__).with_name("fixtures") / "mock_response.json"
MockScenario = Literal["RED", "YELLOW", "GREEN", "YELLOW_MANUAL_NO_QR", "YELLOW_UNLINKED_QR"]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="TrustGate AI — Hackathon HCMUTE 2026",
    description="TrustGate scan contract and development fixtures, alongside the starter ingestion API.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    if request.url.path.rstrip("/") != "/api/scan":
        return await request_validation_exception_handler(request, exc)
    # Keep validation details without echoing page text, URLs, or image data.
    return JSONResponse(
        status_code=422,
        content={"detail": [{key: error[key] for key in ("loc", "msg", "type")} for error in exc.errors()]},
    )


@app.get("/api/health", tags=["TrustGate"])
def trustgate_health():
    return {"status": "ok", "service": "trustgate-ai"}


@app.get("/api/universities", response_model=list[UniversitySummary], tags=["TrustGate"])
def api_universities():
    return []


@app.post(
    "/api/scan",
    response_model=ScanResponse,
    tags=["TrustGate"],
    responses={501: {"description": "The real verification pipeline is not available yet."}},
)
def api_scan(
    payload: ScanRequest,
    mock: MockScenario | None = Query(default=None, description="Select a synthetic response for UI development."),
):
    if mock is None:
        raise HTTPException(status_code=501, detail="Verification pipeline is not available yet")
    fixtures = json.loads(MOCK_RESPONSES.read_text(encoding="utf-8"))
    return fixtures[mock]


def serialize_item(item: RecordItem) -> RecordItemResponse:
    return RecordItemResponse(
        id=item.id,
        job_id=item.job_id,
        source_key=item.source_key,
        title=item.title,
        category=item.category,
        metric_a=item.metric_a,
        metric_b=item.metric_b,
        raw_note=item.raw_note,
        risk_score=item.risk_score,
        risk_level=item.risk_level,
        rule_reasons=json.loads(item.rule_reasons_json or "[]"),
        ai_summary=item.ai_summary,
        ai_recommendation=item.ai_recommendation,
        ai_source=item.ai_source,
        created_at=item.created_at,
    )


@app.get("/health")
def health():
    return {"status": "ok", "service": "hackathon-data-centric-backend"}


@app.post("/api/ingest", response_model=IngestJobResponse)
def api_ingest_json(payload: IngestBatchRequest, db: Session = Depends(get_db)):
    return ingest_records(db, payload.records, source_name=payload.source_name)


@app.post("/api/ingest/csv", response_model=IngestJobResponse)
async def api_ingest_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = await file.read()
    rows = parse_csv_bytes(content)
    return ingest_records(db, rows, source_name=file.filename or "uploaded.csv")


@app.post("/api/ingest/demo", response_model=IngestJobResponse)
def api_ingest_demo(db: Session = Depends(get_db)):
    if not DEMO_CSV.exists():
        raise HTTPException(status_code=404, detail="Không tìm thấy data/sample_seed.csv")
    rows = parse_csv_bytes(DEMO_CSV.read_bytes())
    return ingest_records(db, rows, source_name="sample_seed.csv")


@app.get("/api/dashboard/summary", response_model=DashboardSummaryResponse)
def api_dashboard_summary(db: Session = Depends(get_db)):
    return build_dashboard_summary(db)


@app.get("/api/items", response_model=list[RecordItemResponse])
def api_list_items(
    risk_level: str | None = Query(default=None),
    category: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    stmt = select(RecordItem).order_by(desc(RecordItem.risk_score), desc(RecordItem.id)).limit(limit)
    if risk_level:
        stmt = stmt.where(RecordItem.risk_level == risk_level.upper())
    if category:
        stmt = stmt.where(RecordItem.category == category)
    items = db.scalars(stmt).all()
    return [serialize_item(i) for i in items]


@app.get("/api/items/{item_id}", response_model=RecordItemResponse)
def api_get_item(item_id: int, db: Session = Depends(get_db)):
    item = db.get(RecordItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi")
    return serialize_item(item)


@app.get("/api/jobs")
def api_list_jobs(limit: int = 20, db: Session = Depends(get_db)):
    jobs = db.scalars(select(IngestionJob).order_by(desc(IngestionJob.id)).limit(limit)).all()
    return [
        {
            "job_id": j.id,
            "source_name": j.source_name,
            "status": j.status,
            "total_rows": j.total_rows,
            "valid_rows": j.valid_rows,
            "duplicate_rows": j.duplicate_rows,
            "invalid_rows": j.invalid_rows,
            "errors": json.loads(j.error_report_json or "[]"),
            "created_at": j.created_at,
        }
        for j in jobs
    ]


@app.get("/api/audit")
def api_audit_logs(limit: int = 30, db: Session = Depends(get_db)):
    logs = db.scalars(select(AuditLog).order_by(desc(AuditLog.id)).limit(limit)).all()
    return [
        {
            "id": l.id,
            "action": l.action,
            "entity_ref": l.entity_ref,
            "detail": l.detail,
            "created_at": l.created_at,
        }
        for l in logs
    ]


# Serve Frontend directly so 1-click run.bat opens http://localhost:8000 with zero CORS issues
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/")
    def serve_index():
        return FileResponse(FRONTEND_DIR / "index.html")
