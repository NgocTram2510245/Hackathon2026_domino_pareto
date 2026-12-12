"""Exercise trusted document loading and tuition-policy checks through /api/scan."""

from io import BytesIO

import httpx
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from backend import ai_extractor, official_guidance
from backend.main import app

MYBK_URL = "https://mybk.hcmut.edu.vn/bksi/vi/blog/hoc-phi"
DIRECT_TRANSFER = "HCMUT yêu cầu đóng học phí bằng chuyển khoản trực tiếp ngoài cổng."


@pytest.fixture
def scan_client(monkeypatch):
    monkeypatch.setenv("TRUSTGATE_DATA_MODE", "official")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    official_guidance._read_document.cache_clear()
    with TestClient(app) as client:
        yield client
    official_guidance._read_document.cache_clear()


def serve_documents(monkeypatch, handler):
    client = httpx.Client(transport=httpx.MockTransport(handler))

    def stream(method, url, **options):
        assert options["follow_redirects"] is False
        assert options["trust_env"] is False
        return client.stream(method, url, headers=options["headers"])

    monkeypatch.setattr(official_guidance.httpx, "stream", stream)


def test_llm_school_and_live_policy_reject_direct_transfer(scan_client, monkeypatch):
    # Exercise the legacy Gemini path. Harness can resolve this claim locally.
    monkeypatch.setenv("HARNESS_ENABLED", "0")
    monkeypatch.setattr(ai_extractor, "extract_with_gemini", lambda _: {
        "university_name": "HCMUT", "evidence_quotes": {"university_name": "HCMUT"},
    })
    official_quote = "Không thanh toán học phí chuyển khoản qua ngân hàng."

    def respond(request):
        assert request.method == "GET"
        assert str(request.url) == MYBK_URL
        return httpx.Response(200, headers={"content-type": "text/html; charset=utf-8"}, text=f"<p>{official_quote}</p>")

    serve_documents(monkeypatch, respond)
    response = scan_client.post("/api/scan", json={"source": "web", "url": "https://submitted.example.test/",
                                                   "page_text": DIRECT_TRANSFER})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "RED" and body["extraction_source"] == "llm"
    assert body["extracted"]["university_id"] == "HCMUT"
    checks = {item["code"]: item for item in body["checks"]}
    mismatch = checks["OFFICIAL_TUITION_POLICY"]
    assert mismatch["status"] == "MISMATCH" and checks["OFFICIAL_TUITION_GUIDANCE"]["status"] == "PASS"
    linked = [item for item in body["evidence"] if item["id"] in mismatch["evidence_ids"]]
    assert any(item["source"] == "WEBSITE_TEXT" and item["field"] == "payment_flow" for item in linked)
    official = next(item for item in linked if item["source"] == "OFFICIAL_DOCUMENT")
    assert (official["source_url"], official["quote"]) == (MYBK_URL, official_quote)
    assert official["retrieved_at"]


@pytest.mark.parametrize("failure", ["redirect", "unavailable", "policy_quote_missing"])
def test_unconfirmed_live_policy_abstains(scan_client, monkeypatch, failure):
    calls = []

    def respond(request):
        calls.append(str(request.url))
        if failure == "redirect":
            return httpx.Response(302, headers={"location": "https://elsewhere.example.test/fake"})
        if failure == "unavailable":
            return httpx.Response(503)
        return httpx.Response(200, headers={"content-type": "text/html"},
                              text="<p>Xem hướng dẫn học phí mới.</p>"
                                   "<script>Không thanh toán học phí chuyển khoản qua ngân hàng.</script>")

    serve_documents(monkeypatch, respond)
    body = scan_client.post("/api/scan", json={"source": "web", "page_text": DIRECT_TRANSFER}).json()
    assert calls == [MYBK_URL]
    assert body["status"] == "YELLOW"
    checks = {item["code"]: item["status"] for item in body["checks"]}
    assert checks["OFFICIAL_TUITION_GUIDANCE"] == checks["OFFICIAL_TUITION_POLICY"] == "UNKNOWN"
    assert not any(item["source"] == "OFFICIAL_DOCUMENT" for item in body["evidence"])


def test_unknown_school_never_fetches_submitted_url(scan_client, monkeypatch):
    def unexpected_fetch(*_args, **_kwargs):
        pytest.fail("Submitted page URL was used as an official document source")

    monkeypatch.setattr(official_guidance.httpx, "stream", unexpected_fetch)
    body = scan_client.post("/api/scan", json={"source": "web", "url": "https://submitted.example.test/",
                                              "page_text": "Trường Đại học Mẫu yêu cầu đóng học phí."}).json()
    assert body["status"] == "YELLOW"
    assert all(item["source"] != "OFFICIAL_DOCUMENT" for item in body["evidence"])


def test_school_warning_does_not_become_a_payment_instruction(scan_client, monkeypatch):
    serve_documents(monkeypatch, lambda request: httpx.Response(
        200, headers={"content-type": "text/html"},
        text="<p>Không thanh toán học phí chuyển khoản qua ngân hàng.</p>",
    ))
    text = "HCMUT cảnh báo mạo danh yêu cầu đóng học phí bằng chuyển khoản trực tiếp ngoài cổng."
    body = scan_client.post("/api/scan", json={"source": "web", "page_text": text}).json()
    assert body["status"] == "YELLOW"
    assert body["extracted"]["payment_flow"] is None
    assert all(check["code"] != "OFFICIAL_TUITION_POLICY" for check in body["checks"])


def test_hcmute_pdf_link_confirms_portal(scan_client, monkeypatch):
    portal = "https://e-bills.vn/pay/hcmute"
    writer = PdfWriter()
    page = writer.add_blank_page(300, 200)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
    content = DecodedStreamObject()
    content.set_data(f"BT /F1 12 Tf 10 100 Td (Tuition portal: {portal}) Tj ET".encode())
    page.replace_contents(content)
    output = BytesIO()
    writer.write(output)

    def respond(request):
        if request.url.host == "tuoitre.hcmute.edu.vn":
            return httpx.Response(503)
        assert request.url.host == "nmo.hcmute.edu.vn"
        return httpx.Response(200, headers={"content-type": "application/pdf"}, content=output.getvalue())

    serve_documents(monkeypatch, respond)
    response = scan_client.post("/api/scan", json={"source": "web", "url": portal})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "YELLOW" and body["domain"]["status"] == "MATCH"
    guidance = next(check for check in body["checks"] if check["code"] == "OFFICIAL_TUITION_GUIDANCE")
    document = next(record for record in body["evidence"] if record["id"] in guidance["evidence_ids"])
    assert guidance["status"] == "PASS"
    assert document["source"] == "OFFICIAL_DOCUMENT"
    assert document["value"] == portal and portal in document["quote"]


def test_hcmute_can_read_the_registered_partner_portal(scan_client, monkeypatch):
    portal = "https://e-bills.vn/pay/hcmute"

    def respond(request):
        if str(request.url) == portal:
            return httpx.Response(200, headers={"content-type": "text/html; charset=utf-8"},
                                  text="<p>HCMUTE dùng cổng thanh toán học phí trực tuyến.</p>")
        return httpx.Response(503)

    serve_documents(monkeypatch, respond)
    body = scan_client.post("/api/scan", json={"source": "web", "url": portal}).json()
    document = next(record for record in body["evidence"] if record["source"] == "OFFICIAL_DOCUMENT")
    assert body["status"] == "YELLOW"
    assert document["registry_id"] == "FPO-PORTAL-LIVE"
    assert document["value"] == portal
