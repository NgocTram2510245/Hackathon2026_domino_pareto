"""Compare guarded web claims, one decoded QR, and scope-matched registry facts."""

from datetime import date
from urllib.parse import urlsplit

from backend.evidence_manager import EvidenceBook
from backend.knowledge_base import Source, University, find_bank
from backend.official_guidance import OfficialGuidance
from backend.vietqr_parser import qr_result

WARNINGS = {
    "RED": ("Phát hiện mâu thuẫn", "Tạm dừng thanh toán và liên hệ trường qua kênh chính thức."),
    "YELLOW": ("Chưa đủ căn cứ xác minh", "Kiểm tra lại yêu cầu thanh toán với phòng tài chính của trường."),
    "GREEN": ("Các thông tin trong phạm vi kiểm tra khớp nhau", "Đối chiếu lại thông tin trên ứng dụng ngân hàng trước khi xác nhận."),
}
FIELD_NAMES = {"account": "Tài khoản", "bank_bin": "BIN ngân hàng", "amount": "Số tiền"}
DYNAMIC_FIELDS = {"student_id": "MSSV", "invoice_reference": "Mã hóa đơn",
                  "payment_reference": "Mã tham chiếu", "description": "Nội dung chuyển khoản"}
QR_WARNINGS = {
    "DYNAMIC_DISABLED": "Môi trường này chưa bật xác minh VietQR động.",
    "SELECT_ONE_QR": "Phát hiện nhiều mã QR. Hãy chọn ảnh chỉ chứa mã của khoản đang kiểm tra.",
    "UNSUPPORTED_EMVCO": "Đã đọc mã EMVCo. Mạng thanh toán này nằm ngoài phạm vi xác minh.",
    "INVALID_CRC": "CRC không khớp. Hãy lấy lại mã từ thông báo gốc.",
    "NO_READABLE_QR": "Chưa đọc được QR. Hãy thử ảnh gốc rõ nét hơn.",
    "UNREADABLE": "Chưa đọc được QR. Hãy thử ảnh gốc rõ nét hơn.",
    "INVALID_IMAGE": "Ảnh không hợp lệ hoặc vượt giới hạn. Hãy chọn ảnh PNG hoặc JPEG khác.",
    "UNSUPPORTED": "Mã này nằm ngoài phạm vi QR thanh toán được hỗ trợ.",
    "NOT_PROVIDED": "Chưa có dữ liệu mã QR để kiểm tra đích thanh toán.",
    "EXPLICITLY_UNRELATED": "Mã QR được ghi là minh họa hoặc thuộc yêu cầu khác.",
    "QR_NOT_FOUND": "Không tìm thấy mã QR trong vùng được quét.",
    "QR_CAPTURE_UNAVAILABLE": "Không thể chụp vùng hiển thị để tìm mã QR.",
    "QR_RECOVERY_FAILED": "Chưa thể đọc mã QR bằng phương pháp thay thế.",
}


def determine_status(checks, required_codes):
    """A supported method must actually have results for its required checks."""
    if any(c["status"] == "MISMATCH" for c in checks):
        return "RED"
    passed = {c["code"] for c in checks if c["status"] == "PASS"}
    if not required_codes or not required_codes <= passed or any(c["status"] != "PASS" for c in checks):
        return "YELLOW"
    return "GREEN"


