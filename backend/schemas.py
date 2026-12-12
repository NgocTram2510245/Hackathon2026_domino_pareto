"""Pydantic v2 contracts for TrustGate and the starter endpoints."""

from __future__ import annotations

from base64 import b64decode
from binascii import Error as Base64Error
from datetime import datetime
from io import BytesIO
from typing import Any, Literal
from urllib.parse import urlsplit

from PIL import Image
from pydantic import BaseModel, Field, JsonValue, PrivateAttr, field_validator, model_validator

from backend.obligation_models import ObligationResult


MAX_QR_BYTES = 3 * 1024 * 1024
MAX_QR_PIXELS = 8_000_000
MAX_QR_SIDE = 8192
MAX_QR_BASE64_LENGTH = 4 * ((MAX_QR_BYTES + 2) // 3) + len("data:image/jpeg;base64,")
QR_DATA_URIS = {"data:image/png;base64": "PNG", "data:image/jpeg;base64": "JPEG"}

ScanStatus = Literal["RED", "YELLOW", "GREEN"]
PaymentMethod = Literal["VIETQR", "BANK_TRANSFER", "PAYMENT_URL"]
JourneyStep = Literal["LOGIN_PAGE", "STUDENT_INFORMATION_PAGE", "TUITION_INFORMATION_PAGE",
                      "PAYMENT_METHOD_SELECTION", "PAYMENT_GATEWAY_PAGE", "QR_PAYMENT_PAGE"]
BrowserQRStatus = Literal["QR_NOT_FOUND", "QR_DECODE_FAILED", "QR_DECODE_SUCCESS",
                          "QR_RECOVERY_SUCCESS", "QR_RECOVERY_FAILED", "QR_CAPTURE_UNAVAILABLE",
                          "QR_UNSUPPORTED_FORMAT", "QR_MULTIPLE"]


class QRCandidate(BaseModel):
    payload: str = Field(min_length=1, max_length=7089)
    nearby_text: str | None = Field(default=None, max_length=400)


class JourneyCapability(BaseModel):
    token: str = Field(pattern=r"^[a-f0-9]{64}$")


class JourneyRequest(JourneyCapability):
    step: JourneyStep


class ScanRequest(BaseModel):
    source: Literal["web", "extension"]
    url: str | None = Field(default=None, max_length=2048)
    page_text: str | None = Field(default=None, max_length=10_000)
    qr_image_base64: str | None = Field(
        default=None,
        max_length=MAX_QR_BASE64_LENGTH,
        description="Raw base64 or a PNG/JPEG data URI. Maximum 3 MiB and 8 million pixels.",
    )
    qr_raw_payload: str | None = Field(
        default=None, min_length=1, max_length=7089,
        description="Exact text decoded by the client from one QR symbol.",
    )
    qr_scan_status: Literal["MULTIPLE", "UNREADABLE", "UNSUPPORTED"] | None = None
    qr_candidates: list[QRCandidate] = Field(default_factory=list, max_length=5)
    browser_qr_status: BrowserQRStatus | None = None
    journey: JourneyRequest | None = None
    _qr_image_bytes: bytes | None = PrivateAttr(default=None)

    @field_validator("url", "page_text", "qr_image_base64", mode="before")
    @classmethod
    def blank_as_none(cls, value: Any) -> Any:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        try:
            parsed = urlsplit(value)
            # Accessing port also checks malformed and out-of-range ports.
            port = parsed.port
        except ValueError:
            raise ValueError("URL must be an absolute HTTP(S) URL") from None
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or port == 0
            or "\\" in value
            or any(char.isspace() or ord(char) < 32 for char in value)
        ):
            raise ValueError("URL must be an absolute HTTP(S) URL without credentials")
        return value

    @staticmethod
    def decode_qr_image(value: str) -> bytes:
        value = value.strip()
        encoded = value
        declared_format = None
        if value.startswith("data:"):
            metadata, _, encoded = value.partition(",")
            declared_format = QR_DATA_URIS.get(metadata)
            if not declared_format:
                raise ValueError("QR data URI must contain a base64 PNG or JPEG")
        try:
            image_bytes = b64decode(encoded, validate=True)
        except (Base64Error, ValueError):
            raise ValueError("QR image must contain valid base64") from None
        if not image_bytes or len(image_bytes) > MAX_QR_BYTES:
            raise ValueError("QR image must contain data and be at most 3 MiB")

        try:
            with Image.open(BytesIO(image_bytes), formats=("PNG", "JPEG")) as image:
                if declared_format is not None and image.format != declared_format:
                    raise ValueError("QR image format must match its data URI")
                if image.width * image.height > MAX_QR_PIXELS or max(image.size) > MAX_QR_SIDE:
                    raise ValueError("QR image must be at most 8 million pixels and 8192 pixels per side")
                image.load()
        except Image.DecompressionBombError:
            raise ValueError("QR image must be at most 8 million pixels") from None
        except (OSError, SyntaxError):
            raise ValueError("QR image must be a valid PNG or JPEG") from None
        return image_bytes

    @model_validator(mode="after")
    def require_scan_input(self) -> ScanRequest:
        if not any((self.url, self.page_text, self.qr_image_base64, self.qr_raw_payload, self.qr_scan_status,
                    self.qr_candidates, self.browser_qr_status)):
            # Preserve the legacy validation response for callers with an empty request.
            raise ValueError("Provide at least one of url, page_text or qr_image_base64")
        if sum(value is not None for value in (self.qr_image_base64, self.qr_raw_payload, self.qr_scan_status)) > 1:
            raise ValueError("Provide only one of qr_image_base64, qr_raw_payload or qr_scan_status")
        if self.qr_candidates and (self.qr_image_base64 or self.qr_raw_payload or self.qr_scan_status != "MULTIPLE"):
            raise ValueError("QR candidates require a MULTIPLE scan status and no other QR input")
        if self.qr_candidates and len({candidate.payload for candidate in self.qr_candidates}) < 2:
            raise ValueError("MULTIPLE candidate details require at least two distinct payloads")
        if self.qr_image_base64 is not None:
            self._qr_image_bytes = self.decode_qr_image(self.qr_image_base64)
        return self

    @property
    def qr_image_bytes(self) -> bytes | None:
        return self._qr_image_bytes


