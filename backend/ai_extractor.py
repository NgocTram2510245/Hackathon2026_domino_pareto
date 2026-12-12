"""Extract explicit tuition claims and keep only values supported by page quotes."""

import re
import unicodedata
from dataclasses import dataclass
from typing import Callable, Literal

from backend.knowledge_base import University, find_bank
from backend.llm_provider import extract_with_gemini
from backend.schemas import PaymentContext

ACCOUNT = re.compile(
    r"\b(?:số\s+tài\s+khoản|tài\s+khoản|STK)\b"
    r"(?:\s+(?:thụ\s+hưởng|nhận(?:\s+tiền)?|trong\s+định\s+dạng\s+Viet\s*QR))?"
    r"\s*[:：]?\s*((?-i:(?=[A-Z0-9]*\d)[A-Z0-9]{5,19}))(?![\w-])",
    re.I,
)
BIN = re.compile(r"\b(?:mã\s+)?BIN\b\s*[:：]?\s*(?:[A-Z0-9_-]{2,30}\s*/\s*)?([0-9]{6})(?![\w-])", re.I)
AMOUNT = re.compile(
    r"(?:(?<![\d.,])(?P<negative>[-−﹣－][^\S\r\n]*)|(?<![\w.,−﹣－-]))"
    r"(?P<digits>[0-9]{1,3}(?P<sep>[., \u00a0])[0-9]{3}(?:(?P=sep)[0-9]{3})*|[0-9]+)"
    r"\s*(?:VNĐ|VND|đồng|₫|đ)(?!\w)",
    re.I,
)
TUITION = re.compile(
    r"(?<!không )(?<!chưa )\b(?:đóng|nộp|thanh\s+toán|hoàn\s+tất)\s+(?:tiền\s+|khoản\s+)?học\s+phí\b",
    re.I,
)
BANK = re.compile(r"\bngân\s+hàng\s*[:：]\s*([^\r\n,;.!?]{2,80})", re.I)
RECIPIENT = re.compile(r"\b(?:người\s+nhận|người\s+thụ\s+hưởng|chủ\s+tài\s+khoản)\s*[:：]\s*([^\r\n,;.!?]{2,100})", re.I)
LOCAL_REFERENCES = {
    "student_id": re.compile(
        r"\b(?:MSSV|MSV|mã\s+sinh\s+viên)(?:\s+(?:thử\s+nghiệm|mẫu|demo))?\s*[:：]?\s*"
        r"((?-i:(?=[A-Z0-9_-]*\d)[A-Z0-9][A-Z0-9_-]{2,39}))(?![\w-])",
        re.I,
    ),
    "invoice_reference": re.compile(r"\b(?:mã\s+)?hóa\s+đơn\s*[:：]?\s*([A-Z0-9][A-Z0-9_-]{2,39})(?![\w-])", re.I),
    "payment_reference": re.compile(
        r"\b(?:mã|số)\s+(?:tham\s+chiếu(?:\s+thanh\s+toán)?|giao\s+dịch(?:\s+(?:demo|thử\s+nghiệm))?)"
        r"\s*[:：]?\s*([A-Z0-9][A-Z0-9_-]{2,39})(?![\w-])",
        re.I,
    ),
    "description": re.compile(
        r"\bnội\s+dung\s+(?:chuyển\s+khoản\s*[:：]\s*|(?:chuyển\s+khoản|thanh\s+toán)\s*\n\s*\n\s*)"
        r"([^\r\n,;.!?]{1,120})",
        re.I,
    ),
}
METHODS = {
    "VIETQR": re.compile(r"\bViet\s*QR\b", re.I),
    "BANK_TRANSFER": re.compile(r"\bchuyển\s+khoản(?:\s+thủ\s+công|\s+trực\s+tiếp)?\b", re.I),
    "PAYMENT_URL": re.compile(r"\b(?:liên\s+kết|link|cổng)\s+(?:thanh\s+toán|học\s+phí)\b", re.I),
}
DIRECT_TRANSFER = re.compile(
    r"\b(?:yêu\s+cầu|vui\s+lòng|hãy|bắt\s+buộc|phải)\s+"
    r"(?:(?:đóng|nộp|thanh\s+toán)\s+học\s+phí\s+bằng\s+)?"
    r"chuyển\s+khoản\s+(?:trực\s+tiếp\s+)?(?:bên\s+)?ngoài\s+cổng\b",
    re.I,
)
TRANSFER_WARNING = re.compile(r"\b(?:không|cảnh\s+báo|lừa\s+đảo|mạo\s+danh|tin\s+giả)\b", re.I)
TEXT_QUOTE_PATTERNS = {
    "bank": re.compile(r"\b(?:ngân\s+hàng\s+nhận(?:\s+tiền)?|ngân\s+hàng)\s+(?:là\s*)?[:：]?\s*([^\r\n,;.!?]+)", re.I),
    "recipient": re.compile(r"\b(?:bên\s+thụ\s+hưởng|đơn\s+vị\s+nhận\s+tiền)\s*(?:là\s*)?[:：]?\s*([^\r\n,;.!?]+)", re.I),
}
MULTIPLE_PAYMENTS = re.compile(r"\b(?:hai|ba|bốn|nhiều|[2-9][0-9]*)\s+khoản\s+(?:thu|học\s+phí)\b", re.I)
PAYMENT_PERIOD = re.compile(r"\b(?:học\s+kỳ|đợt)\s+([0-9]+|i{1,3})\b", re.I)
PAYMENT_QR = re.compile(r"\b(?:viet\s*qr|qr)\b", re.I)
PAYMENT_INSTRUCTION = re.compile(r"\b(?:bằng|qua|quét|sử\s+dụng|theo)\b", re.I)
QR_NOTE_BOUNDARY = re.compile(r"[!?;]|\.(?=\s|$)|\n[^\S\n]*\n")
QR_EXCLUSION = re.compile(
    r"\b(?:minh hoa|dung thu|(?:bieu mau|giao dich|sinh vien|hoa don|khoan thu|khoan thanh toan) khac|"
    r"khong (?:lien quan|thuoc|danh cho|dung|quet|su dung|phai))\b"
)
QR_SAMPLE_OR_MULTIPLE = re.compile(
    r"\b(?:viet\s*qr|qr) mau\b|\b(?:mau|vi du) (?:ma )?(?:viet\s*qr|qr)\b|"
    r"\b(?:hai|ba|bon|nhieu|[2-9]|[1-9][0-9]+) (?:ma )?(?:viet\s*qr|qr)\b"
)

