"""Regression tests across the HTTP, pairing and external provider boundaries."""

import base64
import json
from datetime import date
from pathlib import Path

import cv2
import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend import ai_extractor, llm_provider, verification, verifier
from backend.ai_service import enrich_with_ai
from backend.main import app
from backend.scan_privacy import REDACTED
from eval.scan_contract import read_fixture

ROOT = Path(__file__).resolve().parents[1]
TEXT = "Vui lòng đóng học phí 12.500.000 VND bằng VietQR."


@pytest.fixture
def client(monkeypatch):
    class DemoDate(date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 12)

    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("TRUSTGATE_DATA_MODE", "demo")
    monkeypatch.setattr(verification, "date", DemoDate)
    monkeypatch.setattr(verifier, "date", DemoDate)
    with TestClient(app) as test_client:
        yield test_client


def dynamic_body(image="SV001", context="SV001"):
    context = json.loads((ROOT / f"demo/dynamic/{context}.json").read_text(encoding="utf-8"))
    raw = (ROOT / f"demo/assets/dynamic/{image}.png").read_bytes()
    return {"source": "web", "url": context["url"], "page_text": context["page_text"],
            "qr_image_base64": base64.b64encode(raw).decode()}


def checks(result):
    return {item["code"]: item["status"] for item in result["checks"]}


@pytest.mark.parametrize(("image", "context", "status", "code", "check_status"), [
    ("SV001", "SV001", "GREEN", "QR_DESTINATION", "PASS"),
    ("SV002", "SV002", "GREEN", "QR_STUDENT_ID", "PASS"),
    ("SV003", "SV003", "GREEN", "QR_AMOUNT_PASS", "PASS"),
    ("other-account", "SV001", "RED", "QR_ACCOUNT_MISMATCH", "MISMATCH"),
    ("other-bank", "SV001", "RED", "QR_BANK_MISMATCH", "MISMATCH"),
    ("other-amount", "SV001", "RED", "QR_AMOUNT_MISMATCH", "MISMATCH"),
    ("other-student", "SV001", "RED", "QR_STUDENT_ID", "MISMATCH"),
    ("unlisted", "SV002", "YELLOW", "QR_DESTINATION", "UNKNOWN"),
    ("bad-crc", "SV001", "YELLOW", "QR_READ", "UNKNOWN"),
    ("unsupported", "SV001", "YELLOW", "QR_READ", "UNKNOWN"),
])
def test_dynamic_contract_through_http(client, image, context, status, code, check_status):
    response = client.post("/api/scan", json=dynamic_body(image, context))
    assert response.status_code == 200
    result = response.json()
    assert (result["status"], checks(result)[code]) == (status, check_status)
    if image == "SV001":
        assert result["qr"]["initiation_method"] == "12"
        assert result["qr"]["student_id"] == result["extracted"]["student_id"] == REDACTED
        assert "SV001" not in response.text
        assert "INV-SV001" not in response.text
    if image == "other-student":
        # The DEV 2 fixture deliberately keeps the invoice while changing its student reference.
        decoded = verification.decode_qr(base64.b64decode(dynamic_body(image, context)["qr_image_base64"]))
        assert decoded["invoice_reference"] == "INV-SV001"
        assert checks(result)["PAYMENT_CONTEXT"] == "PASS"


@pytest.mark.parametrize(("image", "status"), [
    ("SV001", "GREEN"), ("other-student", "RED"), ("other-amount", "RED"), ("bad-crc", "YELLOW"),
])
def test_client_decoded_dynamic_qr_matches_image_contract(client, image, status):
    request = dynamic_body(image)
    raw_image = base64.b64decode(request["qr_image_base64"])
    pixels = cv2.imdecode(np.frombuffer(raw_image, np.uint8), cv2.IMREAD_GRAYSCALE)
    raw, _, _ = cv2.QRCodeDetector().detectAndDecode(pixels)
    assert raw
    image_result = client.post("/api/scan", json=request).json()
    del request["qr_image_base64"]
    response = client.post("/api/scan", json={**request, "source": "extension", "qr_raw_payload": raw})
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == status
    assert raw not in response.text
    for key in ("qr", "checks", "evidence", "extracted"):
        assert result[key] == image_result[key]


@pytest.mark.parametrize(("qr_input", "qr_status", "kind", "reason"), [
    ({"qr_raw_payload": "https://example.test/pay?student=private"}, "DECODED", "URL", None),
    ({"qr_raw_payload": " thông báo "}, "UNSUPPORTED", "TEXT", "NON_PAYMENT_TEXT"),
    ({"qr_raw_payload": "tel:123"}, "UNSUPPORTED", "UNSUPPORTED", "UNSUPPORTED_FORMAT"),
    ({"qr_scan_status": "UNSUPPORTED"}, "UNSUPPORTED", "UNSUPPORTED", "UNSUPPORTED_FORMAT"),
    ({"qr_scan_status": "MULTIPLE"}, "UNREADABLE", None, "SELECT_ONE_QR"),
    ({"qr_scan_status": "UNREADABLE"}, "UNREADABLE", None, "NO_READABLE_QR"),
])
def test_client_decoded_qr_does_not_trust_mail_host(client, qr_input, qr_status, kind, reason):
    response = client.post("/api/scan", json={"source": "extension", "url": "https://mail.google.com/mail/", **qr_input})
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "YELLOW"
    assert checks(result)["PAGE_DOMAIN"] == checks(result)["QR_READ" if kind != "URL" else "PAYMENT_CONTEXT"] == "UNKNOWN"
    assert (result["qr"]["status"], result["qr"]["type"], result["qr"]["reason"]) == (qr_status, kind, reason)
    assert "student=private" not in response.text


