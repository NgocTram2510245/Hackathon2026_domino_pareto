"""Contract checks for the TrustGate development API."""

import base64
import json
from datetime import date
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend import database, verification, verifier
from backend.main import app
from backend.official_guidance import OfficialGuidance
from backend.scan_privacy import REDACTED, public_url
from backend.schemas import MAX_QR_BYTES, PaymentContext


client = TestClient(app)
FIXTURES_DIR = Path(__file__).resolve().parent.parent / "backend" / "fixtures"
SCAN_INPUT = {"source": "web", "page_text": "Học phí học kỳ 1"}


@pytest.fixture
def enable_mocks(monkeypatch):
    monkeypatch.setenv("TRUSTGATE_ENABLE_MOCKS", "1")


@pytest.fixture
def registry_reference_date(monkeypatch):
    class RegistryDate(date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 12)

    monkeypatch.setattr(verifier, "date", RegistryDate)


def test_trustgate_endpoints_and_openapi():
    assert client.get("/api/health").json() == {"status": "ok", "service": "trustgate-ai"}
    assert client.get("/api/universities").json()
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/scan" in paths
    assert "/api/health" in paths
    assert "/health" not in paths
    assert client.get("/health").status_code == 200


def test_scan_starts_without_initializing_the_starter_database(monkeypatch):
    def fail_if_database_is_opened(*_args, **_kwargs):
        pytest.fail("TrustGate startup and scan should not require the starter database")

    monkeypatch.setattr(database.Base.metadata, "create_all", fail_if_database_is_opened)
    with TestClient(app) as running_app:
        response = running_app.post("/api/scan", json={"source": "web", "url": "https://example.edu/tuition"})
    assert response.status_code == 200
    assert response.json()["status"] == "YELLOW"


def test_mock_requires_explicit_enablement(monkeypatch):
    monkeypatch.delenv("TRUSTGATE_ENABLE_MOCKS", raising=False)
    monkeypatch.setenv("TRUSTGATE_DATA_MODE", "demo")
    response = client.post("/api/scan?mock=GREEN", json=SCAN_INPUT)
    assert response.status_code == 404


@pytest.mark.parametrize("source", ["web", "extension"])
def test_url_only_detects_a_registered_impersonating_page(monkeypatch, registry_reference_date, source):
    monkeypatch.setenv("TRUSTGATE_DATA_MODE", "demo")
    url = "http://impostor.localhost/tuition"
    response = client.post("/api/scan", json={"source": source, "url": url})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "RED"
    assert body["domain"]["status"] == "MISMATCH"
    assert body["extraction_source"] is None
    assert body["qr"]["status"] == "NOT_PROVIDED"
    check = next(check for check in body["checks"] if check["code"] == "PAGE_DOMAIN")
    assert check["status"] == "MISMATCH"
    linked = [item for item in body["evidence"] if item["id"] in check["evidence_ids"]]
    assert any(item["source"] == "PAGE_URL" and item["value"] == url for item in linked)
    assert any(item["registry_id"] == "demo-impostor" and item["scope"] == "impersonation" for item in linked)


@pytest.mark.parametrize(
    ("url", "domain_status", "lookalike"),
    [
        ("https://fpo.hcmute.edu.vn/thu-tuc", "MATCH", False),
        ("https://e-bills.vn/pay/hcmute", "MATCH", False),
        ("https://e-bills.vn/pay/hcmute-other", "UNKNOWN", False),
        ("https://fpo.hcmute.edu.vn.example.test/pay", "UNKNOWN", True),
        ("https://example.test/?next=https://fpo.hcmute.edu.vn", "UNKNOWN", False),
        ("https://impostor.localhost/tuition", "UNKNOWN", False),
    ],
)
def test_web_url_checks_use_the_actual_host_and_scoped_path(
    monkeypatch, registry_reference_date, url, domain_status, lookalike,
):
    monkeypatch.setenv("TRUSTGATE_DATA_MODE", "official")
    monkeypatch.setattr(verification, "inspect_official_guidance", lambda *_: OfficialGuidance())
    response = client.post("/api/scan", json={"source": "web", "url": url})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "YELLOW"
    assert body["domain"]["status"] == domain_status
    checks = {check["code"]: check for check in body["checks"]}
    assert ("PAGE_URL_LOOKALIKE" in checks) == lookalike
    if lookalike:
        check = checks["PAGE_URL_LOOKALIKE"]
        assert check["status"] == "UNKNOWN"
        assert check["expected"] == "fpo.hcmute.edu.vn"
        assert check["actual"] == url