Claim = str | int
Claims = dict[str, dict[Claim, str]]


@dataclass(frozen=True)
class Extraction:
    context: PaymentContext
    source: Literal["llm", "fallback"] | None
    same_payment_request: bool = False
    allow_identifier_pairing: bool = False
    nonpositive_amount: bool = False


def _page_claims(text: str) -> Claims:
    patterns = {"account": ACCOUNT, "bank_bin": BIN, "bank": BANK, "recipient": RECIPIENT, **LOCAL_REFERENCES}
    claims = {
        field: {match[1].strip(): match[0] for match in pattern.finditer(text)}
        for field, pattern in patterns.items()
    }
    for field, pattern in TEXT_QUOTE_PATTERNS.items():
        if not claims[field]:
            claims[field] = {match[1].strip(): match[0] for match in pattern.finditer(text)}
    amounts = {}
    for match in AMOUNT.finditer(text):
        digits = re.sub(r"[^0-9]", "", match["digits"])
        if len(digits) <= 15:
            value = int(digits)
            amounts[-value if match["negative"] else value] = match[0]
    claims["amount"] = amounts
    tuition = TUITION.search(text)
    if tuition:
        claims["action"] = {"PAY_TUITION": tuition[0]}
        claims["purpose"] = {"TUITION": tuition[0]}
    for method, pattern in METHODS.items():
        if match := pattern.search(text):
            claims.setdefault("method", {})[method] = match[0]
    for sentence in re.split(r"(?<=[.!?;])\s+|\n", text):
        flow = DIRECT_TRANSFER.search(sentence)
        if flow and not TRANSFER_WARNING.search(sentence):
            claims["payment_flow"] = {"DIRECT_OUTSIDE_PORTAL": flow[0]}
            break
    return claims