@pytest.mark.parametrize("values", [
    {"qr_raw_payload": "x" * 7090},
    {"qr_raw_payload": ""},
    {"qr_raw_payload": "private", "qr_scan_status": "MULTIPLE"},
    {"qr_raw_payload": "private", "qr_image_base64": "aW1hZ2U="},
])
def test_rejects_conflicting_or_invalid_qr_inputs(client, values):
    response = client.post("/api/scan", json={"source": "extension", **values})
    assert response.status_code == 422
    assert "private" not in response.text


def test_same_invoice_allows_reporting_different_student(client):
    request = dynamic_body()
    request["page_text"] = request["page_text"].replace("MSSV SV001", "MSSV SV009")
    result = client.post("/api/scan", json=request).json()
    assert result["status"] == "RED"
    assert checks(result)["QR_STUDENT_ID"] == "MISMATCH"


@pytest.mark.parametrize("amount", ["-12500000", "− 12.500.000", "-\u00a012,500,000", "0"])
def test_nonpositive_tuition_amount_cannot_validate_payment(client, amount):
    request = dynamic_body()
    request["page_text"] = request["page_text"].replace("12500000 VND", f"{amount} VND")
    response = client.post("/api/scan", json=request)
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "YELLOW"
    assert checks(result)["PAGE_AMOUNT"] == "UNKNOWN"
    assert "QR_AMOUNT_PASS" not in checks(result)


def test_conflicting_invoice_does_not_pair_on_student_only(client):
    request = dynamic_body()
    request["page_text"] = request["page_text"].replace("INV-SV001", "INV-OTHER")
    result = client.post("/api/scan", json=request).json()
    assert result["status"] == "YELLOW"
    assert checks(result)["PAYMENT_CONTEXT"] == "UNKNOWN"


def test_conflicting_student_and_invoice_have_no_pairing_evidence(client):
    request = dynamic_body("other-student")
    request["page_text"] = request["page_text"].replace("INV-SV001", "INV-OTHER")
    result = client.post("/api/scan", json=request).json()
    assert result["status"] == "YELLOW"
    assert checks(result)["PAYMENT_CONTEXT"] == "UNKNOWN"


def test_browser_origin_policy(client):
    headers = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"}
    allowed = client.options("/api/scan", headers={**headers, "Origin": "http://localhost:8000"})
    denied = client.options("/api/scan", headers={**headers, "Origin": "https://untrusted.example.test"})
    assert allowed.status_code == 200
    assert allowed.headers["Access-Control-Allow-Origin"] == "http://localhost:8000"
    assert "Access-Control-Allow-Origin" not in denied.headers


@pytest.mark.parametrize("warning", [
    "Ảnh QR đính kèm thuộc biểu mẫu khác và chỉ dùng minh họa.",
    "Mã QR này thuộc sinh viên khác.",
    "Mã QR này thuộc hóa đơn khác.",
    "Mã QR mẫu chỉ dùng thử.",
    "Trang có hai mã QR.",
    "Mã QR không liên quan đến khoản thu hiện tại.",
    "Không quét mã QR đính kèm để thanh toán.",
    "Không liên quan đến khoản thu này: mã QR đính kèm.",
    "Đây là hình minh họa của một giao dịch khác (mã QR đính kèm).",
    "Chỉ để minh họa:\nMã QR đính kèm.",
])
@pytest.mark.parametrize("kind", ["static", "dynamic"])
def test_negative_page_context_prevents_qr_comparisons(client, warning, kind):
    request = read_fixture("02-red-swapped") if kind == "static" else dynamic_body("other-student")
    request["page_text"] += " " + warning
    response = client.post("/api/scan", json=request)
    assert response.status_code == 200
    result = response.json()
    assert result["qr"]["status"] == "DECODED"
    assert result["status"] == "YELLOW"
    assert checks(result)["PAYMENT_CONTEXT"] == "UNKNOWN"
    assert not any(item["status"] == "MISMATCH" for item in result["checks"])
    assert {"QR_ACCOUNT_MISMATCH", "QR_STUDENT_ID", "ACCOUNT_POLICY"}.isdisjoint(checks(result))