@pytest.mark.parametrize(
    ("scenario", "status", "qr_status"),
    [
        ("RED", "RED", "DECODED"),
        ("YELLOW", "YELLOW", "NOT_PROVIDED"),
        ("GREEN", "GREEN", "DECODED"),
        ("YELLOW_MANUAL_NO_QR", "YELLOW", "NOT_PROVIDED"),
        ("YELLOW_UNLINKED_QR", "YELLOW", "DECODED"),
    ],
)
def test_scan_mock_is_explicit_and_keeps_evidence_links(enable_mocks, scenario, status, qr_status):
    response = client.post("/api/scan", params={"mock": scenario}, json=SCAN_INPUT)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == status
    assert body["data_mode"] == "demo"
    assert body["extraction_source"] is None
    assert body["qr"]["status"] == qr_status
    evidence_ids = {record["id"] for record in body["evidence"]}
    assert all(record["synthetic"] for record in body["evidence"])
    for check in body["checks"]:
        assert set(check["evidence_ids"]) <= evidence_ids


def test_account_mismatch_links_to_web_and_qr_values(enable_mocks):
    body = client.post("/api/scan?mock=RED", json=SCAN_INPUT).json()
    checks = {check["code"]: check for check in body["checks"]}
    evidence = {record["id"]: record for record in body["evidence"]}
    mismatch = checks["QR_ACCOUNT_MISMATCH"]
    assert mismatch["status"] == "MISMATCH"
    linked_values = {
        (evidence[key]["source"], evidence[key]["field"], evidence[key]["value"])
        for key in mismatch["evidence_ids"]
    }
    assert linked_values == {
        ("WEBSITE_TEXT", "account", body["extracted"]["account"]),
        ("QR_DECODER", "account", body["qr"]["account"]),
    }
    assert body["extracted"]["account"] != body["qr"]["account"]


def test_missing_qr_and_unlinked_qr_have_distinct_checks(enable_mocks):
    manual = client.post("/api/scan?mock=YELLOW_MANUAL_NO_QR", json=SCAN_INPUT).json()
    assert manual["extracted"]["method"] == "BANK_TRANSFER"
    assert {check["code"]: check["status"] for check in manual["checks"]} == {"PAGE_DOMAIN": "PASS"}

    unlinked = client.post("/api/scan?mock=YELLOW_UNLINKED_QR", json=SCAN_INPUT).json()
    assert unlinked["domain"]["url"] == "https://university.example/partner/payment"
    checks = {check["code"]: check["status"] for check in unlinked["checks"]}
    assert checks["PAGE_DOMAIN"] == "PASS"
    assert checks["PAYMENT_CONTEXT"] == "UNKNOWN"
    assert "QR_ACCOUNT_MISMATCH" not in checks


def test_payment_context_normalizes_url_alias_and_preserves_identifiers():
    context = PaymentContext.model_validate(
        {"method": "URL", "account": "0012345678", "bank_bin": "001234", "amount": 12_500_000}
    )
    assert context.method == "PAYMENT_URL"
    assert context.account == "0012345678"
    assert context.bank_bin == "001234"
    assert context.amount == 12_500_000


