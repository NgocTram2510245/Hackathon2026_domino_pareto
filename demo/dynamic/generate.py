"""Rebuild synthetic tuition pages and real QR images. Run from the repo root."""

import json
from binascii import crc_hqx

from demo.verify_qr import DEMO
from eval.dev2_fixtures import qr_png


def tlv(tag, value):
    return f"{tag}{len(value):02}{value}"


PORTAL_FIXTURES = DEMO.parent / "university-payment-simulation" / "public" / "fixtures"
STUDENTS = [("SV001", 12500000), ("SV002", 12500000), ("SV003", 14800000)]


def write_image(name, student, amount, *, account="000DEMOFEE", bank="000000",
                reference_student=None, corrupt=False, service="QRIBFTTA", folder=None):
    invoice = "INV-" + student
    reference = f"FEE-{reference_student or student}-001"
    beneficiary = tlv("00", bank) + tlv("01", account)
    merchant = tlv("00", "A000000727") + tlv("01", beneficiary) + tlv("02", service)
    details = tlv("01", invoice) + tlv("05", reference) + tlv("08", "TUITION " + student)
    body = "000201010212" + tlv("38", merchant) + "5303704" + tlv("54", str(amount))
    body += "5802VN" + tlv("62", details) + "6304"
    crc = crc_hqx(body.encode("ascii"), 0xFFFF) ^ int(corrupt)
    folder = folder or DEMO / "assets/dynamic"
    (folder / f"{name}.png").write_bytes(qr_png(body + f"{crc:04X}"))


def write_portal_images():
    """QR images for university-payment-simulation.

    fixtures/SVxxx.png is the school's QR. fixtures/lookalike/SVxxx.png is shown on the
    look-alike hostname: same amount, invoice and reference, but another synthetic account.
    """
    (PORTAL_FIXTURES / "lookalike").mkdir(parents=True, exist_ok=True)
    for student, amount in STUDENTS:
        write_image(student, student, amount, folder=PORTAL_FIXTURES)
        write_image(student, student, amount, account="000DEMOSWAP", folder=PORTAL_FIXTURES / "lookalike")


def write_context(student, amount, show_account):
    quotes = dict(university_name="Trường Demo UTE", action="Yêu cầu đóng học phí",
                  purpose="học phí", method="VietQR", amount=f"{amount} VND",
                  student_id=f"MSSV {student}", invoice_reference=f"Hóa đơn INV-{student}",
                  bank_bin="BIN 000000")
    if show_account:
        quotes["account"] = "Tài khoản 000DEMOFEE"
    text = ". ".join(q for field, q in quotes.items() if field != "purpose") + "."
    extracted = dict(university_id="DEMO-UTE", university_name=quotes["university_name"],
                     action="PAY_TUITION", purpose="TUITION", method="VIETQR", student_id=student,
                     invoice_reference="INV-" + student, amount=amount, bank_bin="000000",
                     account="000DEMOFEE" if show_account else None, evidence_quotes=quotes,
                     same_payment_request=True)
    context = dict(url="http://portal.demo-ute.localhost/tuition", page_text=text, extracted=extracted)
    (DEMO / "dynamic" / f"{student}.json").write_text(
        json.dumps(context, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    (DEMO / "assets/dynamic").mkdir(exist_ok=True)
    for student, amount in STUDENTS:
        write_context(student, amount, show_account=student == "SV001")
        write_image(student, student, amount)
    write_image("other-account", "SV001", 12500000, account="000DEMOSWAP")
    write_image("other-bank", "SV001", 12500000, bank="000001")
    write_image("other-amount", "SV001", 12500100)
    write_image("other-student", "SV001", 12500000, reference_student="SV002")
    write_image("unlisted", "SV002", 12500000, account="VIRTUALDEMO002")
    write_image("bad-crc", "SV001", 12500000, corrupt=True)
    write_image("unsupported", "SV001", 12500000, service="QRIBFTTC")
    write_portal_images()


if __name__ == "__main__":
    main()