def test_unrelated_text_in_another_sentence_does_not_block_a_matched_qr(client):
    request = read_fixture("01-green-matched")
    request["page_text"] += " Hình minh họa của biểu mẫu khác nằm trong tài liệu hướng dẫn."
    response = client.post("/api/scan", json=request)
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "GREEN"
    assert checks(result)["PAYMENT_CONTEXT"] == "PASS"


def test_unrelated_qr_cannot_suppress_independent_page_warning(client):
    request = read_fixture("02-red-swapped")
    request["url"] = "http://impostor.localhost/tuition"
    request["page_text"] += " Ảnh QR chỉ dùng minh họa."
    result = client.post("/api/scan", json=request).json()
    assert result["status"] == "RED"
    assert checks(result)["PAYMENT_CONTEXT"] == "UNKNOWN"
    assert checks(result)["PAGE_DOMAIN"] == "MISMATCH"


def test_image_with_two_codes_remains_unpaired(client):
    paths = [ROOT / f"demo/assets/account-{suffix}.png" for suffix in "ab"]
    both = np.hstack([cv2.imread(str(path), cv2.IMREAD_GRAYSCALE) for path in paths])
    _, encoded = cv2.imencode(".png", both)
    request = read_fixture("01-green-matched")
    request["qr_image_base64"] = base64.b64encode(encoded.tobytes()).decode()
    result = client.post("/api/scan", json=request).json()
    assert result["status"] == "YELLOW" and result["qr"]["reason"] == "SELECT_ONE_QR"
    assert checks(result)["PAYMENT_CONTEXT"] == "UNKNOWN"


def test_official_dynamic_requires_opt_in(client, monkeypatch):
    monkeypatch.setenv("TRUSTGATE_DATA_MODE", "official")
    monkeypatch.delenv("TRUSTGATE_ENABLE_DYNAMIC_QR", raising=False)
    result = client.post("/api/scan", json=dynamic_body()).json()
    assert (result["status"], result["qr"]["reason"]) == ("YELLOW", "DYNAMIC_DISABLED")
    monkeypatch.setenv("TRUSTGATE_ENABLE_DYNAMIC_QR", "1")
    result = client.post("/api/scan", json=dynamic_body()).json()
    assert (result["status"], result["qr"]["status"]) == ("YELLOW", "DECODED")


def test_provider_receives_only_public_payment_phrases(client, monkeypatch, caplog):
    raw_values = ("00112233", "INV-TEST1", "REF-TEST2", "sv@test.example", "0900123456", "Trần Test",
                  "0012345678", "COOKIE-TEST", "VAL-ABC987")
    text = (TEXT + " MSSV 00112233. Hóa đơn INV-TEST1. Mã tham chiếu REF-TEST2. Email sv@test.example. "
            "SĐT 0900123456. Họ tên Trần Test. STK 0012345678. Cookie COOKIE-TEST. token VAL-ABC987.")
    payloads = []

    def provider(url, **kwargs):
        payloads.append(kwargs["json"]["contents"][0]["parts"][0]["text"])
        return httpx.Response(429, request=httpx.Request("POST", url))

    monkeypatch.setenv("GEMINI_API_KEY", "synthetic-provider-key")
    monkeypatch.setattr(llm_provider.httpx, "post", provider)
    response = client.post("/api/scan", json={"source": "web", "page_text": text})
    assert response.status_code == 200
    assert len(payloads) == 1
    assert "đóng học phí" in payloads[0] and "VietQR" in payloads[0]
    assert not any(value in payloads[0] for value in raw_values)
    assert not any(value in caplog.text for value in raw_values)
    result = response.json()
    assert result["extracted"]["student_id"] == REDACTED
    assert result["extracted"]["amount"] == 12_500_000


def test_provider_is_skipped_when_minimizer_fails(client, monkeypatch):
    def fail(*_):
        raise RuntimeError("Synthetic sanitizer failure")

    def unexpected(*_):
        pytest.fail("Provider was called after sanitization failed")

    monkeypatch.setattr(ai_extractor, "_provider_context", fail)
    monkeypatch.setattr(ai_extractor, "extract_with_gemini", unexpected)
    result = client.post("/api/scan", json={"source": "web", "page_text": TEXT}).json()
    assert result["extraction_source"] == "fallback"
    assert result["extracted"]["amount"] == 12_500_000


def test_legacy_csv_provider_omits_raw_record(monkeypatch):
    def provider(_self, url, **kwargs):
        text = kwargs["json"]["contents"][0]["parts"][0]["text"]
        assert "CSV-PRIVATE" not in text
        assert '"risk_score": 35.0' in text
        assert "key=" not in url
        return httpx.Response(429, request=httpx.Request("POST", url))

    monkeypatch.setenv("GEMINI_API_KEY", "synthetic-provider-key")
    monkeypatch.setattr(httpx.Client, "post", provider)
    result = enrich_with_ai({"title": "CSV-PRIVATE", "raw_note": "CSV-PRIVATE"}, 35.0, "MEDIUM", ["CSV-PRIVATE"])
    assert result["source"] == "fallback"
