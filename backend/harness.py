"""Bounded scan orchestration. Only deterministic verification assigns a verdict."""

import os
import re
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from threading import BoundedSemaphore, Event
from time import perf_counter, sleep
from typing import Callable, TypeVar
from uuid import uuid4

from fastapi import HTTPException
from pydantic import ValidationError

from backend import ai_extractor, verification
from backend.ai_extractor import Extraction, _has_qr_exclusion, extract_payment_context
from backend.harness_journey import journeys
from backend.knowledge_base import University, load_universities
from backend.llm_provider import DEFAULT_MODEL, GeminiError, extract_with_gemini
from backend.obligation_claim import analyze_claim
from backend.obligation_models import ObligationResult
from backend.official_guidance import OfficialGuidance
from backend.official_obligation import verify_obligation
from backend.qr_decoder import classify_qr, decode_qr
from backend.scan_privacy import public_scan_response
from backend.schemas import AIAnalysisResult, DomainResult, HarnessResult, JourneyResult, PaymentContext, QRResult, ScanRequest, ScanResponse, ToolEvent
from backend.verifier import WARNINGS, check_location
from backend.vietqr_parser import qr_result

T = TypeVar("T")
_workers = ThreadPoolExecutor(max_workers=8, thread_name_prefix="trustgate-harness")
_slots = BoundedSemaphore(8)


def enabled(name: str, default: str = "1") -> bool:
    return os.getenv(name, default).lower() in {"1", "true"}


