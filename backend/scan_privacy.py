"""Keep personal payment identifiers out of the public scan result."""

import re
from urllib.parse import urlsplit

from backend.schemas import ScanResponse

REDACTED = "[đã ẩn]"
PRIVATE_FIELDS = {"student_id", "invoice_reference", "payment_reference", "description", "recipient"}
PRIVATE_PATH_SEGMENT = re.compile(r"(/(?:student|sinh-vien|sv|user|bill|invoice)/)([^/\s?#]+)", re.I)


def public_url(value: str | None) -> str | None:
    if not value:
        return value
    try:
        parts = urlsplit(value)
        if parts.username is not None or parts.password is not None:
            return REDACTED
        path = PRIVATE_PATH_SEGMENT.sub(rf"\1{REDACTED}", parts.path)
        return parts._replace(path=path, query="", fragment="").geturl()
    except ValueError:
        return REDACTED


def _public_value(value):
    if isinstance(value, str) and value.lower().startswith(("https://", "http://")):
        return public_url(value)
    return value


def public_scan_response(response: ScanResponse) -> ScanResponse:
    """Redact after the core has compared the exact original values."""
    body = response.model_dump()
    hidden = PRIVATE_FIELDS | ({"account"} if response.data_mode == "official" else set())
    hidden_codes = {"QR_" + field.upper() for field in hidden}
    if "account" in hidden:
        hidden_codes.update({"QR_ACCOUNT_PASS", "QR_ACCOUNT_MISMATCH", "QR_ACCOUNT_UNKNOWN"})

    def clean_value(value):
        if isinstance(value, dict):
            return {key: REDACTED if key in hidden and item is not None else clean_value(item)
                    for key, item in value.items()}
        if isinstance(value, list):
            return [clean_value(item) for item in value]
        return _public_value(value)

    body["domain"]["url"] = public_url(body["domain"]["url"])
    body["qr"] = clean_value(body["qr"])
    body["extracted"] = clean_value(body["extracted"])
    for check in body["checks"]:
        for key in ("expected", "actual"):
            value = check[key]
            check[key] = REDACTED if check["code"] in hidden_codes and value is not None else clean_value(value)
    for evidence in body["evidence"]:
        if evidence["field"] in hidden:
            if evidence["value"] is not None:
                evidence["value"] = REDACTED
            if evidence["quote"] is not None:
                evidence["quote"] = REDACTED
        else:
            evidence["value"] = clean_value(evidence["value"])
    return ScanResponse.model_validate(body)
