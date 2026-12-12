"""Scan tests for the payment portal simulation (university-payment-simulation, demo set 2).

The same portal runs on two local hostnames:
- demo-ute.localhost:5173        the school's portal, shows the school's QR      -> GREEN
- demo-ute-hocphi.localhost:5173 a look-alike copy, its QR pays another account -> RED
Any other host (127.0.0.1:5173) shows the school's QR but is not a known domain -> YELLOW
"""

import base64
import re
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend import verification, verifier
from backend.main import app

ROOT = Path(__file__).resolve().parents[1]
PORTAL = ROOT / "university-payment-simulation"
FIXTURES = PORTAL / "public" / "fixtures"
STUDENTS_JS = (PORTAL / "src" / "students.js").read_text(encoding="utf-8")
MAIN_JSX = (PORTAL / "src" / "main.jsx").read_text(encoding="utf-8")

STUDENT = re.compile(
    r'id: "(?P<id>SV\d{3})", name: "(?P<name>[^"]+)", faculty: "(?P<faculty>[^"]+)", '
    r'amount: (?P<amount>\d+), invoice: "(?P<invoice>[^"]+)"'
)
STUDENTS = [match.groupdict() for match in STUDENT.finditer(STUDENTS_JS)]
INSTRUCTION = re.search(r'className="qr-instruction">([^<]+)</p>', MAIN_JSX)[1]
LOOKALIKE_HOST = re.search(r'lookalikeHost = "([^"]+)"', STUDENTS_JS)[1]

client = TestClient(app)


def _vnd(amount: int) -> str:
    return f"{amount:,}".replace(",", ".") + " VNĐ"


def _qr_page_text(student: dict) -> str:
    """Visible blocks that extension/extractor.js reads from <main> on /qr-payment."""
    amount = int(student["amount"])
    blocks = [
        "Ứng dụng mobile quét mã",
        INSTRUCTION,
        "PAYMENT QR DEMO",
        "Scan to Pay",
        "DEMO · Mã QR không thực hiện thanh toán thật.",
        "Thanh toán hóa đơn",
        "Số tiền", _vnd(amount),
        "Phí giao dịch", "Miễn phí",
        "Tổng tiền", _vnd(amount),
        "Trường Demo UTE · Học phí · VNPAY mô phỏng (VietQR)",
        f"Hóa đơn {student['invoice']} · MSSV {student['id']}",
        f"{student['name']} · Khoa {student['faculty']}",
        "Hủy",
        "Sử dụng ứng dụng hỗ trợ thanh toán QR",
        "MSB",
    ]
    return "\n\n".join(blocks)


def _scan(host: str, student: dict, image: Path) -> dict:
    response = client.post("/api/scan", json={
        "source": "extension",
        "url": f"http://{host}:5173/qr-payment?student_id={student['id']}",
        "page_text": _qr_page_text(student),
        "qr_image_base64": base64.b64encode(image.read_bytes()).decode("ascii"),
    })
    assert response.status_code == 200
    assert student["id"] not in response.text  # identifiers stay redacted
    return response.json()


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    class DemoDate(date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 12)

    monkeypatch.setattr(verification, "date", DemoDate)
    monkeypatch.setattr(verifier, "date", DemoDate)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("TRUSTGATE_DATA_MODE", "demo")


def test_portal_data_is_present():
    assert [s["id"] for s in STUDENTS] == ["SV001", "SV002", "SV003"]
    assert "học phí" in INSTRUCTION and "VietQR" in INSTRUCTION
    for student in STUDENTS:
        assert (FIXTURES / f"{student['id']}.png").is_file()
        assert (FIXTURES / "lookalike" / f"{student['id']}.png").is_file()


@pytest.mark.parametrize("student", STUDENTS, ids=lambda s: s["id"])
def test_school_portal_is_green(student):
    body = _scan("demo-ute.localhost", student, FIXTURES / f"{student['id']}.png")
    checks = {check["code"]: check["status"] for check in body["checks"]}

    assert body["status"] == "GREEN", body["summary"]
    assert body["domain"]["status"] == "MATCH"
    assert body["extracted"]["amount"] == int(student["amount"])
    assert checks["PAYMENT_CONTEXT"] == "PASS"
    assert checks["QR_DESTINATION"] == "PASS"


@pytest.mark.parametrize("student", STUDENTS, ids=lambda s: s["id"])
def test_lookalike_portal_is_red(student):
    body = _scan(LOOKALIKE_HOST, student, FIXTURES / "lookalike" / f"{student['id']}.png")
    checks = {check["code"]: check["status"] for check in body["checks"]}

    assert body["status"] == "RED", body["summary"]
    assert body["domain"]["status"] == "MISMATCH"
    assert checks["PAGE_DOMAIN"] == "MISMATCH"
    # Same amount as the bill, but the QR pays an account the school never published.
    assert body["qr"]["amount"] == int(student["amount"])
    assert body["qr"]["account"] == "000DEMOSWAP"
    assert checks["QR_DESTINATION"] == "UNKNOWN"


def test_loopback_host_is_yellow_not_green():
    student = STUDENTS[0]
    body = _scan("127.0.0.1", student, FIXTURES / f"{student['id']}.png")
    checks = {check["code"]: check["status"] for check in body["checks"]}

    assert body["status"] == "YELLOW"
    assert checks["PAGE_DOMAIN"] == "UNKNOWN"
