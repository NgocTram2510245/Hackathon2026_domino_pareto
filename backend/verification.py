"""Dev 1 integration point, after extraction and evidence grounding."""

import os
from datetime import date

from pydantic import BaseModel

from backend.knowledge_base import load_universities
from backend.qr_decoder import decode_qr
from backend.verifier import check_location, verify_consistency


def verify_payment(domain: dict | BaseModel | None, extracted: dict | BaseModel | None,
                   qr_image_base64: str | bytes | None, *, same_payment_request: bool,
                   data_mode: str | None = None, today: date | None = None) -> dict:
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
    verdict = verify_consistency(domain, extracted, qr, school, today=today,
                                 same_payment_request=same_payment_request, page_registry=schools)
    return dict(data_mode=mode, university=school.name if school else None,
                domain=domain, extracted=extracted, qr=qr, **verdict)
