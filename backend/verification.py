"""Dev 1 integration point, after extraction and evidence grounding."""

import os
from datetime import date

from pydantic import BaseModel

from backend.knowledge_base import load_universities
from backend.official_guidance import inspect_official_guidance
from backend.qr_decoder import decode_qr
from backend.verifier import check_location, verify_consistency
from backend.vietqr_parser import qr_result


def verify_payment(domain: dict | BaseModel | None, extracted: dict | BaseModel | None,
                   qr_image_base64: str | bytes | None, *, same_payment_request: bool,
                   data_mode: str | None = None, today: date | None = None,
                   read_official_guidance: bool = False, allow_identifier_pairing: bool = False,
                   allow_dynamic: bool = True, decoded_qr: dict | None = None,
                   nonpositive_amount: bool = False, registry: tuple | None = None,
                   verify_text_destination: bool = False, official_guidance=None) -> dict:
    """Return JSON-ready verification fields. Keyword arguments belong to the server."""
    if isinstance(extracted, BaseModel):
        extracted = extracted.model_dump(mode="json")
    if isinstance(domain, BaseModel):
        domain = domain.model_dump(mode="json")
    mode = os.getenv("TRUSTGATE_DATA_MODE", "official") if data_mode is None else data_mode
    schools = tuple(load_universities(mode=mode)) if registry is None else registry
    school_id = (extracted or {}).get("university_id")
    school = None
    if school_id:
        school = next((item for item in schools if item.id == school_id), None)
    elif not (extracted or {}).get("university_name"):
        url = (domain or {}).get("url")
        matches = [item for item in schools if check_location(url, item, today)[0] == "PASS"]
        school = matches[0] if len(matches) == 1 else None
    qr = decoded_qr.copy() if decoded_qr is not None else decode_qr(qr_image_base64)
    if qr.get("initiation_method") == "12" and mode != "demo" and not allow_dynamic:
        qr = qr_result("UNSUPPORTED", "VIETQR", "DYNAMIC_DISABLED")
    if qr.get("initiation_method") == "12":
        claims = extracted or {}
        quotes = claims.get("evidence_quotes") or {}
        identified = school and school_id == school.id and (quotes.get("university_id") or quotes.get("university_name"))
        student = school.student_from_reference(qr.get("payment_reference"), today or date.today()) if identified else None
        if allow_identifier_pairing and not same_payment_request:
            references = [
                claims[field] == qr[field] for field in ("invoice_reference", "payment_reference")
                if claims.get(field) and qr.get(field) and quotes.get(field)
            ]
            student_and_amount_match = bool(
                student and student == claims.get("student_id") and quotes.get("student_id")
                and qr.get("amount") is not None and qr["amount"] == claims.get("amount") and quotes.get("amount")
            )
            same_payment_request = any(references) or (not references and student_and_amount_match)
        if same_payment_request:
            qr["student_id"] = student
    guidance = official_guidance
    if read_official_guidance and mode == "official" and school and qr["status"] != "INVALID_IMAGE":
        guidance = inspect_official_guidance(school, today or date.today())
    verdict = verify_consistency(domain, extracted, qr, school, today=today,
                                 same_payment_request=same_payment_request, page_registry=schools,
                                 official_guidance=guidance, nonpositive_amount=nonpositive_amount,
                                 verify_text_destination=verify_text_destination)
    return dict(data_mode=mode, university=school.name if school else None,
                domain=domain, extracted=extracted, qr=qr, **verdict)
