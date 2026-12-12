"""Extract explicit tuition claims and keep only values supported by page quotes."""

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal

from backend.knowledge_base import University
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
    r"(?<![\w.,])([0-9]{1,3}(?P<sep>[., \u00a0])[0-9]{3}(?:(?P=sep)[0-9]{3})*|[0-9]+)"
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


def _page_claims(text: str) -> Claims:
    patterns = {"account": ACCOUNT, "bank_bin": BIN, "bank": BANK, "recipient": RECIPIENT, **LOCAL_REFERENCES}
    claims = {
        field: {match[1].strip(): match[0] for match in pattern.finditer(text)}
        for field, pattern in patterns.items()
    }
    for field, pattern in TEXT_QUOTE_PATTERNS.items():
        if not claims[field]:
            claims[field] = {match[1].strip(): match[0] for match in pattern.finditer(text)}
    claims["amount"] = {
        int(re.sub(r"[^0-9]", "", match[1])): match[0]
        for match in AMOUNT.finditer(text) if len(re.sub(r"[^0-9]", "", match[1])) <= 15
    }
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


def _has_qr_exclusion(page_text: str) -> bool:
    # A colon or a wrapped line can separate a caption from its QR label.
    for note in QR_NOTE_BOUNDARY.split(page_text.replace("\r\n", "\n").replace("\r", "\n")):
        folded = " ".join(_fold_name(note).split())
        if PAYMENT_QR.search(folded) and (QR_EXCLUSION.search(folded) or QR_SAMPLE_OR_MULTIPLE.search(folded)):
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


def _guard_claims(raw: dict, text: str, deterministic: Claims) -> dict[str, tuple[Claim, str]]:
    grounded = {}
    for field, quote in raw.get("evidence_quotes", {}).items():
        value = raw.get(field)
        if not isinstance(quote, str) or not quote.strip() or len(quote) > 500 or quote not in text:
            continue
        if field == "university_name":
            if isinstance(value, str) and 3 <= len(value) <= 150 and value in quote:
                grounded[field] = (value, quote)
            continue
        if field == "method" and value == "URL":
            value = "PAYMENT_URL"
        expected_type = int if field == "amount" else str
        if type(value) is not expected_type:
            continue
        candidates = deterministic.get(field, {})
        supported = _page_claims(quote).get(field, {})
        if len(candidates) == 1 and value in candidates and set(supported) == {value}:
            grounded[field] = (value, quote)
        elif not candidates and field in TEXT_QUOTE_PATTERNS:
            mentioned = {match[1].strip() for match in TEXT_QUOTE_PATTERNS[field].finditer(text)}
            matches = {match[1].strip() for match in TEXT_QUOTE_PATTERNS[field].finditer(quote)}
            if mentioned == matches == {value}:
                grounded[field] = (value, quote)
    return grounded


def _provider_context(claims: Claims, mentions: dict[str, tuple[University, str]]) -> str:
    # Only local matches of fixed tuition phrases and known school aliases leave the process.
    phrases = [next(iter(mentions.values()))[1]] if len(mentions) == 1 else []
    for field in ("action", "purpose", "method", "payment_flow"):
        phrases.extend(claims.get(field, {}).values())
    return "\n".join(dict.fromkeys(phrases))[:512]


def extract_payment_context(page_text: str | None, schools: list[University]) -> Extraction:
    if not page_text or not page_text.strip():
        return Extraction(PaymentContext(), None)

    deterministic = _page_claims(page_text)
    mentions = _school_mentions(page_text, schools)
    try:
        provider_text = _provider_context(deterministic, mentions)
    except Exception:  # Keep raw content local if minimization fails.
        provider_text = ""
    raw = extract_with_gemini(provider_text) if provider_text else None
    grounded = _guard_claims(raw, provider_text, deterministic) if raw else {}
    values = {}
    quotes = {}
    used_llm = False
    for field, choices in deterministic.items():
        if len(choices) == 1:
            value, quote = grounded.get(field) or next(iter(choices.items()))
            values[field], quotes[field] = value, quote
            used_llm |= field in grounded
    for field in (TEXT_QUOTE_PATTERNS.keys() & grounded.keys()) - values.keys():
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
        if re.match(r"^(?:Trường\s+)?Đại\s+học\b", name, re.I):
            values["university_name"], quotes["university_name"] = name, quote
            used_llm = True

    context = PaymentContext(**values, evidence_quotes=quotes)
    period_labels = {match[1].casefold() for match in PAYMENT_PERIOD.finditer(page_text)}
    mentions_tuition = [
        passage for passage in re.split(r"(?<=[.!?])\s+|\n\s*\n", page_text) if TUITION.search(passage)
    ]
    # Menu labels do not compete with a request that carries payment details. A page whose
    # only tuition mention is a bare sentence keeps that sentence as its request.
    tuition_passages = [item for item in mentions_tuition if _carries_payment_details(item)] or mentions_tuition
    unambiguous = bool(
        context.action and context.method and len(tuition_passages) == 1
        and len(TUITION.findall(tuition_passages[0])) == 1
        and not MULTIPLE_PAYMENTS.search(page_text) and len(period_labels) <= 1
        and not _has_qr_exclusion(page_text)
        and all(len(deterministic.get(field, {})) <= 1 for field in ("account", "amount", "bank_bin", *LOCAL_REFERENCES))
    )
    paired = False
    if unambiguous:
        passage = tuition_passages[0]
        instruction = passage[TUITION.search(passage).end():]
        paired = bool(PAYMENT_INSTRUCTION.search(instruction) and PAYMENT_QR.search(instruction)
                      and METHODS[context.method].search(instruction))
    return Extraction(context, "llm" if used_llm else "fallback", paired, unambiguous)
