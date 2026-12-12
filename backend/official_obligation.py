"""Search verified university catalogs and compare retrieved payment notices."""

import os
from dataclasses import replace
from datetime import datetime, timezone
from threading import Lock
from time import monotonic
from urllib.parse import unquote, urlsplit

from backend.obligation_claim import FEES, normalize_text
from backend.obligation_matching import compare_document
from backend.obligation_models import ObligationResult, SourceCheck
from backend.official_documents import allowed_url, fetch_document, same_page, source_registry

_cache = {}
_cache_lock = Lock()
_definitive = {"OFFICIAL_NOTICE_MATCHED", "OFFICIAL_NOTICE_CONFLICT"}


def bounded_setting(name, default, low, high):
    try:
        return max(low, min(high, int(os.getenv(name, default))))
    except ValueError:
        return default


def query_terms(claim):
    terms = FEES.get(claim.payment_type, ())
    if not terms:
        return []
    scope = " ".join(filter(None, (claim.academic_year, f"học kỳ {claim.semester}" if claim.semester else None)))
    # Only server-owned fee terms and normalized academic parameters enter discovery.
    variants = [f"thông báo {terms[0]} {scope}".strip(), f"{terms[0]} {claim.academic_year or ''}".strip(), *terms]
    return list(dict.fromkeys(variants))


def relevance(value, query):
    text = normalize_text(unquote(value).replace("-", " "))
    tokens = set(normalize_text(query.replace("-", " ")).split())
    return len(tokens.intersection(text.split()))


def _retrieve(url, hosts, scanned, end, max_bytes, ttl, online):
    if not allowed_url(url, hosts) or same_page(url, scanned):
        return None, SourceCheck(url=url, status="SOURCE_REJECTED")
    with _cache_lock:
        record = _cache.get(url)
        if record and monotonic() - record[0] < ttl:
            doc = record[1]
            if allowed_url(doc.url, hosts) and not same_page(doc.url, scanned):
                return doc, SourceCheck(url=doc.url, status="CACHE_HIT")
            return None, SourceCheck(url=url, status="SOURCE_REJECTED")
    if not online:
        return None, None
    document, check = fetch_document(url, hosts, scanned, end, max_bytes)
    if document:
        with _cache_lock:
            if len(_cache) >= 32:
                _cache.pop(next(iter(_cache)))
            _cache[url] = (monotonic(), document)
    return document, check


def _finish(result, comparisons):
    if not comparisons:
        return
    by_url = {item.citation.source_url: item.citation for item in comparisons if item.citation.source_url}
    for item in comparisons:
        citation = item.citation
        notice = by_url.get(citation.notice_url)
        if (not citation.published_at and citation.document_number and notice
                and notice.document_number == citation.document_number and notice.published_at):
            citation.published_at = notice.published_at
            citation.evidence_spans.extend(
                span.model_copy(update={"source_url": notice.source_url})
                for span in notice.evidence_spans if span.field == "published_at"
            )
    attached_notices = {(item.citation.notice_url, item.citation.document_number)
                        for item in comparisons if item.citation.page_number
                        and item.citation.notice_url and item.citation.document_number}
    comparisons = [item for item in comparisons
                   if (item.citation.source_url, item.citation.document_number) not in attached_notices]
    signatures = {item.rule_signature for item in comparisons if item.rule_signature}
    if len(signatures) > 1 or signatures and any(item.requires_reconciliation for item in comparisons):
        result.status = "OFFICIAL_DOCUMENT_CONFLICT"
        result.message = "Các văn bản có khác biệt hoặc điều chỉnh. Cần xác nhận quy định đang áp dụng."
        result.official_citations = [
            item.citation.model_copy(update={"relevance_status": "RELATED_DOCUMENT",
                                            "conflicting_fields": [], "reason": result.message})
            if item.rule_signature else item.citation for item in comparisons
        ]
        return
    priority = ("OFFICIAL_NOTICE_CONFLICT", "OFFICIAL_NOTICE_MATCHED", "PERSONAL_AMOUNT_UNVERIFIED",
                "OFFICIAL_NOTICE_PARTIAL_MATCH", "DOCUMENT_APPLICABILITY_UNKNOWN", "NOTICE_OUTDATED")
    def rank(item):
        scope_matches = sum(field.status == "MATCHED" for field in item.fields
                            if field.field in {"academic_year", "semester", "target_group"})
        return (item.status not in _definitive, -scope_matches, priority.index(item.status),
                item.citation.page_number is None)

    best = min(comparisons, key=rank)
    result.status = best.status
    result.message = best.citation.reason
    result.official_amount = best.amount
    result.material_conflict = best.status == "OFFICIAL_NOTICE_CONFLICT"
    if best.amount is not None and result.claimed_amount is not None:
        result.difference_amount = result.claimed_amount - best.amount
    result.field_comparisons = best.fields
    result.official_citations = [best.citation, *(item.citation for item in comparisons if item is not best)]