def limit(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        return max(minimum, min(maximum, int(os.getenv(name, default))))
    except ValueError:
        return default


class Tool(Enum):
    REGISTRY = ("lookup_university_registry", 1, "Đã đọc danh mục đối chứng của các trường.", "data_mode", "universities")
    CLASSIFY_QR = ("classify_qr", 1, "Đã kiểm tra dữ liệu QR do trình duyệt cung cấp.", "candidate payload", "QRResult")
    DECODE_QR = ("decode_qr_image", 5, "Đã chạy bộ đọc mã trên ảnh được cung cấp.", "validated image", "QRResult")
    EXTRACT = ("extract_payment_information", 1, "Đã tìm thông tin thanh toán trong nội dung trang.", "page text and universities", "Extraction")
    GEMINI = ("analyze_payment_context", 8, "Đã đối chiếu ngữ cảnh được Gemini trích xuất.", "redacted context", "grounded claims")
    BIND = ("match_payment_context", 1, "Đã kiểm tra mã QR thuộc khoản thanh toán nào.", "QRResult and Extraction", "binding")
    GUIDANCE = ("read_official_guidance", 5, "Đã đối chiếu tài liệu học phí trong danh mục.", "University", "OfficialGuidance")
    OBLIGATION = ("verify_official_payment_obligation", 18, "Đã đối chiếu yêu cầu đóng tiền với nguồn công khai.",
                  "PaymentClaim", "ObligationResult")
    VERIFY = ("verify_action_consistency", 2, "Đã đối chiếu đích nhận tiền và bằng chứng thanh toán.", "scan state", "verification checks")
    JOURNEY = ("compare_payment_journey", 1, "Đã kiểm tra thông tin từ các bước thanh toán đã quét.", "JourneyRequest and scan evidence", "JourneyResult")

    def __init__(self, tool_name, timeout, description, input_schema, output_schema):
        self.tool_name = tool_name
        self.timeout = timeout
        self.description = description
        self.input_schema = input_schema
        self.output_schema = output_schema


@dataclass
class ScanState:
    request: ScanRequest
    mode: str
    started: float = field(default_factory=perf_counter)
    scan_id: str = field(default_factory=lambda: uuid4().hex)
    events: list[ToolEvent] = field(default_factory=list)
    schools: tuple[University, ...] = ()
    qr: dict = field(default_factory=lambda: qr_result("NOT_PROVIDED"))
    extraction: Extraction = field(default_factory=lambda: Extraction(PaymentContext(), None))
    guidance: OfficialGuidance | None = None
    obligation: ObligationResult | None = None
    binding: str = "UNBOUND"
    llm_calls: int = 0
    limited: bool = False
    limit_reason: str | None = None
    ai_reason: str = "NO_PAGE_TEXT"
    max_steps: int = field(default_factory=lambda: limit("HARNESS_MAX_STEPS", 12, 1, 20))
    timeout: int = field(default_factory=lambda: limit("HARNESS_TIMEOUT_SECONDS", 20, 1, 24))

    def remaining(self) -> float:
        return self.timeout - (perf_counter() - self.started)

    def run(self, tool: Tool, reason: str, operation: Callable[[], T], *, attempt: int = 1) -> T | None:
        if len(self.events) >= self.max_steps or self.remaining() <= 0:
            self.limited = True
            self.limit_reason = "STEP_BUDGET_EXHAUSTED" if len(self.events) >= self.max_steps else "SCAN_TIMEOUT"
            return None
        started_at = datetime.now(timezone.utc)
        started = perf_counter()
        error = None
        status = "SUCCESS"
        retryable = False
        result = None
        try:
            if not _slots.acquire(blocking=False):
                status, error = "SKIPPED", "WORKER_CAPACITY"
                self.limited = True
            else:
                try:
                    future = _workers.submit(operation)
                except RuntimeError:
                    _slots.release()
                    raise
                future.add_done_callback(lambda _: _slots.release())
                try:
                    result = future.result(timeout=max(0, min(tool.timeout, self.remaining())))
                except TimeoutError:
                    future.cancel()
                    status, error = "TIMEOUT", "TOOL_TIMEOUT"
                    self.limited = True
        except GeminiError as exc:
            status, error = "FAILED", exc.code
            retryable = exc.retryable
            if not exc.retryable:
                self.limited = self.limited or exc.code != "GEMINI_NOT_CONFIGURED"
        except (ValueError, OSError, RuntimeError, ValidationError):
            status, error = "FAILED", "TOOL_UNAVAILABLE"
            self.limited = True
        self.events.append(ToolEvent(
            event_id=uuid4().hex, scan_id=self.scan_id, tool_name=tool.tool_name, execution_status=status,
            started_at=started_at, finished_at=datetime.now(timezone.utc),
            duration_ms=round((perf_counter() - started) * 1000), attempt_number=attempt,
            selection_reason=reason, result_summary=tool.description if status == "SUCCESS" else
            "Không hoàn tất bước kiểm tra trong lượt này.", error_code=error,
            fallback_used=attempt > 1,
            retryable=retryable,
        ))
        return result


def select_qr(state: ScanState) -> dict:
    request = state.request
    if request.qr_candidates:
        parsed = {candidate.payload: classify_qr(candidate.payload) for candidate in request.qr_candidates}
        grouped: dict[str, list[bool]] = {}
        for candidate in request.qr_candidates:
            grouped.setdefault(candidate.payload, []).append(
                _has_qr_exclusion(candidate.nearby_text or "", include_ambiguity=False)
            )
        remaining = [decoded for raw, decoded in parsed.items() if not all(grouped[raw])]
        if len(remaining) == 1:
            return remaining[0]
        return qr_result("UNREADABLE", reason="SELECT_ONE_QR" if remaining else "EXPLICITLY_UNRELATED")
    if request.qr_raw_payload is not None:
        return classify_qr(request.qr_raw_payload)
    if request.qr_scan_status == "UNSUPPORTED":
        return qr_result("UNSUPPORTED", "UNSUPPORTED", "UNSUPPORTED_FORMAT")
    if request.qr_scan_status == "MULTIPLE":
        return qr_result("UNREADABLE", reason="SELECT_ONE_QR")
    if request.qr_scan_status == "UNREADABLE":
        return qr_result("UNREADABLE", reason="NO_READABLE_QR")
    return qr_result("NOT_PROVIDED", reason=request.browser_qr_status)


def resolve_extraction(state: ScanState) -> Extraction:
    page = state.request.page_text
    local = state.run(Tool.EXTRACT, "Có nội dung trang cần trích xuất.",
                      lambda: extract_payment_context(page, list(state.schools), use_model=False)) or state.extraction
    context = local.context
    if context.university_id and context.action and context.method and (
            local.same_payment_request or context.account or context.payment_flow):
        state.ai_reason = "LOCAL_CONTEXT_SUFFICIENT"
        return local

    configured = bool(os.getenv("GEMINI_API_KEY", "").strip())
    if not configured and ai_extractor.extract_with_gemini is extract_with_gemini:
        state.ai_reason = "GEMINI_NOT_CONFIGURED"
        return local
    max_calls = min(limit("HARNESS_MAX_LLM_CALLS", 2, 0, 3),
                    1 + limit("HARNESS_MAX_RETRIES", 1, 0, 2))
    state.ai_reason = "LLM_CALLS_DISABLED" if max_calls == 0 else "NO_MODEL_CONTEXT"
    for attempt in range(1, max_calls + 1):
        if state.remaining() < 0.5 or len(state.events) >= state.max_steps - 2:
            state.ai_reason = "INSUFFICIENT_SCAN_BUDGET"
            break
        if attempt > 1:
            sleep(0.15 * (attempt - 1))
        called = Event()
        request_timeout = min(Tool.GEMINI.timeout, state.remaining())

        def provider(text, attempted=called, timeout=request_timeout):
            attempted.set()
            if configured:
                return extract_with_gemini(text, report_errors=True, timeout_seconds=timeout)
            return ai_extractor.extract_with_gemini(text)

        before = len(state.events)
        result = state.run(Tool.GEMINI, "Còn thiếu thông tin ngữ nghĩa sau bước trích xuất cục bộ.",
                           lambda invoke=provider: extract_payment_context(page, list(state.schools), provider=invoke),
                           attempt=attempt)
        if len(state.events) == before or state.events[-1].execution_status == "SKIPPED":
            break
        state.llm_calls += int(called.is_set())
        if result:
            if result.source == "llm":
                state.ai_reason = "GROUNDED_MODEL_CONTEXT"
                return result
            state.ai_reason = "NO_GROUNDED_MODEL_CLAIMS" if called.is_set() else "NO_MODEL_CONTEXT"
            state.events[-1].result_summary = "Dùng dữ liệu cục bộ vì Gemini không bổ sung được bằng chứng."
            state.events[-1].fallback_used = True
            return local
        event = state.events[-1]
        state.ai_reason = event.error_code or "MODEL_UNAVAILABLE"
        event.fallback_used = True
        if not event.retryable:
            break
    return local


def ai_analysis(state: ScanState) -> AIAnalysisResult:
    configured = bool(os.getenv("GEMINI_API_KEY", "").strip())
    model = os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_MODEL
    model = model if re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", model) else None
    status = "NOT_CONFIGURED" if not configured else "SKIPPED"
    if state.llm_calls:
        status = "USED" if state.extraction.source == "llm" else "FALLBACK"
    return AIAnalysisResult(status=status, model=model if configured else None, calls=state.llm_calls,
                            reason=state.ai_reason, error_codes=list(dict.fromkeys(
                                event.error_code for event in state.events
                                if event.tool_name == Tool.GEMINI.tool_name and event.error_code)))


def qr_binding(state: ScanState) -> str:
    text = state.request.page_text or ""
    if state.qr.get("reason") == "EXPLICITLY_UNRELATED" or (
            state.qr["status"] == "DECODED" and _has_qr_exclusion(text, include_ambiguity=False)):
        return "EXPLICITLY_UNRELATED"
    if state.qr.get("reason") == "SELECT_ONE_QR" or (
            state.qr["status"] == "DECODED" and _has_qr_exclusion(text)):
        return "AMBIGUOUS"
    if state.qr["status"] == "DECODED" and state.extraction.same_payment_request:
        return "BOUND"
    return "UNBOUND"


def scan(payload: ScanRequest, hostname: str | None) -> ScanResponse:
    state = ScanState(payload, os.getenv("TRUSTGATE_DATA_MODE", "official"))
    if payload.qr_image_bytes is not None:
        state.qr = state.run(Tool.DECODE_QR, "Người dùng cung cấp ảnh mã QR.",
                             lambda: decode_qr(payload.qr_image_bytes)) or qr_result("UNREADABLE", reason="NO_READABLE_QR")
    elif payload.qr_raw_payload or payload.qr_candidates or payload.qr_scan_status or payload.browser_qr_status:
        state.qr = state.run(Tool.CLASSIFY_QR, "Trình duyệt trả dữ liệu hoặc trạng thái đọc QR.",
                             lambda: select_qr(state)) or state.qr
    if state.qr["status"] == "INVALID_IMAGE":
        raise HTTPException(status_code=422, detail="QR image could not be processed")

    state.schools = state.run(Tool.REGISTRY, "Tra nguồn đối chứng cho miền và tài khoản.",
                              lambda: tuple(load_universities(mode=state.mode))) or ()
    if payload.page_text:
        state.extraction = resolve_extraction(state)
    context = state.extraction.context
    if state.qr["status"] != "NOT_PROVIDED":
        state.binding = state.run(Tool.BIND, "So sánh dữ liệu QR với yêu cầu thanh toán.",
                                  lambda: qr_binding(state)) or "UNBOUND"

    school = next((item for item in state.schools if item.id == context.university_id), None)
    if not school and not context.university_name:
        matches = [item for item in state.schools if check_location(payload.url, item)[0] == "PASS"]
        school = matches[0] if len(matches) == 1 else None
    if state.mode == "official" and school:
        state.guidance = state.run(Tool.GUIDANCE, "Có trường trong danh mục nguồn chính thức.",
                                   lambda: verification.inspect_official_guidance(school, verification.date.today())) or OfficialGuidance()
        if not state.guidance.quote and state.events and state.events[-1].tool_name == Tool.GUIDANCE.tool_name:
            event = state.events[-1]
            if event.execution_status == "SUCCESS":
                event.result_summary = "Chưa lấy được trích dẫn hướng dẫn có thể xác minh."
                event.error_code = "OFFICIAL_GUIDANCE_UNAVAILABLE"

    if payload.page_text and enabled("OFFICIAL_SOURCE_VERIFICATION_ENABLED", "0"):
        claim = analyze_claim(payload.page_text, context, school.id if school else None,
                              bool(school or context.university_name or re.search(
                                  r"\b(?:đại học|nhà trường|sinh viên|học phí)\b", payload.page_text, re.I)))
        if claim.payment_requested:
            bounded_time = max(0, state.remaining() - 2)
            before = len(state.events)
            state.obligation = (state.run(Tool.OBLIGATION, "Cần xác minh nghĩa vụ đóng tiền.",
                                          lambda: verify_obligation(claim, payload.url, state.mode, bounded_time))
                                if bounded_time >= 0.5 and before < state.max_steps - 1 else None)
            if state.obligation is None:
                state.obligation = ObligationResult(
                    status="OFFICIAL_SOURCE_UNAVAILABLE", claim=claim, claimed_amount=claim.amount,
                    search_limit_reached=True, limitations=["SEARCH_BUDGET_REACHED"],
                    message="Lượt kiểm tra đã hết thời gian tra cứu thông báo.",
                )
            if len(state.events) > before:
                state.events[-1].result_summary = state.obligation.message
                state.events[-1].evidence_ids = [c.citation_id for c in state.obligation.official_citations]

    def verify():
        return verification.verify_payment(
            {"url": payload.url, "hostname": hostname}, context, None, data_mode=state.mode,
            same_payment_request=state.binding == "BOUND",
            allow_identifier_pairing=state.binding == "UNBOUND" and state.extraction.allow_identifier_pairing,
            allow_dynamic=enabled("TRUSTGATE_ENABLE_DYNAMIC_QR", "0"), decoded_qr=state.qr,
            nonpositive_amount=state.extraction.nonpositive_amount, registry=state.schools,
            verify_text_destination=True, official_guidance=state.guidance, obligation=state.obligation,
        )

    result = state.run(Tool.VERIFY, "Đối chiếu các bằng chứng đã thu thập.", verify)
    if result is None:
        status, recommendation = WARNINGS["YELLOW"]
        result = dict(status="YELLOW", data_mode="demo" if state.mode == "demo" else "official",
                      summary=status, recommendation=recommendation, extracted=context, qr=state.qr,
                      checks=[], evidence=[])
    elif state.events:
        state.events[-1].evidence_ids = [item["id"] for item in result["evidence"]]
    checks = result["checks"]
    page_status = next((check["status"] for check in checks if check["code"] == "PAGE_DOMAIN"), "UNKNOWN")
    if any(check["code"] == "PAYMENT_CONTEXT" and check["status"] == "PASS" for check in checks):
        state.binding = "BOUND"

    journey = None
    if payload.journey and enabled("PAYMENT_JOURNEY_ENABLED"):
        journey = state.run(Tool.JOURNEY, "Lượt quét có phiên thanh toán được người dùng theo dõi.",
                            lambda: journeys.compare(payload.journey, payload.url, context,
                                                     QRResult.model_validate(result["qr"]),
                                                     trusted_origin=page_status == "PASS" and context.university_id is not None,
                                                     bound=state.binding == "BOUND",
                                                     ttl=limit("PAYMENT_JOURNEY_TTL_SECONDS", 900, 1, 3600))) or JourneyResult()
        if journey.mismatches:
            summary, recommendation = WARNINGS["RED"]
            message = "Thông tin thanh toán thay đổi so với bước học phí đã quan sát."
            evidence_id = "JOURNEY_01"
            result["evidence"].append(dict(id=evidence_id, source="PAYMENT_JOURNEY",
                                           field="payment_journey", value=journey.mismatches,
                                           scope="tuition_journey", synthetic=state.mode == "demo"))
            checks.append(dict(code="PAYMENT_JOURNEY_MISMATCH", status="MISMATCH",
                               message=message, evidence_ids=[evidence_id]))
            if state.events and state.events[-1].tool_name == Tool.JOURNEY.tool_name:
                state.events[-1].evidence_ids = [evidence_id]
            result.update(status="RED", summary=f"{summary}. {message}", recommendation=recommendation)
    missing = [check["code"] for check in checks if check["status"] == "UNKNOWN"]
    conflicts = [check["code"] for check in checks if check["status"] == "MISMATCH"]
    reasons = list(dict.fromkeys([*conflicts, *missing, *([state.binding] if state.binding != "BOUND" else []),
                                  *(event.error_code for event in state.events if event.error_code),
                                  *([state.limit_reason] if state.limit_reason else [])]))
    if state.limited and result["status"] == "GREEN":
        result["status"] = "YELLOW"
        result["summary"], result["recommendation"] = WARNINGS["YELLOW"]
    elapsed = round((perf_counter() - state.started) * 1000)
    return public_scan_response(ScanResponse.model_validate({
        **result, "domain": DomainResult(url=payload.url, hostname=hostname,
                                         status="MATCH" if page_status == "PASS" else page_status),
        "extraction_source": state.extraction.source, "processing_time_ms": elapsed,
        "scan_id": state.scan_id, "verification_status": "LIMITED" if state.limited else "COMPLETED",
        "reason_codes": reasons, "missing_evidence": missing, "conflicting_evidence": conflicts, "journey": journey,
        "obligation_verification": state.obligation,
        "harness": HarnessResult(execution_trace=state.events if enabled("EXECUTION_TRACE_ENABLED") else [],
                                 tools_executed=list(dict.fromkeys(event.tool_name for event in state.events
                                                                  if event.execution_status != "SKIPPED")),
                                 recovery_attempts=[event.error_code or event.tool_name for event in state.events if event.fallback_used],
                                 duration_ms=elapsed, llm_calls=state.llm_calls, qr_binding=state.binding,
                                 ai_analysis=ai_analysis(state),
                                 browser_qr_status=payload.browser_qr_status,
                                 beneficiary_name_from_qr=bool(result["qr"].get("beneficiary")),
                                 beneficiary_name_from_page=bool(context.recipient)),
    }))
