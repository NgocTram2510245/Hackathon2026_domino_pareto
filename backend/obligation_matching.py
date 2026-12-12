"""Compare claim attributes with grounded, applicable payment rules."""

import hashlib
import re
from dataclasses import dataclass
from datetime import timedelta, timezone

from backend.obligation_claim import (
    NUMBER, academic_year, amounts, dates, deadline, fee_types, normalize_text,
    payment_method, semester, target_group, unique,
)
from backend.obligation_models import EvidenceSpan, FieldComparison, OfficialCitation

UNIT = re.compile(r"(?:/\s*|moi |theo (?:so )?)(?:tin chi|hoc phan|thang|buoi|mon|tiet|kwh)\b")
FIXED = re.compile(
    r"^(?:[-–•]\s*|\d{1,2}[.)]\s*)?(?:muc thu|so tien phai (?:dong|nop)|phi thuc hanh|le phi|muc hoc phi)\b"
)
RANGE = re.compile(r"\btu\b.*\bden\b")
EXCEPTION = re.compile(r"\b(?:mien giam|ngoai le|tuy theo|bo sung|dieu chinh|thay the|gia han|huy bo)\b")
REVISION = re.compile(r"\b(?:dieu chinh|thay the|gia han|huy bo|sua doi)\b")
VIETNAM_TIME = timezone(timedelta(hours=7))


@dataclass(frozen=True)
class Comparison:
    status: str
    citation: OfficialCitation
    fields: list[FieldComparison]
    amount: int | None = None
    rule_signature: tuple = ()
    requires_reconciliation: bool = False


def validate_quote(document, page, quote):
    return bool(quote and (page, quote) in document.passages)


