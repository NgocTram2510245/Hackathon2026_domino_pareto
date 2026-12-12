"""Extract grounded, public payment attributes from Vietnamese scan text."""

import re
import unicodedata
from datetime import date

from backend.obligation_models import PaymentClaim

FEES = {
    "PRACTICE": ("phí thực hành", "lệ phí thực hành", "phí thí nghiệm"),
    "DORMITORY": ("phí ký túc xá", "tiền ký túc xá", "lệ phí nội trú"),
    "INSURANCE": ("bảo hiểm y tế", "bhyt"),
    "ADMISSIONS": ("lệ phí xét tuyển", "phí xét tuyển"),
    "DOSSIER": ("phí hồ sơ", "lệ phí hồ sơ"),
    "SUPPLEMENT": ("khoản thu bổ sung", "phí bổ sung"),
    "TUITION": ("học phí",),
}
YEAR = re.compile(r"\b(20\d{2})\s*[-–—/]\s*(20\d{2}|\d{2})\b")
TERM = re.compile(r"\b(?:hoc\s*ky|hk)\s*(iii|ii|i|[123])\b")
AMOUNT = re.compile(r"(?<![\d.,])([1-9]\d{0,2}(?:[., \u00a0\u202f]\d{3})+|[1-9]\d{0,9})\s*(?:vn[đd]|dong|đồng|₫|đ)(?!\w)", re.I)
NUMBER = re.compile(r"\b\d{1,6}/(?:TB|QĐ|QD|CV)(?:-[A-ZĐ0-9]+){1,3}\b", re.I)
GROUPS = {
    "chinh quy": r"\b(?:sinh vien(?: cac lop)?(?: dai hoc)? chinh quy|sv (?:lop )?dhcq)\b",
    "tu xa": r"\b(?:sinh vien|he|dao tao) tu xa\b",
    "cao hoc": r"\b(?:hoc vien cao hoc|sinh vien sau dai hoc)\b",
}


def normalize_text(text):
    decomposed = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    return " ".join("".join(c for c in decomposed if not unicodedata.combining(c)).split())


def unique(values):
    choices = set(values)
    return next(iter(choices)) if len(choices) == 1 else None


def fee_types(text):
    return [kind for kind, aliases in FEES.items() if any(
        re.search(rf"\b{re.escape(normalize_text(alias))}\b", text) for alias in aliases
    )]


def academic_year(text):
    return unique(
        f"{first}-{second}" for first, end in YEAR.findall(text)
        if (second := int(end) if len(end) == 4 else 2000 + int(end)) == int(first) + 1
    )


def semester(text):
    values = {"i": 1, "ii": 2, "iii": 3, "1": 1, "2": 2, "3": 3}
    return unique(values[value] for value in TERM.findall(text))


def target_group(text):
    cohorts = set(re.findall(r"\b(?:sinh vien |sv )?khoa\s+(20\d{2}|k?\d{2}|[a-z])\b", text))
    groups = {group for group, pattern in GROUPS.items() if re.search(pattern, text)}
    if len(cohorts) > 1 or len(groups) > 1:
        return None
    parts = sorted(groups) + [f"khoa {cohort}" for cohort in sorted(cohorts)]
    return " / ".join(parts) or None


def dates(text):
    for day, month, year in re.findall(r"\b(\d{1,2})(?:[./-]| thang )(\d{1,2})(?:[./-]| nam |, )(20\d{2})\b", text):
        try:
            yield date(int(year), int(month), int(day))
        except ValueError:
            continue


def deadline(text):
    return unique(value for fragment in re.findall(
        r"(?:han (?:nop|dong|thanh toan)|cham nhat|truoc ngay|(?:nop|dong|thanh toan) truoc) ([^\n;]{1,32})",
        text,
    ) for value in dates(fragment))


def payment_method(text):
    methods = {"TRANSFER": r"\bchuyen khoan\b", "PORTAL": r"\b(?:qua cong|tren cong thanh toan)\b",
               "CASH": r"\btien mat\b", "QR": r"\b(?:quet|qua|bang) (?:ma )?qr\b"}
    return unique(method for method, pattern in methods.items() if re.search(pattern, text))


def amounts(text):
    return [int(re.sub(r"\D", "", digits)) for digits in AMOUNT.findall(text)]


def analyze_claim(raw, context, university_id, university_context):
    raw = raw or ""
    text = normalize_text(raw)
    fees = fee_types(text)
    kind = "INFORMATION"
    if re.search(r"\b(?:qr (?:chi de |chi dung )?minh hoa|ma qr mau)\b", text):
        kind = "ILLUSTRATION"
    elif re.search(r"\b(?:hoan tien|hoan tra hoc phi|hoan hoc phi)\b", text):
        kind = "REFUND"
    elif re.search(r"\b(?:thong bao hoc bong|cap hoc bong|nhan hoc bong)\b", text):
        kind = "SCHOLARSHIP"
    elif re.search(r"\b(?:da thanh toan|da dong hoc phi|thanh toan thanh cong)\b", text):
        kind = "PAID"
    elif re.search(r"\b(?:tuy chon|tu nguyen|khong bat buoc|neu co nhu cau)\b", text):
        kind = "OPTIONAL"
    elif re.search(r"\b(?:nhac no|con no|qua han dong)\b", text):
        kind = "REMINDER"
    elif re.search(r"\b(?:nop|dong|thanh toan|hoan thanh)\b", text) and (
        re.search(r"\b(?:bat buoc|can|vui long|de nghi|yeu cau|phai|hoan thanh|truoc|de duoc)\b", text)
        or context.action
    ):
        kind = "REQUEST"
    elif re.search(r"\b(?:thong bao|quy dinh)\b", text):
        kind = "NOTICE"

    requested = (kind in {"REQUEST", "REMINDER", "OPTIONAL"} and university_context
                 and (bool(fees) or bool(re.search(
                     r"\b(?:nop tien|dong tien|nop phi|dong phi|khoan thu|nghia vu tai chinh)\b", text))))
    mandatory = None
    if requested:
        if kind == "OPTIONAL":
            mandatory = False
        elif kind == "REMINDER" or re.search(
                r"\b(?:bat buoc|phai|nghia vu|can hoan thanh|de duoc|nho nop|de nghi|vui long|yeu cau|truoc)\b", text):
            mandatory = True
    claim_amount = unique(amounts(raw))
    return PaymentClaim(
        kind=kind, payment_requested=requested, payment_mandatory=mandatory,
        university_id=university_id, payment_type=unique(fees), amount=claim_amount,
        currency="VND" if claim_amount else None, academic_year=academic_year(text),
        semester=semester(text), target_group=target_group(text), deadline=deadline(text),
        payment_method=payment_method(text), document_reference=unique(NUMBER.findall(raw)),
        multiple_components=len(fees) > 1,
        personal_reference_present=bool(context.student_id or context.invoice_reference or context.payment_reference
                                        or re.search(r"\b(?:mssv|ma sinh vien|hoa don)\b", text)),
    )
