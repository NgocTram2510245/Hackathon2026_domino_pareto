"""FastAPI entrypoint serving REST APIs, Swagger /docs, and Frontend UI directly on localhost:8000."""

from __future__ import annotations

import json
import os
from pathlib import Path
from time import perf_counter
from typing import Literal
from urllib.parse import urlsplit
from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.ai_extractor import extract_payment_context
from backend.database import get_db
from backend.harness import enabled as harness_enabled, scan as scan_with_harness
from backend.harness_journey import journeys
from backend.knowledge_base import load_universities
from backend.models import AuditLog, IngestionJob, RecordItem
from backend.pipeline import build_dashboard_summary, ingest_records, parse_csv_bytes
from backend.qr_decoder import classify_qr, decode_qr
from backend.scan_privacy import public_scan_response
from backend.schemas import (
    DashboardSummaryResponse,
    DomainResult,
    IngestBatchRequest,
    IngestJobResponse,
    JourneyCapability,
    MAX_QR_BASE64_LENGTH,
    RecordItemResponse,
    ScanRequest,
    ScanResponse,
    UniversitySummary,
)
from backend.verification import verify_payment
from backend.vietqr_parser import qr_result

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT_DIR / "frontend"
DEMO_PAGES_DIR = ROOT_DIR / "demo" / "pages"
DEMO_ASSETS_DIR = ROOT_DIR / "demo" / "assets"
DEMO_CSV = ROOT_DIR / "data" / "sample_seed.csv"
MOCK_RESPONSES = Path(__file__).with_name("fixtures") / "mock_response.json"
MockScenario = Literal["RED", "YELLOW", "GREEN", "YELLOW_MANUAL_NO_QR", "YELLOW_UNLINKED_QR"]


