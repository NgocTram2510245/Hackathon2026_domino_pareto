"""End-to-end scan tests for university-payment-simulation pages as read by the Chrome extension."""

import base64
import json
from binascii import crc_hqx
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend import verification, verifier
from backend.main import app
from backend.scan_privacy import REDACTED
from eval.dev2_fixtures import qr_png

ROOT = Path(__file__).resolve().parents[1]
SIM_DATA = ROOT / "university-payment-simulation" / "src" / "data"
HOSTS = json.loads((SIM_DATA / "hosts.json").read_text(encoding="utf-8"))
STUDENTS = {row["id"]: row for row in json.loads((SIM_DATA / "students.json").read_text(encoding="utf-8"))}
TRUSTED = json.loads((SIM_DATA / "beneficiaries" / "trusted-beneficiary.json").read_text(encoding="utf-8"))
MISMATCHED = json.loads((SIM_DATA / "beneficiaries" / "mismatched-beneficiary.json").read_text(encoding="utf-8"))

client = TestClient(app)


def _tlv(tag: str, value: str) -> str:
    return f"{tag}{len(value):02d}{value}"


def _simulation_qr_png(student: dict, beneficiary: dict, revision: int = 1) -> bytes:
    """Build the exact dynamic VietQR PNG produced by university-payment-simulation/src/services/qr.ts."""
    student_id = student["id"]
    amount = sum(charge["amount"] for charge in student["charges"])
    invoice = f"INV-{student_id}"
    reference = f"FEE-{student_id}-{revision:03d}"
    description = f"TUITION {student_id}"
    account = beneficiary["accountNumber"].replace("-", "")

    recipient = _tlv("00", beneficiary["bankBin"]) + _tlv("01", account)
    network = _tlv("00", "A000000727") + _tlv("01", recipient) + _tlv("02", "QRIBFTTA")
    details = _tlv("01", invoice) + _tlv("05", reference) + _tlv("08", description)
    mock = (
        _tlv("00", "SECURITY SIMULATION")
        + _tlv("01", beneficiary["organizationId"])
        + _tlv("02", beneficiary["bankId"])
        + _tlv("03", beneficiary["accountNumber"])
    )
    body = (
        "000201010212"
        + _tlv("38", network)
        + "5303704"
        + _tlv("54", str(amount))
        + "5802VN"
        + _tlv("59", beneficiary["accountName"])
        + _tlv("62", details)
        + _tlv("80", mock)
        + "6304"
    )
    crc = crc_hqx(body.encode("utf-8"), 0xFFFF)
    return qr_png(body + f"{crc:04X}")


def _simulation_page_text(student: dict, revision: int = 1) -> str:
    """Mirror the visible <main> blocks extracted by extension/extractor.js on PaymentQr."""
    student_id = student["id"]
    amount = sum(charge["amount"] for charge in student["charges"])
    formatted_amount = f"{amount:,}".replace(",", ".") + "\u00a0₫"
    invoice = f"INV-{student_id}"
    reference = f"FEE-{student_id}-{revision:03d}"
    description = f"TUITION {student_id}"

    blocks = [
        "Quay lại",
        "1", "Tra cứu học phí",
        "2", "Thông tin học phí",
        "3", "Phương thức",
        "4", "Mã QR",
        "Trường Đại học Kỹ thuật Mẫu",
        "Thanh toán học phí bằng mã QR",
        "Mã QR thử nghiệm dành cho khoản học phí bên dưới.",
        "Mã QR thử nghiệm",
        "Chờ thanh toán mô phỏng",
        "Hướng dẫn thanh toán",
        "Ngân hàng", TRUSTED["bankName"],
        "Mã ngân hàng / BIN", f"{TRUSTED['bankId']} / {TRUSTED['bankBin']}",
        "Số tài khoản thụ hưởng", TRUSTED["accountNumber"],
        "Tài khoản trong định dạng VietQR", TRUSTED["accountNumber"].replace("-", ""),
        "Tên đơn vị thụ hưởng", TRUSTED["accountName"],
        "Nội dung thanh toán", description,
        "Mã hóa đơn", invoice,
        "Mã giao dịch demo", reference,
        "Số tiền", formatted_amount,
        "Họ và tên", student["name"],
        "MSSV thử nghiệm", student_id,
        "Khoa", student["faculty"],
        "Học kỳ / Năm học", f"{student['semester']} / {student['academicYear']}",
    ]
    return "\n\n".join(blocks)


@pytest.fixture
def demo_mode(monkeypatch):
    class DemoDate(date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 12)

    monkeypatch.setattr(verification, "date", DemoDate)
    monkeypatch.setattr(verifier, "date", DemoDate)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("TRUSTGATE_DATA_MODE", "demo")


