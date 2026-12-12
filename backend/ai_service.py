"""
AI Enrichment Service with:
1. Free Gemini Developer API support (key from https://aistudio.google.com/apikey)
2. Strict JSON output grounded in input metrics (no hallucinated numbers)
3. Automatic Offline Rule-Based Fallback (timeout=10s) so demos NEVER crash!
"""

from __future__ import annotations

import json
import os
import re
from typing import Any
import httpx

from backend.llm_provider import DEFAULT_MODEL, GEMINI_URL


def fallback_rule_based(record: dict[str, Any], risk_score: float, risk_level: str, rule_reasons: list[str]) -> dict[str, Any]:
    """Deterministic, zero-latency fallback when no API key or Wi-Fi drops."""
    reasons_text = "; ".join(rule_reasons) if rule_reasons else "Các chỉ số nằm trong ngưỡng ổn định"
    if risk_level == "HIGH":
        rec = "Cần can thiệp ưu tiên ngay trong 24–48 giờ và kiểm tra trực tiếp dữ liệu gốc."
    elif risk_level == "MEDIUM":
        rec = "Đưa vào danh sách theo dõi sát ở kỳ cập nhật tiếp theo và cảnh báo sớm."
    else:
        rec = "Duy trì quy trình hiện tại, tiếp tục giám sát tự động qua pipeline."

    return {
        "summary": f"[{risk_level} · Điểm {risk_score:.1f}/100] {record.get('title', 'Bản ghi')}: {reasons_text}.",
        "recommendation": rec,
        "confidence": 0.90 if rule_reasons else 0.85,
        "source": "fallback",
    }


def enrich_with_ai(record: dict[str, Any], risk_score: float, risk_level: str, rule_reasons: list[str]) -> dict[str, Any]:
    """Call Gemini API if GEMINI_API_KEY is present; otherwise gracefully fall back."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_MODEL

    if not api_key or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", model):
        return fallback_rule_based(record, risk_score, risk_level, rule_reasons)

    # The starter dashboard needs only its bounded risk result for enrichment.
    metrics = {"risk_score": float(risk_score), "risk_level": risk_level} if risk_level in {"LOW", "MEDIUM", "HIGH"} else {}
    prompt = (
        "Bạn là trợ lý phân tích dữ liệu. Dựa DUY NHẤT vào dữ liệu JSON dưới đây "
        "(KHÔNG bịa thêm số liệu ngoài đầu vào), hãy trả về JSON hợp lệ với đúng 3 khóa: "
        '"summary" (1 câu tiếng Việt ngắn gọn), "recommendation" (1 câu hành động cụ thể), '
        '"confidence" (số thực 0.0-1.0).\n'
        f"Dữ liệu: {json.dumps(metrics, ensure_ascii=False)}"
    )

    url = f"{GEMINI_URL}/{model}:generateContent"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }

    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(url, headers={"x-goog-api-key": api_key}, json=payload)
            resp.raise_for_status()
            data = resp.json()
        raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(raw_text)
        summary = str(parsed.get("summary", "")).strip()
        recommendation = str(parsed.get("recommendation", "")).strip()
        if not summary or not recommendation:
            raise ValueError("Incomplete JSON from Gemini")
        return {
            "summary": summary,
            "recommendation": recommendation,
            "confidence": float(parsed.get("confidence", 0.85)),
            "source": "gemini",
        }
    except Exception:
        return fallback_rule_based(record, risk_score, risk_level, rule_reasons)