def test_scan_error_fixture_and_real_route_without_qr(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    examples = json.loads((FIXTURES_DIR / "error_response.json").read_text(encoding="utf-8"))
    response = client.post("/api/scan", json=SCAN_INPUT)
    assert response.status_code == 200
    assert response.json()["extraction_source"] == "fallback"
    assert response.json()["qr"]["status"] == "NOT_PROVIDED"

    invalid = client.post("/api/scan?mock=RED", json={"source": "web", "page_text": "  "})
    assert invalid.status_code == 422
    assert invalid.json() == examples["422"]


@pytest.mark.parametrize(
    "body",
    [
        {"source": "other", "page_text": "Demo"},
        {"url": "file:///tmp/demo.html"},
        {"url": "https://name:secret@university.example"},
        {"page_text": "x" * 10_001},
        {"qr_image_base64": "not/base64!"},
        {"qr_image_base64": "dGVzdA=="},
    ],
)
def test_scan_rejects_invalid_input_without_echoing_it(body):
    response = client.post("/api/scan?mock=GREEN", json={"source": "web", **body})
    assert response.status_code == 422
    assert all(set(error) == {"loc", "msg", "type"} for error in response.json()["detail"])


@pytest.mark.parametrize(
    ("image_format", "mime", "status"),
    [("PNG", None, 200), ("PNG", "image/png", 200), ("JPEG", "image/jpeg", 200), ("PNG", "image/jpeg", 422)],
)
def test_qr_image_base64_and_format_limits(enable_mocks, image_format, mime, status):
    buffer = BytesIO()
    Image.new("RGB", (12, 12)).save(buffer, format=image_format)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    value = encoded if mime is None else f"data:{mime};base64,{encoded}"
    response = client.post("/api/scan?mock=YELLOW", json={"source": "extension", "qr_image_base64": value})
    assert response.status_code == status


def test_qr_image_size_and_pixel_limits():
    too_many_bytes = base64.b64encode(b"x" * (MAX_QR_BYTES + 1)).decode("ascii")
    response = client.post("/api/scan?mock=RED", json={"source": "web", "qr_image_base64": too_many_bytes})
    assert response.status_code == 422

    buffer = BytesIO()
    Image.new("1", (4_001, 2_000)).save(buffer, format="PNG")
    too_many_pixels = base64.b64encode(buffer.getvalue()).decode("ascii")
    response = client.post("/api/scan?mock=RED", json={"source": "web", "qr_image_base64": too_many_pixels})
    assert response.status_code == 422
    assert "8 million pixels" in response.json()["detail"][0]["msg"]


def test_scan_keeps_decoded_transfer_details(monkeypatch, registry_reference_date):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("TRUSTGATE_DATA_MODE", "demo")
    payload = json.loads((FIXTURES_DIR / "scan_contract" / "01-green-matched.json").read_text(encoding="utf-8"))
    qr = client.post("/api/scan", json=payload).json()["qr"]
    assert qr["status"] == "DECODED"
    # The transfer note can identify a person, so the public response keeps the field but hides its value.
    assert qr["description"] == REDACTED
    assert qr["initiation_method"] == "11"
    assert {"invoice_reference", "payment_reference", "student_id"} <= qr.keys()


def test_public_url_redacts_student_path_identifier(monkeypatch, registry_reference_date):
    assert (
        public_url("https://portal.example/student/22110999/tuition?token=abc#sec")
        == f"https://portal.example/student/{REDACTED}/tuition"
    )
    assert (
        public_url("http://demo-ute.localhost:5173/student-payment?student_id=SV001")
        == "http://demo-ute.localhost:5173/student-payment"
    )
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("TRUSTGATE_DATA_MODE", "demo")
    response = client.post(
        "/api/scan",
        json={
            "source": "web",
            "url": "http://school.localhost:8000/student/SV999/tuition?x=1",
            "page_text": "Trường Đại học Demo thông báo học phí học kỳ 1.",
        },
    )
    assert response.status_code == 200
    assert "SV999" not in response.text
    assert REDACTED in response.json()["domain"]["url"]