def verify_obligation(claim, scanned, mode, time_budget):
    result = ObligationResult(
        status="OFFICIAL_NOTICE_NOT_FOUND", claim=claim, claimed_amount=claim.amount,
        verified_at=datetime.now(timezone.utc),
        message="Chưa tìm thấy thông báo phù hợp trong phạm vi đã kiểm tra. Hãy đối chiếu trên cổng sinh viên.",
    )
    if not claim.payment_requested:
        result.status = "NOT_APPLICABLE"
        result.message = ""
        return result
    # The simulator uses its own QR/destination registry. Public policy is
    # always read from the real institution's allowlisted sources.
    university_id = "HCMUTE" if mode == "demo" and claim.university_id == "DEMO-UTE" else claim.university_id
    source = source_registry().get(university_id)
    if not source:
        result.status = "OFFICIAL_SOURCE_UNAVAILABLE"
        result.message = "Chưa xác định được nguồn công khai đã xác minh cho trường trong yêu cầu."
        return result

    end = monotonic() + max(0, min(time_budget, bounded_setting("OFFICIAL_SEARCH_TIMEOUT_SECONDS", 7, 1, 18)))
    maximum = bounded_setting("OFFICIAL_SEARCH_MAX_DOCUMENTS", 6, 1, 12)
    max_bytes = bounded_setting("OFFICIAL_DOCUMENT_MAX_SIZE_MB", 4, 1, 10) * 1_000_000
    ttl = bounded_setting("OFFICIAL_DOCUMENT_CACHE_TTL_SECONDS", 900, 1, 86400)
    online = os.getenv("OFFICIAL_LIVE_SEARCH_ENABLED", "1").lower() in {"1", "true"}
    hosts = tuple(source["hosts"])
    variants = (query_terms(claim) or ["thông báo thu phí"])[:bounded_setting("OFFICIAL_SEARCH_MAX_QUERIES", 3, 1, 5)]
    seen, hashes = set(), set()
    documents, comparisons = [], []
    candidates = dict.fromkeys(source["documents"])
    for notice, attachments in source.get("attachments", {}).items():
        for attachment in attachments:
            candidates[attachment] = (notice, True, notice)
    indexes = set(source["indexes"])

    def read(url, parent=None):
        if url in seen or len(seen) >= maximum or monotonic() >= end:
            return
        if not allowed_url(url, hosts) or same_page(url, scanned):
            return
        seen.add(url)
        document, check = _retrieve(url, hosts, scanned, end, max_bytes, ttl, online)
        if check:
            result.sources_checked.append(check)
        if not document or document.content_hash in hashes:
            return
        hashes.add(document.content_hash)
        documents.append(document)
        if url not in indexes:
            compared = compare_document(claim, replace(document, parent_url=parent))
            if compared:
                comparisons.append(compared)
        for link, label in document.links:
            if not allowed_url(link, hosts) or same_page(link, scanned) or link in seen:
                continue
            if urlsplit(link).path.lower().endswith(".pdf") and url not in indexes:
                candidates[link] = (document.url, True, label)
            elif url in indexes and "/bai-viet/" in urlsplit(link).path:
                candidates.setdefault(link, (None, False, label))

    if variants:
        ranked = sorted(candidates, key=lambda url: (
            -relevance(candidates[url][2] if candidates[url] else url, variants[0]),
            -int(bool(candidates[url])),
        ))
        for url in ranked[:2]:
            read(url, candidates[url][0] if candidates[url] else None)
    if not any(item.status in _definitive for item in comparisons):
        for url in source["indexes"]:
            read(url)
    for query in variants:
        if len(seen) >= maximum or monotonic() >= end:
            break
        result.search_queries.append(query)
        available = [url for url in candidates if url not in seen]
        ranked = sorted(available, key=lambda url: (
            -int(bool(candidates[url] and candidates[url][1])),
            -relevance(f"{url} {candidates[url][2] if candidates[url] else ''}", query),
        ))
        for url in ranked[:2]:
            read(url, candidates[url][0] if candidates[url] else None)
        definitive = [item for item in comparisons if item.status in _definitive]
        if definitive and len(comparisons) >= 2:
            break

    result.search_limit_reached = len(seen) >= maximum or monotonic() >= end
    result.search_completed = bool(result.sources_checked) and not result.search_limit_reached
    if not online:
        result.limitations.append("LIVE_SEARCH_DISABLED")
    if result.search_limit_reached:
        result.limitations.append("SEARCH_BUDGET_REACHED")
    if comparisons:
        _finish(result, comparisons)
    elif not documents:
        unreadable = any(check.status == "DOCUMENT_UNREADABLE" for check in result.sources_checked)
        result.status = "DOCUMENT_UNREADABLE" if unreadable else "OFFICIAL_SOURCE_UNAVAILABLE"
        result.message = ("Đã tiếp cận nguồn xác minh nhưng chưa đọc được tài liệu."
                          if unreadable else "Chưa truy xuất được nguồn công khai của trường trong lượt này.")
    return result