def check_location(url, school, today=None, *, destination=False):
    """An official page host is insufficient to authorize a payment URL."""
    today = today or date.today()
    if school is None or not isinstance(url, str) or not url:
        return "UNKNOWN", None
    if "\\" in url or any(c.isspace() or ord(c) < 32 for c in url):
        return "UNKNOWN", None
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").rstrip(".").encode("idna").decode("ascii").lower()
        local_demo = host.endswith((".localhost", ".test")) and any(s.synthetic for s in school.evidence)
        schemes = {"https", "http"} if local_demo else {"https"}
        if parts.scheme not in {"http", "https"} or parts.username is not None or parts.password is not None:
            return "UNKNOWN", None
        default_port = parts.port in (None, 443 if parts.scheme == "https" else 80)
    except (ValueError, UnicodeError):
        return "UNKNOWN", None
    # A hostname reported as impersonating the school stays untrusted on any port.
    for item in school.impersonating_domains:
        source = school.source(item, "impersonation", today)
        if item.hostname == host and source:
            return "MISMATCH", source
    # Synthetic demo pages may be served by the local dev server (for example :8000).
    # Real hosts and every QR destination keep the default port, which is part of the origin.
    if not default_port and not (local_demo and not destination):
        return "UNKNOWN", None
    if parts.scheme not in schemes:
        return "UNKNOWN", None
    if not destination:
        for item in school.official_domains:
            source = school.source(item, "domain", today)
            if item.hostname == host and source:
                return "PASS", source
    # Only an explicitly registered channel path is authorized. Query parameters
    # and redirects need their own scoped evidence before they can be verified.
    if not parts.query and not parts.fragment and "%" not in parts.path and not (
            {".", ".."} & set(parts.path.split("/"))):
        for item in school.payment_channels:
            source = school.source(item, "tuition_channel", today)
            if item.hostname == host and (parts.path or "/") == item.path and source:
                return "PASS", source
    return "UNKNOWN", None


def _page_lookalike(url: str, registry: tuple[University, ...], today: date) -> tuple[str, Source] | None:
    """Find a trusted hostname embedded in DNS labels owned by a different domain."""
    try:
        host = (urlsplit(url).hostname or "").rstrip(".").encode("idna").decode("ascii").lower()
    except (ValueError, UnicodeError):
        return None
    for school in registry:
        known_hosts = [(entry, "domain") for entry in school.official_domains]
        known_hosts.extend((entry, "tuition_channel") for entry in school.payment_channels)
        for entry, scope in known_hosts:
            trusted = entry.hostname
            if f".{trusted}." in f".{host}." and not (host == trusted or host.endswith(f".{trusted}")):
                source = school.source(entry, scope, today)
                if source:
                    return trusted, source
    return None


