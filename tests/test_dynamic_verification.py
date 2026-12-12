import json
from datetime import date

import pytest

from backend.knowledge_base import find_university
from backend.qr_decoder import decode_qr
from backend.verification import verify_payment
from backend.verifier import verify_consistency
from demo.verify_qr import DEMO

DAY = date(2026, 12, 12)


@pytest.fixture
def scan():
    context = json.loads((DEMO / "dynamic/SV002.json").read_text(encoding="utf-8"))
    image = (DEMO / "assets/dynamic/SV002.png").read_bytes()
    return dict(domain={"url": context["url"]}, extracted=context["extracted"], qr_image_base64=image,
                data_mode="demo", today=DAY, same_payment_request=True)


def test_portal_without_displayed_account_needs_verified_destination(scan):
    result = verify_payment(**scan)
    assert result["status"] == "GREEN" and result["qr"]["student_id"] == "SV002"
    checks = {c["code"]: c for c in result["checks"]}
    assert "QR_ACCOUNT_PASS" not in checks
    ids = checks["QR_DESTINATION"]["evidence_ids"]
    assert any(e.get("scope") == "tuition_account" and e["id"] in ids for e in result["evidence"])
    assert find_university("DEMO-UTE", mode="official") is None
    scan["same_payment_request"] = False
    result = verify_payment(**scan)
    assert result["status"] == "YELLOW" and result["qr"]["student_id"] is None


@pytest.mark.parametrize("field", ["description", "invoice_reference", "payment_reference", "student_id"])
def test_conflicting_request_field_requires_quote(scan, field):
    scan["extracted"][field] = "OTHER"
    scan["extracted"]["evidence_quotes"][field] = "Thông tin khoản thu: OTHER"
    result = verify_payment(**scan)
    check = next(c for c in result["checks"] if c["code"] == "QR_" + field.upper())
    assert result["status"] == "RED" and check["status"] == "MISMATCH"
    sources = {e["source"] for e in result["evidence"] if e["id"] in check["evidence_ids"]}
    assert {"QR_DECODER", "WEBSITE_TEXT"} <= sources
    if field == "student_id":
        assert "KNOWLEDGE_BASE" in sources
    del scan["extracted"]["evidence_quotes"][field]
    assert verify_payment(**scan)["status"] == "YELLOW"


@pytest.mark.parametrize("gap", ["expired_reference", "unrecognized_reference", "amount", "account_source"])
def test_incomplete_dynamic_proof(scan, gap):
    qr = decode_qr(scan["qr_image_base64"])
    school = find_university("DEMO-UTE", mode="demo")
    if gap == "expired_reference":
        school.source_record(school.reference_format).valid_until = date(2026, 12, 11)
    elif gap == "unrecognized_reference":
        qr["payment_reference"] = "free text SV002"
    elif gap == "amount":
        qr["amount"] = scan["extracted"]["amount"] = None
    else:
        school.verified_accounts.clear()
    result = verify_consistency(scan["domain"], scan["extracted"], qr, school,
                                same_payment_request=True, today=DAY)
    assert result["status"] == "YELLOW"
