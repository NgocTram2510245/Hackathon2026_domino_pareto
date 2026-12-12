"""Dev 1 integration point, after extraction and evidence grounding."""

import os
from datetime import date

from pydantic import BaseModel

from backend.knowledge_base import load_universities
from backend.official_guidance import inspect_official_guidance
from backend.qr_decoder import decode_qr
from backend.verifier import check_location, verify_consistency


def verify_payment(domain: dict | BaseModel | None, extracted: dict | BaseModel | None,
                   qr_image_base64: str | bytes | None, *, same_payment_request: bool,
                   data_mode: str | None = None, today: date | None = None,
                   read_official_guidance: bool = False) -> dict:
    """Return JSON-ready verification fields. Keyword arguments belong to the server."""
    if isinstance(extracted, BaseModel):
        extracted = extracted.model_dump(mode="json")
    if isinstance(domain, BaseModel):
        domain = domain.model_dump(mode="json")
    mode = os.getenv("TRUSTGATE_DATA_MODE", "official") if data_mode is None else data_mode
    schools = tuple(load_universities(mode=mode))
    school_id = (extracted or {}).get("university_id")
    school = None
    if school_id:
        school = next((item for item in schools if item.id == school_id), None)
    elif not (extracted or {}).get("university_name"):
        url = (domain or {}).get("url")
        matches = [item for item in schools if check_location(url, item, today)[0] == "PASS"]
        school = matches[0] if len(matches) == 1 else None
    qr = decode_qr(qr_image_base64)
    guidance = None
    if read_official_guidance and mode == "official" and school and qr["status"] != "INVALID_IMAGE":
        guidance = inspect_official_guidance(school, today or date.today())
    quotes = (extracted or {}).get("evidence_quotes") or {}
    if (same_payment_request is True and school_id and school and qr.get("initiation_method") == "12"
            and (quotes.get("university_id") or quotes.get("university_name"))):
        qr["student_id"] = school.student_from_reference(qr["payment_reference"], today or date.today())
    verdict = verify_consistency(domain, extracted, qr, school, today=today,
                                 same_payment_request=same_payment_request, page_registry=schools,
                                 official_guidance=guidance)
    return dict(data_mode=mode, university=school.name if school else None,
                domain=domain, extracted=extracted, qr=qr, **verdict)
