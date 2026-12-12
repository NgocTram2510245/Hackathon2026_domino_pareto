"""Verify live Gemini API connectivity, model compatibility, and semantic extraction."""

from __future__ import annotations

import base64
import argparse
import os
from pathlib import Path
from unittest.mock import patch

from dotenv import load_dotenv
from fastapi.testclient import TestClient

from backend.llm_provider import DEFAULT_MODEL, GeminiError, extract_with_gemini
from backend.main import app

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE_MODELS = ("gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-2.0-flash")
SAMPLE_TEXT = (
    "Trường Đại học Demo thông báo thu lệ phí nhập học 12.500.000 VND. "
    "Sinh viên chuyển thẳng vào tài khoản mở tại Vietcombank mà không qua cổng sinh viên, "
    "số tài khoản 000DEMOA, quét mã QR thanh toán bên dưới."
)


def _probe_model(api_key: str, model: str) -> tuple[bool, int | None, str]:
    """Use the product transport and validation, returning only sanitized error codes."""
    try:
        with patch.dict(os.environ, {"GEMINI_API_KEY": api_key, "GEMINI_MODEL": model}):
            extract_with_gemini("Trường Đại học Demo thu lệ phí nhập học qua VietQR.", report_errors=True)
        return True, 200, "OK"
    except GeminiError as exc:
        return False, exc.status_code, exc.code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pipeline", choices=("harness", "baseline", "both"), default="harness")
    args = parser.parse_args(argv)
    load_dotenv(ROOT / "backend" / ".env")
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("[CHƯA CÓ KEY] GEMINI_API_KEY trong backend/.env đang trống.")
        print("Các bước bật AI thật:")
        print("  1. Tạo API key tại: https://aistudio.google.com/apikey")
        print("  2. Dán vào backend/.env ở dòng: GEMINI_API_KEY=...")
        print("  3. Chạy lại: .\\.venv\\Scripts\\python.exe -m eval.check_gemini_live")
        return 2

    configured_model = os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_MODEL
    active_model = configured_model
    ok, status_code, detail = _probe_model(api_key, configured_model)
    if not ok:
        print(f"[CẢNH BÁO] Model '{configured_model}' không dùng được (status={status_code}: {detail}).")
        if status_code in (400, 404):
            for candidate in CANDIDATE_MODELS:
                if candidate == configured_model:
                    continue
                cand_ok, cand_status, cand_detail = _probe_model(api_key, candidate)
                if cand_ok:
                    active_model = candidate
                    print(f"[GỢI Ý] Tìm thấy model hoạt động: {active_model} — hãy cập nhật GEMINI_MODEL={active_model} trong backend/.env")
                    break
                print(f"  - Thử {candidate}: thất bại (status={cand_status}: {cand_detail})")
            else:
                return 1
        else:
            return 1

    pipelines = ("baseline", "harness") if args.pipeline == "both" else (args.pipeline,)
    for pipeline in pipelines:
        with patch.dict(os.environ, {
            "GEMINI_MODEL": active_model, "TRUSTGATE_DATA_MODE": "demo",
            "HARNESS_ENABLED": "1" if pipeline == "harness" else "0",
            "HARNESS_MAX_LLM_CALLS": "1", "HARNESS_MAX_RETRIES": "0", "HARNESS_MAX_STEPS": "12",
            "HARNESS_TIMEOUT_SECONDS": "20", "EXECUTION_TRACE_ENABLED": "1",
        }):
            if not _scan_pipeline(active_model, pipeline):
                return 1
    print("[PASS] Gemini live hoạt động và trích xuất ngữ cảnh thành công.")
    return 0


def _scan_pipeline(active_model: str, pipeline: str) -> bool:
    qr_bytes = (ROOT / "demo" / "assets" / "account-a.png").read_bytes()
    with TestClient(app) as client:
        response = client.post(
            "/api/scan",
            json={
                "source": "web",
                "url": None,
                "page_text": SAMPLE_TEXT,
                "qr_image_base64": base64.b64encode(qr_bytes).decode(),
            },
        )
    if response.status_code != 200:
        print(f"[LỖI] /api/scan trả HTTP {response.status_code}.")
        return False

    body = response.json()
    extracted = body.get("extracted") or {}
    checks = {check["code"]: check["status"] for check in body.get("checks", [])}
    print(f"pipeline={pipeline}")
    print(f"model={active_model}")
    print(f"status={body.get('status')}")
    print(f"extraction_source={body.get('extraction_source')}")
    print(f"extracted.bank={extracted.get('bank')}")
    print(f"extracted.payment_flow={extracted.get('payment_flow')}")
    print(f"processing_time_ms={body.get('processing_time_ms')}")

    if body.get("extraction_source") != "llm":
        print("[LỖI] Hệ thống vẫn rơi về fallback thay vì dùng 'llm'.")
        return False
    if body.get("status") != "RED" or checks.get("QR_BANK_MISMATCH") != "MISMATCH":
        print(f"[LỖI] Kết luận chưa đạt kỳ vọng RED/QR_BANK_MISMATCH: {checks}")
        return False

    if pipeline == "harness":
        harness = body.get("harness") or {}
        analysis = harness.get("ai_analysis") or {}
        print(f"harness.ai_analysis={analysis.get('status')}")
        print(f"harness.llm_calls={harness.get('llm_calls')}")
        if analysis.get("status") != "USED" or harness.get("llm_calls") != 1:
            print("[LỖI] Trạng thái Gemini trong Harness chưa đồng nhất với kết quả trích xuất.")
            return False
    return True


if __name__ == "__main__":
    raise SystemExit(main())
