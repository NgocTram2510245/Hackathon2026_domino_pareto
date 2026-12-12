"""Measure both API paths against the same synthetic scenarios, with Gemini offline."""

import json
import os
from statistics import median, quantiles
from time import perf_counter
from unittest.mock import patch

import cv2
from fastapi.testclient import TestClient

from backend.main import ROOT_DIR, app
from eval.scan_contract import read_fixture


def raw(filename):
    value, _, _ = cv2.QRCodeDetector().detectAndDecode(cv2.imread(str(ROOT_DIR / "demo/assets" / filename)))
    if not value:
        raise ValueError(f"Fixture not readable: {filename}")
    return value


def cases():
    for name, expected in read_fixture("expected").items():
        yield name, [read_fixture(name)], expected["status"]
    origin = "http://demo-ute.localhost:5173"
    page = {"source": "extension", "url": f"{origin}/qr-payment",
            "page_text": "Trường Demo UTE yêu cầu đóng học phí 12.500.000 VND bằng VietQR. MSSV SV001. Hóa đơn INV-SV001.",
            "qr_raw_payload": raw("dynamic/SV001.png")}
    yield "dynamic-without-beneficiary", [page], "GREEN"
    yield "invalid-crc", [page | {"qr_raw_payload": raw("dynamic/bad-crc.png")}], "YELLOW"
    yield "illustration", [page | {"page_text": page["page_text"] + " QR chỉ dùng minh họa."}], "YELLOW"
    candidates = [{"payload": raw("dynamic/other-account.png"), "nearby_text": "QR chỉ dùng minh họa."},
                  {"payload": page["qr_raw_payload"]}]
    yield "multiple-with-exclusion", [page | {"qr_raw_payload": None, "qr_scan_status": "MULTIPLE",
                                               "qr_candidates": candidates}], "GREEN"
    token = "7" * 64
    earlier = {"source": "extension", "url": f"{origin}/student-payment",
               "page_text": "Trường Demo UTE yêu cầu đóng học phí 14.800.000 VND bằng chuyển khoản. MSSV SV003. Hóa đơn INV-SV003.",
               "journey": {"token": token, "step": "TUITION_INFORMATION_PAGE"}}
    yield "journey-change", [earlier, page | {"journey": {"token": token, "step": "QR_PAYMENT_PAGE"}}], "RED"


def main():
    inputs = list(cases())
    with TestClient(app) as service:
        for flag in ("0", "1"):
            samples, outcomes = [], []
            counts = {"correct": 0, "false_green": 0, "false_red": 0, "yellow": 0}
            model_steps = tool_steps = 0
            with patch.dict(os.environ, {"HARNESS_ENABLED": flag, "TRUSTGATE_DATA_MODE": "demo", "GEMINI_API_KEY": "",
                                         "HARNESS_MAX_STEPS": "12", "PAYMENT_JOURNEY_ENABLED": "1"}):
                for name, sequence, expected in inputs:
                    result = None
                    for _ in range(5):
                        for payload in sequence:
                            start = perf_counter()
                            response = service.post("/api/scan", json=payload)
                            response.raise_for_status()
                            samples.append((perf_counter() - start) * 1000)
                            result = response.json()
                            telemetry = result.get("harness") or {}
                            model_steps += telemetry.get("llm_calls", 0)
                            tool_steps += len(telemetry.get("execution_trace", []))
                    actual = result["status"]
                    counts["correct"] += actual == expected
                    counts["false_green"] += actual == "GREEN" and expected != "GREEN"
                    counts["false_red"] += actual == "RED" and expected != "RED"
                    counts["yellow"] += actual == "YELLOW"
                    outcomes.append([name, expected, actual])
            print(json.dumps({"harness_enabled": bool(int(flag)), "cases": len(inputs), "requests": len(samples),
                              **counts, "median_http_ms": round(median(samples), 2),
                              "p95_http_ms": round(quantiles(samples, n=100)[94], 2),
                              "real_gemini_calls": model_steps, "trace_events": tool_steps, "outcomes": outcomes}))


if __name__ == "__main__":
    main()