class DomainResult(BaseModel):
    url: str | None = Field(default=None, description="Original page URL, including the partner path if present.")
    hostname: str | None = None
    status: Literal["MATCH", "MISMATCH", "UNKNOWN"]


class PaymentContext(BaseModel):
    university_id: str | None = None
    university_name: str | None = None
    action: Literal["PAY_TUITION"] | None = None
    purpose: Literal["TUITION"] | None = None
    amount: int | None = Field(default=None, ge=0)
    method: PaymentMethod | None = None
    recipient: str | None = None
    account: str | None = None
    bank: str | None = None
    bank_bin: str | None = None
    student_id: str | None = Field(default=None, max_length=40)
    invoice_reference: str | None = Field(default=None, max_length=40)
    payment_reference: str | None = Field(default=None, max_length=40)
    description: str | None = Field(default=None, max_length=120)
    payment_flow: Literal["DIRECT_OUTSIDE_PORTAL"] | None = None
    evidence_quotes: dict[str, str] = Field(default_factory=dict)

    @field_validator("method", mode="before")
    @classmethod
    def normalize_method_alias(cls, value: Any) -> Any:
        return "PAYMENT_URL" if value == "URL" else value


class QRResult(BaseModel):
    status: Literal["DECODED", "UNREADABLE", "INVALID_IMAGE", "UNSUPPORTED", "NOT_PROVIDED"]
    type: Literal["VIETQR", "URL", "TEXT", "UNSUPPORTED"] | None = None
    account: str | None = None
    bank_bin: str | None = None
    amount: int | None = Field(default=None, ge=0)
    crc_valid: bool | None = None
    initiation_method: Literal["11", "12"] | None = None
    student_id: str | None = None
    invoice_reference: str | None = None
    payment_reference: str | None = None
    description: str | None = None
    url: str | None = None
    reason: str | None = None
    beneficiary: str | None = Field(default=None, max_length=25)