def compare_document(claim, document):
    passages = [(page, raw, normalize_text(raw)) for page, raw in document.passages if raw]
    combined = " ".join(line for _, _, line in passages)
    if not claim.payment_type or claim.payment_type not in fee_types(combined):
        return None

    rows = [(page, raw, line) for page, raw, line in passages
            if amounts(raw) and FIXED.search(line)
            and (claim.payment_type in fee_types(line) or fee_types(combined) == [claim.payment_type])]
    scope_row = next(((page, raw, line) for page, raw, line in passages
                      if claim.payment_type in fee_types(line) and academic_year(line)), None)
    row = rows[0] if rows else scope_row
    if not row:
        row = next(item for item in passages if claim.payment_type in fee_types(item[2]))
    page, quote, line = row
    if not validate_quote(document, page, quote):
        return None

    year = academic_year(combined)
    term = semester(combined)
    group = target_group(combined)
    number_rows = [raw for _, raw, normalized in passages if re.match(
        r"^(?:so\s*:|quyet dinh so\b|noi dung chi tiet tai thong bao so\b)", normalized)]
    number = unique(n.upper() for raw in number_rows for n in NUMBER.findall(raw))
    published_at = unique(
        value for _, _, normalized in passages[:20]
        if re.match(r"^(?:tp\.? |thanh pho |ngay |noi dung chi tiet tai thong bao so\b|\d{1,2} thang )", normalized)
        for value in dates(normalized)
    )
    if number:
        numbered_date = unique(value for raw in number_rows for value in dates(normalize_text(raw)))
        published_at = numbered_date or published_at
    department = next((match.group(0) for _, raw, _ in passages
                       if (match := re.match(r"Phòng Kế hoạch\s*[-–]?\s*Tài chính\b", raw, re.I))), None)
    official_deadline = deadline(combined)
    method = payment_method(combined)
    id_key = hashlib.sha256(f"{document.url}:{document.content_hash}:{page}:{quote}".encode()).hexdigest()[:16]
    evidence_id = f"OBL_{id_key}"
    fee_passage = next((raw, index) for index, raw, normalized in passages
                       if claim.payment_type in fee_types(normalized))
    spans = [EvidenceSpan(field="payment_type", quoted_text=fee_passage[0], page_number=fee_passage[1])]
    if published_at:
        issued = next(((index, raw) for index, raw, text in passages[:20]
                       if published_at in dates(text)), None)
        if issued:
            spans.append(EvidenceSpan(field="published_at", page_number=issued[0], quoted_text=issued[1]))
    fields = [FieldComparison(field="payment_type", claimed_value=claim.payment_type,
                              official_value=claim.payment_type, status="MATCHED", evidence_ids=[evidence_id])]
    for name, actual, official, extract in (
        ("academic_year", claim.academic_year, year, academic_year),
        ("semester", claim.semester, term, semester),
        ("target_group", claim.target_group, group, target_group),
        ("document_reference", claim.document_reference and claim.document_reference.upper(), number,
         lambda text: unique(n.upper() for n in NUMBER.findall(text))),
        ("deadline", claim.deadline, official_deadline, deadline),
        ("payment_method", claim.payment_method, method, payment_method),
    ):
        snippet = next(((index, raw) for index, raw, text in passages if official is not None and extract(text) == official), None)
        if snippet:
            spans.append(EvidenceSpan(field=name, page_number=snippet[0], quoted_text=snippet[1]))
        status = "UNKNOWN"
        if official is not None and actual == official:
            status = "MATCHED"
        elif official is not None and actual is not None:
            status = "MISMATCHED"
        fields.append(FieldComparison(
            field=name, claimed_value=actual.isoformat() if name == "deadline" and actual else actual,
            official_value=official.isoformat() if name == "deadline" and official else official,
            status=status, evidence_ids=[evidence_id] if snippet else [],
        ))

    scope = {field.field: field.status for field in fields}
    row_values = {value for _, raw, _ in rows for value in amounts(raw)}
    fixed = unique(row_values)
    unit_price = bool(UNIT.search(combined) or "don gia" in combined)
    amount_range = len(rows) == 1 and len(row_values) == 2 and bool(RANGE.search(line))
    end_date = official_deadline
    distinct_fee = len(fee_types(combined)) > 1
    explicit_scope = bool(year and term and group and all(
        scope[field] == "MATCHED" for field in ("academic_year", "semester", "target_group")
    ))
    exact_reference = not claim.document_reference or scope["document_reference"] == "MATCHED"
    status, relevance, reason = ("OFFICIAL_NOTICE_PARTIAL_MATCH", "RELATED_DOCUMENT",
                                "Thông báo có đề cập khoản thu. Cần thêm bằng chứng áp dụng.")
    official_amount = None
    amount_status = "UNKNOWN"
    if claim.academic_year and year and claim.academic_year != year:
        status = "NOTICE_OUTDATED" if year < claim.academic_year else "DOCUMENT_APPLICABILITY_UNKNOWN"
        relevance = "OUTDATED_DOCUMENT" if status == "NOTICE_OUTDATED" else relevance
        reason = "Tài liệu áp dụng cho năm học khác."
    elif not explicit_scope or not exact_reference:
        status = "DOCUMENT_APPLICABILITY_UNKNOWN"
        reason = "Chưa xác nhận cùng năm học, học kỳ, đối tượng hoặc số văn bản."
    elif end_date and end_date < document.retrieved_at.astimezone(VIETNAM_TIME).date():
        status, relevance, reason = "NOTICE_OUTDATED", "OUTDATED_DOCUMENT", "Hạn nộp công bố đã qua."
    elif unit_price or claim.multiple_components or distinct_fee:
        status = "PERSONAL_AMOUNT_UNVERIFIED"
        reason = "Cần hóa đơn cá nhân, số tín chỉ hoặc chi tiết từng khoản để đối chiếu tổng tiền."
    elif EXCEPTION.search(combined):
        reason = "Tài liệu có điều kiện, ngoại lệ hoặc điều chỉnh cần đối chiếu thêm."
    elif not document.text_complete:
        reason = "Chỉ đọc được một phần tài liệu. Cần kiểm tra bản đầy đủ."
    elif scope["deadline"] == "MISMATCHED":
        reason = "Hạn nộp trong yêu cầu khác tài liệu. Cần xác nhận lịch thu đang áp dụng."
    elif amount_range:
        amount_status = "PARTIAL_MATCH" if claim.amount and min(row_values) <= claim.amount <= max(row_values) else "UNKNOWN"
        status = "PERSONAL_AMOUNT_UNVERIFIED"
        reason = "Thông báo công bố một khoảng giá. Cần xác minh mức áp dụng riêng."
    elif claim.amount is not None and fixed is not None and len(amounts(quote)) == 1:
        official_amount = fixed
        spans.append(EvidenceSpan(field="amount", page_number=page, quoted_text=quote))
        if fixed != claim.amount:
            status, relevance, reason = ("OFFICIAL_NOTICE_CONFLICT", "CONFLICTING_EVIDENCE",
                                         "Số tiền yêu cầu khác mức thu cố định trong thông báo áp dụng.")
            amount_status = "MISMATCHED"
        elif claim.personal_reference_present:
            status = "PERSONAL_AMOUNT_UNVERIFIED"
            reason = "Mức thu công bố khớp. Cần kiểm tra hóa đơn hoặc nghĩa vụ cá nhân trên cổng sinh viên."
            amount_status = "MATCHED"
        elif (claim.deadline and scope["deadline"] != "MATCHED"
              or claim.payment_method and scope["payment_method"] != "MATCHED"):
            reason = "Số tiền khớp. Hạn nộp hoặc phương thức thanh toán cần thêm bằng chứng."
            amount_status = "MATCHED"
        else:
            status, relevance, reason = ("OFFICIAL_NOTICE_MATCHED", "SUPPORTING_EVIDENCE",
                                         "Mức thu cố định khớp với thông báo cùng phạm vi áp dụng.")
            amount_status = "MATCHED"
    fields.append(FieldComparison(field="amount", claimed_value=claim.amount, official_value=official_amount,
                                  status=amount_status, evidence_ids=[evidence_id] if official_amount else []))
    citation = OfficialCitation(
        citation_id=evidence_id, document_id=document.content_hash, title=document.title, document_number=number,
        published_at=published_at, issuing_department=department, source_url=document.url,
        attachment_url=document.url if document.parent_url else None,
        notice_url=document.parent_url,
        page_number=page, quoted_text=quote, retrieved_at=document.retrieved_at,
        source_validation_status="SYNTHETIC_TEST_FIXTURE" if document.synthetic else "OFFICIAL",
        relevance_status=relevance, reason=reason,
        supported_fields=[field.field for field in fields if field.status == "MATCHED"],
        conflicting_fields=["amount"] if amount_status == "MISMATCHED" else [], evidence_spans=spans,
    )
    signature = (fixed, official_deadline, method) if official_amount is not None else ()
    return Comparison(status, citation, fields, official_amount, signature,
                      requires_reconciliation=explicit_scope and bool(REVISION.search(combined)))