app = FastAPI(
    title="TrustGate AI — Hackathon HCMUTE 2026",
    description="TrustGate AI: verify a tuition payment request (page, text and QR) against registry evidence.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.getenv(
        "TRUSTGATE_ALLOWED_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000"
    ).split(",") if origin.strip() and origin.strip() != "*"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class LimitScanBody:
    """Cap buffered scan bodies, including requests without a Content-Length."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST" or scope["path"].rstrip("/") != "/api/scan":
            await self.app(scope, receive, send)
            return
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > MAX_QR_BASE64_LENGTH + 256 * 1024:
                await JSONResponse({"detail": "Scan request exceeds the size limit"}, status_code=413)(scope, receive, send)
                return
            body.extend(chunk)
            if not message.get("more_body"):
                break

        async def replay():
            if body is not None:
                return consume()
            return await receive()

        def consume():
            nonlocal body
            message = {"type": "http.request", "body": bytes(body), "more_body": False}
            body = None
            return message

        await self.app(scope, replay, send)


app.add_middleware(LimitScanBody)


@app.middleware("http")
async def revalidate_local_pages(request: Request, call_next):
    # The Web App and demo pages change often during the event; make browsers
    # revalidate them (ETag, 304) instead of mixing a cached page with new scripts.
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith(("/static/", "/demo/")):
        response.headers.setdefault("Cache-Control", "no-cache")
    return response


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
    return [UniversitySummary(id=school.id, name=school.name) for school in load_universities()]


@app.post(
    "/api/scan",
    response_model=ScanResponse,
    tags=["TrustGate"],
    responses={404: {"description": "Mock fixtures are disabled unless explicitly enabled."}},
)
def api_scan(
    payload: ScanRequest,
    mock: MockScenario | None = Query(default=None, description="Synthetic UI fixture when TRUSTGATE_ENABLE_MOCKS=1."),
):
    started_at = perf_counter()
    if mock is not None:
        if os.getenv("TRUSTGATE_ENABLE_MOCKS") != "1":
            raise HTTPException(status_code=404, detail="Mock scan fixtures are disabled")
        fixtures = json.loads(MOCK_RESPONSES.read_text(encoding="utf-8"))
        return fixtures[mock]

    hostname = urlsplit(payload.url).hostname if payload.url else None
    try:
        hostname = hostname.rstrip(".").encode("idna").decode("ascii") if hostname else None
    except UnicodeError:
        hostname = None
    if harness_enabled("HARNESS_ENABLED"):
        return scan_with_harness(payload, hostname)

    if payload.qr_raw_payload is not None:
        qr = classify_qr(payload.qr_raw_payload)
    elif payload.qr_scan_status == "UNSUPPORTED":
        qr = qr_result("UNSUPPORTED", "UNSUPPORTED", "UNSUPPORTED_FORMAT")
    elif payload.qr_scan_status:
        reason = "SELECT_ONE_QR" if payload.qr_scan_status == "MULTIPLE" else "NO_READABLE_QR"
        qr = qr_result("UNREADABLE", reason=reason)
    else:
        qr = decode_qr(payload.qr_image_bytes)
    if qr["status"] == "INVALID_IMAGE":
        raise HTTPException(status_code=422, detail="QR image could not be processed")
    schools = load_universities()
    extraction = extract_payment_context(payload.page_text, schools)
    result = verify_payment(
        {"url": payload.url, "hostname": hostname}, extraction.context, payload.qr_image_bytes,
        same_payment_request=qr["status"] == "DECODED" and extraction.same_payment_request,
        allow_identifier_pairing=qr["status"] == "DECODED" and extraction.allow_identifier_pairing,
        allow_dynamic=os.getenv("TRUSTGATE_ENABLE_DYNAMIC_QR") == "1",
        decoded_qr=qr,
        read_official_guidance=True,
        nonpositive_amount=extraction.nonpositive_amount,
    )
    page_status = next(check["status"] for check in result["checks"] if check["code"] == "PAGE_DOMAIN")
    return public_scan_response(ScanResponse.model_validate({
        **result,
        "domain": DomainResult(url=payload.url, hostname=hostname, status="MATCH" if page_status == "PASS" else page_status),
        "extraction_source": extraction.source,
        "processing_time_ms": round((perf_counter() - started_at) * 1000),
    }))


@app.post("/api/journey/clear", tags=["TrustGate"])
def clear_payment_journey(payload: JourneyCapability):
    journeys.clear(payload.token)
    return {"cleared": True}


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


@app.post("/api/ingest", response_model=IngestJobResponse, include_in_schema=False)
def api_ingest_json(payload: IngestBatchRequest, db: Session = Depends(get_db)):
    return ingest_records(db, payload.records, source_name=payload.source_name)


@app.post("/api/ingest/csv", response_model=IngestJobResponse, include_in_schema=False)
async def api_ingest_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = await file.read()
    rows = parse_csv_bytes(content)
    return ingest_records(db, rows, source_name=file.filename or "uploaded.csv")


@app.post("/api/ingest/demo", response_model=IngestJobResponse, include_in_schema=False)
def api_ingest_demo(db: Session = Depends(get_db)):
    if not DEMO_CSV.exists():
        raise HTTPException(status_code=404, detail="Không tìm thấy data/sample_seed.csv")
    rows = parse_csv_bytes(DEMO_CSV.read_bytes())
    return ingest_records(db, rows, source_name="sample_seed.csv")


@app.get("/api/dashboard/summary", response_model=DashboardSummaryResponse, include_in_schema=False)
def api_dashboard_summary(db: Session = Depends(get_db)):
    return build_dashboard_summary(db)


@app.get("/api/items", response_model=list[RecordItemResponse], include_in_schema=False)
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


@app.get("/api/items/{item_id}", response_model=RecordItemResponse, include_in_schema=False)
def api_get_item(item_id: int, db: Session = Depends(get_db)):
    item = db.get(RecordItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi")
    return serialize_item(item)


@app.get("/api/jobs", include_in_schema=False)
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


@app.get("/api/audit", include_in_schema=False)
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


# Local demo pages. Open them through *.localhost hosts so the page URL matches
# the synthetic registry, e.g. http://school.localhost:8000/demo/valid.html.
if DEMO_PAGES_DIR.exists():
    app.mount("/demo/assets", StaticFiles(directory=str(DEMO_ASSETS_DIR)), name="demo-assets")
    app.mount("/demo", StaticFiles(directory=str(DEMO_PAGES_DIR), html=True), name="demo")

# Serve Frontend directly so 1-click run.bat opens http://localhost:8000 with zero CORS issues
if FRONTEND_DIR.exists():
    @app.get("/static/official-payment.js", include_in_schema=False)
    def serve_official_payment_renderer():
        return FileResponse(ROOT_DIR / "extension" / "official-payment.js", media_type="text/javascript")

    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/")
    def serve_index():
        return FileResponse(FRONTEND_DIR / "index.html")