class VerificationCheck(BaseModel):
    code: str
    status: Literal["PASS", "MISMATCH", "UNKNOWN"]
    expected: JsonValue = None
    actual: JsonValue = None
    message: str
    evidence_ids: list[str] = Field(default_factory=list)


class EvidenceRecord(BaseModel):
    id: str
    source: Literal["WEBSITE_TEXT", "PAGE_URL", "QR_DECODER", "KNOWLEDGE_BASE",
                    "BANK_DIRECTORY", "OFFICIAL_DOCUMENT", "PAYMENT_JOURNEY"]
    field: str
    value: JsonValue
    quote: str | None = None
    source_url: str | None = None
    verified_at: str | None = None
    retrieved_at: str | None = None
    valid_until: str | None = None
    scope: str | None = None
    synthetic: bool = False
    registry_id: str | None = None
    note: str | None = None
    crc_valid: bool | None = None


class ToolEvent(BaseModel):
    event_id: str
    scan_id: str
    tool_name: str
    execution_status: Literal["SUCCESS", "FAILED", "TIMEOUT", "SKIPPED"]
    started_at: datetime
    finished_at: datetime
    duration_ms: int
    attempt_number: int
    selection_reason: str
    result_summary: str
    error_code: str | None = None
    fallback_used: bool = False
    retryable: bool = False
    evidence_ids: list[str] = Field(default_factory=list)


class AIAnalysisResult(BaseModel):
    status: Literal["NOT_CONFIGURED", "SKIPPED", "USED", "FALLBACK"]
    model: str | None = None
    calls: int = Field(default=0, ge=0)
    reason: str
    error_codes: list[str] = Field(default_factory=list)


class HarnessResult(BaseModel):
    enabled: bool = True
    execution_trace: list[ToolEvent]
    tools_executed: list[str]
    recovery_attempts: list[str]
    duration_ms: int
    llm_calls: int
    ai_analysis: AIAnalysisResult | None = None
    qr_binding: Literal["BOUND", "UNBOUND", "AMBIGUOUS", "EXPLICITLY_UNRELATED"]
    browser_qr_status: BrowserQRStatus | None = None
    beneficiary_name_from_qr: bool = False
    beneficiary_name_from_page: bool = False
    beneficiary_name_verified: bool = False


class JourneyResult(BaseModel):
    available: bool = False
    consistency_status: Literal["UNAVAILABLE", "OBSERVED", "MATCH", "MISMATCH"] = "UNAVAILABLE"
    steps: list[JourneyStep] = Field(default_factory=list)
    mismatches: list[str] = Field(default_factory=list)
    checked_fields: list[str] = Field(default_factory=list)


class ScanResponse(BaseModel):
    status: ScanStatus
    university: str | None = None
    summary: str
    extraction_source: Literal["llm", "fallback"] | None = None
    data_mode: Literal["demo", "official"]
    domain: DomainResult
    extracted: PaymentContext
    qr: QRResult
    checks: list[VerificationCheck] = Field(default_factory=list)
    evidence: list[EvidenceRecord] = Field(default_factory=list)
    recommendation: str
    processing_time_ms: int | None = Field(default=None, ge=0)
    scan_id: str | None = None
    verification_status: Literal["COMPLETED", "LIMITED"] | None = None
    reason_codes: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    conflicting_evidence: list[str] = Field(default_factory=list)
    harness: HarnessResult | None = None
    journey: JourneyResult | None = None
    obligation_verification: ObligationResult | None = None


class UniversitySummary(BaseModel):
    id: str
    name: str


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