@pytest.mark.parametrize(
    ("case_id", "host_key", "student_id", "variant", "expected_status", "domain_status", "expected_mismatches"),
    [
        ("1", "official", "DEMO001", "matching", "GREEN", "MATCH", set()),
        ("2", "unverified", "DEMO002", "matching", "YELLOW", "UNKNOWN", set()),
        ("3", "official", "DEMO002", "mismatched", "RED", "MATCH", {"QR_ACCOUNT_MISMATCH", "ACCOUNT_POLICY"}),
        ("4", "unverified", "DEMO001", "mismatched", "RED", "UNKNOWN", {"QR_ACCOUNT_MISMATCH", "ACCOUNT_POLICY"}),
    ],
)
def test_simulation_four_scenarios_via_extension_scan(
    demo_mode, case_id, host_key, student_id, variant, expected_status, domain_status, expected_mismatches,
):
    student = STUDENTS[student_id]
    beneficiary = TRUSTED if variant == "matching" else MISMATCHED
    image = _simulation_qr_png(student, beneficiary)
    url = f"http://{HOSTS[host_key]}:5173/university/payment/qr?case={case_id}&sample={student_id}"

    response = client.post("/api/scan", json={
        "source": "extension",
        "url": url,
        "page_text": _simulation_page_text(student),
        "qr_image_base64": base64.b64encode(image).decode("ascii"),
    })
    assert response.status_code == 200
    body = response.json()
    checks = {check["code"]: check["status"] for check in body["checks"]}

    assert body["status"] == expected_status, body["summary"]
    assert body["university"] == "Trường Đại học Kỹ thuật Mẫu"
    assert body["domain"]["status"] == domain_status
    assert body["qr"]["status"] == "DECODED"
    assert body["qr"]["initiation_method"] == "12"
    assert body["extracted"]["account"] == "TEST001"
    assert body["qr"]["account"] == beneficiary["accountNumber"].replace("-", "")
    assert checks["PAYMENT_CONTEXT"] == "PASS"
    assert checks["QR_BANK_PASS"] == "PASS"
    assert checks["QR_AMOUNT_PASS"] == "PASS"
    assert checks["QR_STUDENT_ID"] == "PASS"
    assert checks["QR_INVOICE_REFERENCE"] == "PASS"
    assert checks["QR_PAYMENT_REFERENCE"] == "PASS"
    assert checks["QR_DESCRIPTION"] == "PASS"

    actual_mismatches = {code for code, status in checks.items() if status == "MISMATCH"}
    assert actual_mismatches == expected_mismatches

    # Personal identifiers stay redacted in the public JSON response even in demo mode.
    assert body["extracted"]["student_id"] == REDACTED
    assert body["qr"]["student_id"] == REDACTED
    assert student_id not in response.text
    assert f"INV-{student_id}" not in response.text


def test_simulation_regenerated_qr_and_loopback_fallback_stay_accurate(demo_mode):
    student = STUDENTS["DEMO001"]
    # Scenario 1 after clicking "Tạo lại QR thử nghiệm" (revision 2) still passes GREEN.
    rev2 = client.post("/api/scan", json={
        "source": "extension",
        "url": "http://official.university.localhost:5173/university/payment/qr?case=1&sample=DEMO001",
        "page_text": _simulation_page_text(student, revision=2),
        "qr_image_base64": base64.b64encode(_simulation_qr_png(student, TRUSTED, revision=2)).decode("ascii"),
    }).json()
    assert rev2["status"] == "GREEN"

    # Scenario 4 opened via loopback 127.0.0.1:5173 (without editing OS hosts) still flags RED.
    loopback_red = client.post("/api/scan", json={
        "source": "extension",
        "url": "http://127.0.0.1:5173/university/payment/qr?case=4&sample=DEMO001",
        "page_text": _simulation_page_text(student),
        "qr_image_base64": base64.b64encode(_simulation_qr_png(student, MISMATCHED)).decode("ascii"),
    }).json()
    checks = {check["code"]: check["status"] for check in loopback_red["checks"]}
    assert loopback_red["status"] == "RED"
    assert checks["QR_ACCOUNT_MISMATCH"] == "MISMATCH"
    assert checks["ACCOUNT_POLICY"] == "MISMATCH"


def test_simulation_university_does_not_leak_into_official_mode(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("TRUSTGATE_DATA_MODE", "official")
    student = STUDENTS["DEMO001"]
    body = client.post("/api/scan", json={
        "source": "extension",
        "url": f"http://{HOSTS['official']}:5173/university/payment/qr?case=1&sample=DEMO001",
        "page_text": _simulation_page_text(student),
        "qr_image_base64": base64.b64encode(_simulation_qr_png(student, TRUSTED)).decode("ascii"),
    }).json()
    assert body["university"] is None
    assert body["domain"]["status"] == "UNKNOWN"
    assert body["status"] == "YELLOW"
