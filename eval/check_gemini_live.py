"""Verify live Gemini API connectivity, model compatibility, and semantic extraction."""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi.testclient import TestClient

from backend.llm_provider import DEFAULT_MODEL, GEMINI_URL, OUTPUT_SCHEMA, SYSTEM_PROMPT, TIMEOUT
from backend.main import app

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE_MODELS = ("gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-2.0-flash")
SAMPLE_TEXT = (
    "Trường Đại học Demo thông báo thu lệ phí nhập học 12.500.000 VND. "
    "Sinh viên chuyển thẳng vào tài khoản mở tại Vietcombank mà không qua cổng sinh viên, "
    "số tài khoản 000DEMOA, quét mã QR thanh toán bên dưới."
)


def _probe_model(api_key: str, model: str) -> tuple[bool, int | None, str]:
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": "Trường Đại học Demo thu lệ phí nhập học qua VietQR."}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseJsonSchema": OUTPUT_SCHEMA,
            "maxOutputTokens": 512,
        },
    }
    try:
        response = httpx.post(
            f"{GEMINI_URL}/{model}:generateContent",
            headers={"x-goog-api-key": api_key},
            json=body,
            timeout=TIMEOUT,
        )
        if response.status_code == 200:
            candidate = response.json()["candidates"][0]
            if candidate.get("finishReason") == "STOP":
                parts = candidate["content"]["parts"]
                json.loads("".join(part.get("text", "") for part in parts if not part.get("thought")))
                return True, 200, "OK"
            return False, 200, f"finishReason={candidate.get('finishReason')}"
        return False, response.status_code, response.text[:160].replace("\n", " ")
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
        return False, None, f"{type(exc).__name__}: {exc}"


def main() -> int:
    load_dotenv(ROOT / "backend" / ".env")
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("[CHƯA CÓ KEY] GEMINI_API_KEY trong backend/.env đang trống.")
        print("Các bước bật AI thật:")
        print("  1. Tạo API key miễn phí tại: https://aistudio.google.com/apikey")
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

    os.environ["GEMINI_MODEL"] = active_model
    os.environ["TRUSTGATE_DATA_MODE"] = "demo"
    qr_bytes = (ROOT / "demo" / "assets" / "account-a.png").read_bytes()
    client = TestClient(app)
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
        print(f"[LỖI] /api/scan trả HTTP {response.status_code}: {response.text}")
        return 1

    body = response.json()
    extracted = body.get("extracted") or {}
    checks = {check["code"]: check["status"] for check in body.get("checks", [])}
    print(f"model={active_model}")
    print(f"status={body.get('status')}")
    print(f"extraction_source={body.get('extraction_source')}")
    print(f"extracted.bank={extracted.get('bank')}")
    print(f"extracted.payment_flow={extracted.get('payment_flow')}")
    print(f"processing_time_ms={body.get('processing_time_ms')}")

    if body.get("extraction_source") != "llm":
        print("[LỖI] Hệ thống vẫn rơi về fallback thay vì dùng 'llm'.")
        return 1
    if body.get("status") != "RED" or checks.get("QR_BANK_MISMATCH") != "MISMATCH":
        print(f"[LỖI] Kết luận chưa đạt kỳ vọng RED/QR_BANK_MISMATCH: {checks}")
        return 1

    print("[PASS] Gemini live hoạt động và trích xuất ngữ cảnh thành công.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