def _carries_payment_details(passage: str) -> bool:
    # Menu items and headings such as "Hướng dẫn đóng học phí" mention tuition
    # without a destination, so they cannot compete with the actual request.
    return bool(
        PAYMENT_QR.search(passage) or AMOUNT.search(passage) or ACCOUNT.search(passage)
        or BIN.search(passage) or any(pattern.search(passage) for pattern in METHODS.values())
    )


def _fold_name(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", value.casefold().replace("đ", "d"))
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def _has_qr_exclusion(page_text: str, *, include_ambiguity: bool = True) -> bool:
    # A colon or a wrapped line can separate a caption from its QR label.
    for note in QR_NOTE_BOUNDARY.split(page_text.replace("\r\n", "\n").replace("\r", "\n")):
        folded = " ".join(_fold_name(note).split())
        if PAYMENT_QR.search(folded) and (QR_EXCLUSION.search(folded)
                                         or (include_ambiguity and QR_SAMPLE_OR_MULTIPLE.search(folded))):
            return True
    return False


def _school_mentions(text: str, schools: list[University]) -> dict[str, tuple[University, str]]:
    # Match normalized aliases while taking the quote from the original page.
    normalized_parts = [_fold_name(char) for char in text]
    normalized_text = "".join(normalized_parts)
    offsets = [index for index, part in enumerate(normalized_parts) for _ in part]
    offsets.append(len(text))
    mentions = {}
    for school in schools:
        for name in sorted([school.name, *school.aliases], key=len, reverse=True):
            pattern = r"(?<!\w)" + r"\s+".join(re.escape(word) for word in _fold_name(name).split()) + r"(?!\w)"
            if match := re.search(pattern, normalized_text):
                mentions[school.id] = (school, text[offsets[match.start()]:offsets[match.end()]])
                break
    return mentions


LLM_FIELDS = frozenset({"university_name", "action", "purpose", "method", "payment_flow", "bank"})
LLM_MAX_CONTEXT_CHARS = 2500
LLM_TUITION_CUE = re.compile(
    r"\b(?:hoc phi|le phi|tien hoc|nghia vu tai chinh|khoan thu|nhap hoc|tin chi)\b"
)
LLM_NEGATED_ACTION = re.compile(
    r"\b(?:khong (?:dong|nop|thu|thanh toan|yeu cau)|chua (?:dong|nop|thu|thanh toan)|"
    r"canh bao|lua dao|mao danh|tin gia)\b"
)
LLM_METHOD_CUES = {
    "VIETQR": re.compile(r"\b(?:viet\s*qr|qr|quet ma|ma thanh toan|napas)\b"),
    "BANK_TRANSFER": re.compile(r"\b(?:chuyen khoan|chuyen tien|so tai khoan|tai khoan|stk|ngan hang)\b"),
    "PAYMENT_URL": re.compile(r"\b(?:cong|link|lien ket|duong dan|trang thanh toan|website|truy cap|https?)\b"),
}
LLM_DIRECT_FLOW_CUE = re.compile(
    r"\b(?:ngoai cong|khong (?:can )?(?:qua|dang nhap) cong|chuyen (?:khoan |tien )?(?:thang|truc tiep))\b"
)
LLM_FLOW_WARNING = re.compile(
    r"\b(?:canh bao|lua dao|mao danh|tin gia|khong thanh toan|khong chuyen|tuyet doi khong)\b"
)
LLM_SCHOOL_CUE = re.compile(
    r"\b(?:dai hoc|dh|hoc vien|cao dang|university|institute|college)\b"
)

PII_URL_QUERY = re.compile(r"(https?://[^\s?#]+)[?#][^\s]*", re.I)
PII_URL_STUDENT_SEGMENT = re.compile(r"(/(?:student|sinh-vien|sv|user|bill|invoice)/)([^/\s?#]+)", re.I)
PII_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PII_SECRET = re.compile(
    r"\b(cookie|token|session|bearer|authorization|password|mật\s+khẩu|otp)\b(\s*[:=]\s*|\s+)([^\s,;.!?]+)",
    re.I,
)
PII_PERSON_NAME = re.compile(
    r"\b(họ\s+và\s+tên|họ\s+tên|tên\s+sinh\s+viên)\b(\s*[:：]\s*|\s*\n\s*\n\s*|\s+)([^\r\n,;.!?]{2,80})",
    re.I,
)
PII_LABELED_ACCOUNT = re.compile(
    r"(\b(?:số\s+tài\s+khoản|tài\s+khoản|STK)\b"
    r"(?:\s+(?:thụ\s+hưởng|nhận(?:\s+tiền)?|trong\s+định\s+dạng\s+Viet\s*QR))?\s*[:：]?\s*)"
    r"((?=[A-Z0-9-]*\d)[A-Z0-9][A-Z0-9-]{3,23})(?![\w-])",
    re.I,
)
PII_LABELED_RECIPIENT = re.compile(
    r"(\b(?:người\s+nhận|người\s+thụ\s+hưởng|chủ\s+tài\s+khoản|tên\s+đơn\s+vị\s+thụ\s+hưởng|"
    r"bên\s+thụ\s+hưởng|đơn\s+vị\s+nhận\s+tiền)\b(?:\s+là)?\s*(?:[:：]\s*|\n\s*\n\s*|\s+))"
    r"([^\r\n,;.!?]{2,100})",
    re.I,
)
PII_LABELED_PHONE = re.compile(
    r"(\b(?:SĐT|số\s+điện\s+thoại|điện\s+thoại|hotline|tel|phone)\b\s*[:：]?\s*)"
    r"(\+?[0-9](?:[0-9.\-\s]{6,14}[0-9]))",
    re.I,
)
PII_RAW_DIGITS = re.compile(r"(?<![\w./-])(?:\+84|0)[0-9]{8,11}(?![\w.-])|\b[0-9]{8,19}\b(?!\s*(?:VNĐ|VND|đồng|₫|đ)\b)", re.I)


def _redact_match_value(pattern: re.Pattern[str], text: str, group: int = 1) -> str:
    def _replace(match: re.Match[str]) -> str:
        start, end = match.span(group)
        offset = match.start()
        return match.group(0)[:start - offset] + "[REDACTED]" + match.group(0)[end - offset:]

    return pattern.sub(_replace, text)


def _provider_context(page_text: str, claims: Claims, mentions: dict[str, tuple[University, str]]) -> str:
    """Redact personal identifiers, accounts and secrets locally before calling Gemini."""
    sanitized = PII_URL_QUERY.sub(r"\1", page_text)
    sanitized = PII_URL_STUDENT_SEGMENT.sub(r"\1[REDACTED]", sanitized)
    sanitized = PII_EMAIL.sub("[EMAIL]", sanitized)
    sanitized = PII_SECRET.sub(r"\1\2[REDACTED]", sanitized)
    sanitized = PII_PERSON_NAME.sub(r"\1\2[REDACTED]", sanitized)
    for pattern in LOCAL_REFERENCES.values():
        sanitized = _redact_match_value(pattern, sanitized, group=1)
    sanitized = PII_LABELED_ACCOUNT.sub(r"\1[REDACTED]", sanitized)
    sanitized = PII_LABELED_RECIPIENT.sub(r"\1[REDACTED]", sanitized)
    sanitized = PII_LABELED_PHONE.sub(r"\1[REDACTED]", sanitized)
    sanitized = PII_RAW_DIGITS.sub("[REDACTED]", sanitized)
    return sanitized.strip()[:LLM_MAX_CONTEXT_CHARS]


def _guard_claims(
    raw: dict,
    sanitized_text: str,
    original_text: str,
    schools: list[University],
) -> dict[str, tuple[Claim, str]]:
    """Keep only LLM claims grounded by a verbatim quote in both sanitized and original text."""
    grounded: dict[str, tuple[Claim, str]] = {}
    known_school_names = {
        " ".join(_fold_name(name).split())
        for school in schools
        for name in (school.name, *school.aliases)
    }
    for field, quote in raw.get("evidence_quotes", {}).items():
        if field not in LLM_FIELDS:
            continue
        value = raw.get(field)
        if not isinstance(quote, str) or not quote.strip() or len(quote) > 300:
            continue
        if "[REDACTED]" in quote or "[EMAIL]" in quote:
            continue
        if quote not in sanitized_text or quote not in original_text:
            continue
        if not isinstance(value, str) or not value.strip():
            continue
        value = value.strip()
        folded_quote = " ".join(_fold_name(quote).split())
        folded_value = " ".join(_fold_name(value).split())

        if field == "action":
            if value == "PAY_TUITION" and LLM_TUITION_CUE.search(folded_quote) and not LLM_NEGATED_ACTION.search(folded_quote):
                grounded[field] = (value, quote)
        elif field == "purpose":
            if value == "TUITION" and LLM_TUITION_CUE.search(folded_quote) and not LLM_NEGATED_ACTION.search(folded_quote):
                grounded[field] = (value, quote)
        elif field == "method":
            if value == "URL":
                value = "PAYMENT_URL"
            cue = LLM_METHOD_CUES.get(value)
            if cue and cue.search(folded_quote):
                grounded[field] = (value, quote)
        elif field == "payment_flow":
            if (
                value == "DIRECT_OUTSIDE_PORTAL"
                and LLM_DIRECT_FLOW_CUE.search(folded_quote)
                and not LLM_FLOW_WARNING.search(folded_quote)
            ):
                grounded[field] = (value, quote)
        elif field == "university_name":
            if (
                3 <= len(value) <= 150
                and folded_value in folded_quote
                and (folded_value in known_school_names or LLM_SCHOOL_CUE.search(folded_value))
            ):
                grounded[field] = (value, quote)
        elif field == "bank":
            if 2 <= len(value) <= 80 and folded_value in folded_quote and find_bank(value) is not None:
                grounded[field] = (value, quote)
    return grounded


def _match_school_by_name(name: str, schools: list[University]) -> University | None:
    folded = " ".join(_fold_name(name).split())
    matches = [
        school for school in schools
        if any(" ".join(_fold_name(alias).split()) == folded for alias in (school.name, *school.aliases))
    ]
    return matches[0] if len(matches) == 1 else None


def extract_payment_context(
    page_text: str | None, schools: list[University], *,
    use_model: bool = True, provider: Callable[[str], dict | None] | None = None,
) -> Extraction:
    if not page_text or not page_text.strip():
        return Extraction(PaymentContext(), None)

    deterministic = _page_claims(page_text)
    mentions = _school_mentions(page_text, schools)
    try:
        provider_text = _provider_context(page_text, deterministic, mentions) if use_model else ""
    except Exception:  # Keep raw content local if minimization fails.
        provider_text = ""
    raw = (provider or extract_with_gemini)(provider_text) if provider_text else None
    grounded = _guard_claims(raw, provider_text, page_text, schools) if raw else {}
    values: dict[str, Claim] = {}
    quotes: dict[str, str] = {}
    used_llm = False
    nonpositive_amount = any(amount <= 0 for amount in deterministic["amount"])
    for field, choices in deterministic.items():
        if len(choices) == 1 and (field != "amount" or not nonpositive_amount):
            det_value, det_quote = next(iter(choices.items()))
            if field in grounded and grounded[field][0] == det_value:
                values[field], quotes[field] = grounded[field]
                used_llm = True
            else:
                values[field], quotes[field] = det_value, det_quote

    # Let Gemini supply grounded semantic claims when local regex did not resolve them.
    for field in ("action", "purpose", "method", "payment_flow", "bank"):
        if field in values or field not in grounded:
            continue
        if field != "method" and len(deterministic.get(field, {})) > 1:
            continue
        values[field], quotes[field] = grounded[field]
        used_llm = True

    if len(mentions) == 1:
        school, quote = next(iter(mentions.values()))
        values.update(university_id=school.id, university_name=quote)
        quotes.update(university_id=quote, university_name=quote)
        if "university_name" in grounded:
            name, name_quote = grounded["university_name"]
            known_names = {
                " ".join(_fold_name(item).split()) for item in (school.name, *school.aliases)
            }
            if " ".join(_fold_name(name).split()) in known_names:
                values["university_name"], quotes["university_name"] = name, name_quote
                used_llm = True
    elif not mentions and "university_name" in grounded:
        name, quote = grounded["university_name"]
        matched_school = _match_school_by_name(name, schools)
        if matched_school is not None:
            values.update(university_id=matched_school.id, university_name=name)
            quotes.update(university_id=quote, university_name=quote)
        else:
            values["university_name"], quotes["university_name"] = name, quote
        used_llm = True

    context = PaymentContext(**values, evidence_quotes=quotes)
    period_labels = {match[1].casefold() for match in PAYMENT_PERIOD.finditer(page_text)}
    passages = [passage for passage in re.split(r"(?<=[.!?])\s+|\n\s*\n", page_text) if passage.strip()]
    mentions_tuition = [passage for passage in passages if TUITION.search(passage)]
    llm_tuition_mode = False
    if not mentions_tuition and context.action == "PAY_TUITION" and quotes.get("action"):
        action_quote = quotes["action"]
        mentions_tuition = [passage for passage in passages if action_quote in passage]
        llm_tuition_mode = bool(mentions_tuition)

    # Menu labels do not compete with a request that carries payment details. A page whose
    # only tuition mention is a bare sentence keeps that sentence as its request.
    tuition_passages = [item for item in mentions_tuition if _carries_payment_details(item)] or mentions_tuition
    single_request_in_passage = (
        len(tuition_passages) == 1
        and (llm_tuition_mode or len(TUITION.findall(tuition_passages[0])) == 1)
    )
    unambiguous = bool(
        context.action and context.method and single_request_in_passage
        and not MULTIPLE_PAYMENTS.search(page_text) and len(period_labels) <= 1
        and not _has_qr_exclusion(page_text)
        and all(len(deterministic.get(field, {})) <= 1 for field in ("account", "amount", "bank_bin", *LOCAL_REFERENCES))
    )
    paired = False
    if unambiguous:
        passage = tuition_passages[0]
        if not llm_tuition_mode:
            instruction = passage[TUITION.search(passage).end():]
            paired = bool(PAYMENT_INSTRUCTION.search(instruction) and PAYMENT_QR.search(instruction)
                          and METHODS[context.method].search(instruction))
        method_quote = quotes.get("method", "")
        if not paired and (llm_tuition_mode or "method" in grounded) and context.method == "VIETQR":
            qr_signal = f"{passage}\n{method_quote}"
            paired = bool(PAYMENT_INSTRUCTION.search(qr_signal) and PAYMENT_QR.search(qr_signal))
    return Extraction(context, "llm" if used_llm else "fallback", paired, unambiguous, nonpositive_amount)