def verify_consistency(domain: dict | None, extracted: dict | None, qr: dict | None, university: University | None,
                       *, today: date | None = None, same_payment_request: bool | None = None,
                       page_registry: tuple[University, ...] = (), official_guidance: OfficialGuidance | None = None,
                       nonpositive_amount: bool = False, verify_text_destination: bool = False) -> dict:
    """Inputs come from server-side domain checking, evidence guard and decode_qr."""
    today = today or date.today()
    domain = domain or {}
    extracted = extracted or {}
    qr = qr or qr_result("NOT_PROVIDED")
    book = EvidenceBook()
    checks = []
    required = {"UNIVERSITY", "PAGE_DOMAIN", "PAYMENT_CONTEXT", "QR_READ", "PAYMENT_METHOD"}
    quotes = extracted.get("evidence_quotes") or {}

    def check(code, status, expected, actual, message, *refs):
        checks.append(dict(code=code, status=status, expected=expected, actual=actual,
                           message=message, evidence_ids=list(dict.fromkeys(r for r in refs if r))))

    def web(field, quote_field=None):
        value = extracted.get(field)
        quote = quotes.get(quote_field or field)
        if value is not None and isinstance(quote, str) and quote.strip():
            return book.add("WEB", "WEBSITE_TEXT", field, value, quote=quote)
        return None

    page_school = university
    claim = web("university_id") or web("university_id", "university_name")
    if not claim or university is None or extracted.get("university_id") != university.id:
        university = None
        if extracted.get("university_id"):
            page_school = None
    check("UNIVERSITY", "PASS" if university else "UNKNOWN", university.id if university else None,
          extracted.get("university_id"), "Đối chiếu trường được nêu với danh mục.", claim)

    page_url = domain.get("url")
    observed = page_url or domain.get("hostname")
    if page_url is None and domain.get("hostname"):
        hostname = domain["hostname"]
        if isinstance(hostname, str) and all(c not in hostname for c in "/\\@?#:"):
            page_url = "https://" + hostname
    def location_check(code, url, ref, destination):
        status, source = check_location(url, university if destination else page_school, today,
                                        destination=destination)
        if not destination and domain.get("url") and status != "MISMATCH":
            for candidate in page_registry:
                observed_status, observed_source = check_location(url, candidate, today)
                if observed_status == "MISMATCH":
                    status, source = observed_status, observed_source
                    break
        if not destination and status == "PASS":
            # A hostname alone cannot establish that the observed page used HTTPS.
            prior = domain.get("status")
            if (prior is not None or not domain.get("url")) and prior not in {"MATCH", "PASS"}:
                status, source = "UNKNOWN", None
            elif not domain.get("url") and source.scope == "tuition_channel":
                status, source = "UNKNOWN", None
        kb_ref = book.citation(source, source.note) if source else None
        message = {"MISMATCH": "Nguồn đối chứng ghi nhận tên miền mạo danh.",
                   "UNKNOWN": "Chưa xác minh được địa chỉ trong phạm vi này.",
                   "PASS": "Địa chỉ khớp với nguồn đối chứng."}[status]
        check(code, status, source.note if source else None, url if destination else observed,
              message, ref, kb_ref)
        return status

    page_ref = book.add("WEB", "PAGE_URL", "url" if domain.get("url") else "hostname", observed) if observed else None
    page_status = location_check("PAGE_DOMAIN", page_url, page_ref, False)
    if page_status == "UNKNOWN" and domain.get("url"):
        lookalike = _page_lookalike(page_url, page_registry, today)
        if lookalike:
            trusted, source = lookalike
            check("PAGE_URL_LOOKALIKE", "UNKNOWN", trusted, observed,
                  "Tên kênh đã xác minh xuất hiện bên trong một tên miền khác.",
                  page_ref, book.citation(source, trusted))
    action = web("action")
    purpose = web("purpose")
    tuition = bool(action and purpose and extracted.get("action") == "PAY_TUITION"
                   and extracted.get("purpose") == "TUITION")
    if tuition and nonpositive_amount:
        check("PAGE_AMOUNT", "UNKNOWN", None, None,
              "Nội dung có số tiền bằng 0 hoặc âm. Hãy đối chiếu số tiền phải nộp trên cổng của trường.")
    policy = university.account_policy if university and tuition else None
    guidance_ref = None
    confirmed_restriction = False
    if official_guidance is not None:
        source = official_guidance.source
        if source and official_guidance.quote:
            metadata = source.model_dump(mode="json")
            metadata["registry_id"] = metadata.pop("id")
            guidance_ref = book.add("DOC", "OFFICIAL_DOCUMENT", "tuition_guidance",
                                    official_guidance.payment_url or official_guidance.quote,
                                    quote=official_guidance.quote, retrieved_at=official_guidance.retrieved_at, **metadata)
        check("OFFICIAL_TUITION_GUIDANCE", "PASS" if guidance_ref else "UNKNOWN", None,
              source.source_url if guidance_ref else None,
              "Đã đọc và đối chiếu hướng dẫn học phí chính thức." if guidance_ref else
              "Chưa lấy được đoạn hướng dẫn học phí xác nhận từ nguồn chính thức.", guidance_ref)
        if policy and policy.kind == "no_direct_transfer" and policy.payment_flow == extracted.get("payment_flow"):
            flow_ref = web("payment_flow")
            confirmed_restriction = bool(guidance_ref and source.id == policy.evidence_id
                                         and official_guidance.blocks_direct_transfer)
            if flow_ref:
                check("OFFICIAL_TUITION_POLICY", "MISMATCH" if confirmed_restriction else "UNKNOWN",
                      "no_direct_transfer", extracted["payment_flow"],
                      "Yêu cầu chuyển khoản trực tiếp trái với hướng dẫn học phí chính thức đã đọc."
                      if confirmed_restriction else "Chưa xác nhận được chính sách chuyển khoản từ văn bản đã đọc.",
                      flow_ref, guidance_ref)
    selected = (extracted.get("same_payment_request") if same_payment_request is None
                else same_payment_request) is True
    check("PAYMENT_CONTEXT", "PASS" if tuition and selected else "UNKNOWN", "PAY_TUITION",
          extracted.get("action"), "Đã đối chiếu ngữ cảnh của QR và khoản học phí." if tuition and selected
          else "Chưa đủ căn cứ xác định QR thuộc khoản học phí đang xét.",
          action, purpose)

    kind = qr.get("type")
    decoded = qr.get("status") == "DECODED"
    transfer = decoded and kind == "VIETQR" and qr.get("crc_valid") is True
    link = decoded and kind == "URL" and bool(qr.get("url"))
    qr_ref = book.add("QR", "QR_DECODER", "result", qr.copy())
    qr_message = QR_WARNINGS.get(qr.get("reason")) or QR_WARNINGS.get(
        qr.get("status"), "Đã kiểm tra định dạng QR.")
    check("QR_READ", "PASS" if transfer or link else "UNKNOWN", "VIETQR/URL",
          qr.get("reason") or qr.get("status"), qr_message, qr_ref)

    if verify_text_destination and tuition and not (transfer or link) and extracted.get("method") == "BANK_TRANSFER":
        account_ref, bank_ref = web("account"), web("bank_bin")
        bank_bin = extracted.get("bank_bin")
        if not bank_ref and extracted.get("bank"):
            bank_name_ref = web("bank")
            mapping = find_bank(extracted["bank"], today) if bank_name_ref else None
            if mapping:
                bank_bin = mapping["bank_bin"]
                bank_ref = book.add("KB", "BANK_DIRECTORY", "bank_bin", bank_bin,
                                    source_url=mapping["source_url"], verified_at=mapping["verified_at"],
                                    scope="bank_bin")
        if account_ref:
            pair = {"bank_bin": bank_bin, "account": extracted["account"]}
            source = next((source for item in university.verified_accounts
                           if bank_ref and item.bank_bin == bank_bin and item.account == pair["account"]
                           and (source := university.source(item, "tuition_account", today))), None) if university else None
            check("TEXT_DESTINATION", "PASS" if source else "UNKNOWN", None, pair,
                  "Tài khoản ghi trong nội dung khớp danh mục học phí." if source else
                  "Chưa xác minh được tài khoản ghi trong nội dung.",
                  account_ref, bank_ref, book.citation(source, pair) if source else None)

    if transfer or link:
        method = extracted.get("method")
        method_ref = web("method")
        supported = {"VIETQR", "BANK_TRANSFER"} if transfer else {"URL", "PAYMENT_URL"}
        check("PAYMENT_METHOD", "PASS" if method_ref and method in supported else "UNKNOWN",
              sorted(supported), method, "Kiểm tra phương thức thanh toán được nêu.", method_ref, qr_ref)
    if link:
        required.add("QR_URL")
        if selected:
            location_check("QR_URL", qr["url"], qr_ref, True)
        else:
            check("QR_URL", "UNKNOWN", None, qr["url"],
                  "Chưa xác định liên kết QR thuộc yêu cầu thanh toán nào.", qr_ref)
        if any(extracted.get(f) is not None for f in FIELD_NAMES) or extracted.get("amount_required"):
            check("URL_PAYMENT_DETAILS", "UNKNOWN", None, None,
                  "URL chưa cung cấp dữ liệu để đối chiếu tài khoản hoặc số tiền.", qr_ref)
    if transfer and selected:
        required.add("QR_DESTINATION")
        dynamic = qr.get("initiation_method") == "12"
        for field, label in FIELD_NAMES.items():
            expected, actual = extracted.get(field), qr.get(field)
            if field == "account" and expected is None and not quotes.get("account"):
                continue  # QR_DESTINATION still requires a current full BIN/account match.
            ref = web(field)
            extra_refs = []
            bank_named = field == "bank_bin" and bool(extracted.get("bank"))
            if bank_named:
                bank_ref = web("bank")
                mapping = find_bank(extracted["bank"], today) if bank_ref else None
                if bank_ref:
                    extra_refs.append(bank_ref)
                if mapping:
                    extra_refs.append(book.add("KB", "BANK_DIRECTORY", "bank_bin", mapping["bank_bin"],
                                               source_url=mapping["source_url"], verified_at=mapping["verified_at"],
                                               scope="bank_bin", synthetic=False))
                    if not ref or expected == mapping["bank_bin"]:
                        expected, ref = mapping["bank_bin"], bank_ref
                    else:
                        extra_refs.append(ref)
                        expected, ref = None, None
                elif bank_ref and ref:
                    check("BANK_NAME", "UNKNOWN", None, extracted["bank"],
                          "Tên ngân hàng chưa có trong danh mục đối chiếu.", bank_ref)
            # A static QR may let the payer enter the amount. A quoted amount
            # or a required amount must still be checked before returning GREEN.
            if field != "account" and expected is None and not bank_named and not (
                    field == "amount" and (dynamic or actual is not None or extracted.get("amount_required") is True)):
                continue
            status = "UNKNOWN"
            value_type = int if field == "amount" else str
            if ref and type(expected) is value_type and type(actual) is value_type and expected and actual:
                status = "PASS" if expected == actual else "MISMATCH"
            relation = {"PASS": "khớp", "MISMATCH": "khác nhau", "UNKNOWN": "chưa đủ dữ liệu"}[status]
            name = "BANK" if field == "bank_bin" else field.upper()
            required.add(f"QR_{name}_PASS")
            field_ref = book.add("QR", "QR_DECODER", field, actual, crc_valid=True) if actual is not None else qr_ref
            check(f"QR_{name}_{status}", status, expected, actual,
                  f"{label} trên trang và trong QR {relation}.", ref, *extra_refs, field_ref)

        if dynamic:
            for field, label in DYNAMIC_FIELDS.items():
                rule = university.reference_format if tuition and university and field == "student_id" else None
                expected = extracted.get(field)
                if expected is None and not rule:
                    continue
                ref = web(field)
                actual = qr.get(field)
                format_ref = None
                if field == "student_id":
                    actual = university.student_from_reference(qr.get("payment_reference"), today) if rule else None
                    if rule:
                        source = university.source_record(rule)
                        format_ref = book.citation(source, rule.pattern) if source else None
                status = "UNKNOWN"
                if ref and isinstance(expected, str) and expected.strip() and actual:
                    status = "PASS" if expected == actual else "MISMATCH"
                code = "QR_" + field.upper()
                required.add(code)
                check(code, status, expected, actual,
                      f"{label} của khoản học phí trên trang và trong QR: {status}.", ref, qr_ref, format_ref)

        pair = {"bank_bin": qr.get("bank_bin"), "account": qr.get("account")}
        verified = None
        account_record = None
        if university and tuition:
            for account in university.verified_accounts:
                if account.bank_bin == pair["bank_bin"] and account.account == pair["account"]:
                    account_record = university.source_record(account)
                    verified = university.source(account, "tuition_account", today)
                    if verified:
                        break
        if policy:
            required.add("ACCOUNT_POLICY")
            source = university.source(policy, "tuition_policy", today)
            allowed = [a.model_dump() for a in policy.accounts]
            status = "UNKNOWN"
            flow_ref = web("payment_flow") if policy.payment_flow else None
            in_scope = not policy.payment_flow or (flow_ref and extracted.get("payment_flow") == policy.payment_flow)
            if policy.kind == "no_direct_transfer" and official_guidance is not None:
                in_scope = in_scope and confirmed_restriction
            if source and in_scope and (policy.kind == "no_direct_transfer" or all(pair.values())):
                status = "PASS" if pair in allowed else "MISMATCH"
                if status == "PASS" and verified is None:
                    verified = source
            record = university.source_record(policy)
            policy_message = {"PASS": "Đích trong QR được chính sách học phí cho phép.",
                              "MISMATCH": "Đích trong QR trái với chính sách học phí đang áp dụng.",
                              "UNKNOWN": "Chưa đủ dữ kiện về đích nhận tiền hoặc phạm vi áp dụng chính sách."}[status]
            check("ACCOUNT_POLICY", status, allowed if policy.kind == "exclusive_accounts" else policy.kind,
                  pair, policy_message, qr_ref,
                  flow_ref, guidance_ref, book.citation(record, policy.model_dump()) if record else None)
        record = verified or account_record
        destination_message = "Kiểm tra cặp BIN và tài khoản nhận học phí."
        if not verified and university and not university.verified_accounts:
            destination_message = "Danh mục trường chưa có tài khoản nhận học phí đã xác minh phù hợp."
        check("QR_DESTINATION", "PASS" if verified else "UNKNOWN", pair if verified else None,
              pair, destination_message, qr_ref,
              book.citation(record, pair) if record else None)

    first_conflict = next((c for c in checks if c["status"] == "MISMATCH"), None)
    status = determine_status(checks, required)
    summary, recommendation = WARNINGS[status]
    if first_conflict:
        summary += ". " + first_conflict["message"]
    elif status == "YELLOW" and not (transfer or link):
        summary += ". " + qr_message
    return dict(status=status, summary=summary, recommendation=recommendation,
                checks=checks, evidence=book.records)
