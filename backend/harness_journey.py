"""Short-lived payment observations keyed by an Extension-generated capability."""

from dataclasses import dataclass, replace
from hashlib import sha256
import hmac
from secrets import token_bytes
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit

from backend.schemas import JourneyRequest, JourneyResult, JourneyStep, PaymentContext, QRResult

MAX_JOURNEYS = 512
FIELDS = ("student_id", "invoice_reference", "payment_reference", "amount")
BASE_STEPS = {"TUITION_INFORMATION_PAGE", "PAYMENT_METHOD_SELECTION"}
FINAL_STEPS = {"PAYMENT_GATEWAY_PAGE", "QR_PAYMENT_PAGE"}


@dataclass(frozen=True)
class Observation:
    school: str
    origin: str
    values: dict[str, bytes]
    steps: tuple[JourneyStep, ...]
    expires_at: float


class JourneyMemory:
    def __init__(self):
        self._rows: dict[str, Observation] = {}
        self._lock = Lock()
        self._key = token_bytes(32)

    def clear(self, token: str) -> None:
        with self._lock:
            self._rows.pop(sha256(token.encode()).hexdigest(), None)

    def compare(self, request: JourneyRequest, url: str | None, context: PaymentContext,
                qr: QRResult, *, trusted_origin: bool, bound: bool, ttl: float) -> JourneyResult:
        if not trusted_origin or not url or not context.university_id:
            return JourneyResult()
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc.lower()}"
        key = sha256(request.token.encode()).hexdigest()

        def digest(field, value):
            return hmac.digest(self._key, f"{key}:{field}:{value}".encode(), "sha256")

        values = {field: digest(field, getattr(context, field)) for field in FIELDS
                  if getattr(context, field) is not None and context.evidence_quotes.get(field)}
        qr_values = {field: digest(field, getattr(qr, field)) for field in FIELDS
                     if bound and qr.crc_valid is True and getattr(qr, field) is not None}
        with self._lock:
            now = monotonic()
            for expired in tuple(k for k, row in self._rows.items() if row.expires_at <= now):
                del self._rows[expired]
            row = self._rows.get(key)
            if request.step in BASE_STEPS and values and context.action == "PAY_TUITION":
                if row and (row.origin != origin or row.school != context.university_id
                            or any(row.values[name] != values[name] for name in row.values.keys() & values.keys())):
                    return JourneyResult()
                steps = tuple(dict.fromkeys((*row.steps, request.step))) if row else (request.step,)
                if not row and len(self._rows) >= MAX_JOURNEYS:
                    del self._rows[min(self._rows, key=lambda k: self._rows[k].expires_at)]
                baseline = (row.values | values) if row else values
                self._rows[key] = Observation(context.university_id, origin, baseline, steps,
                                              row.expires_at if row else now + ttl)
                return JourneyResult(available=True, consistency_status="OBSERVED", steps=list(steps))
            if (not row or request.step not in FINAL_STEPS or row.school != context.university_id
                    or context.action != "PAY_TUITION"):
                return JourneyResult()
            # The caller verifies both origins against current scoped school evidence.
            checked = sorted(row.values.keys() & (values.keys() | qr_values.keys()))
            mismatches = [name for name in checked if any(
                observed[name] != row.values[name] for observed in (values, qr_values) if name in observed
            )]
            steps = list(dict.fromkeys((*row.steps, request.step)))
            self._rows[key] = replace(row, steps=tuple(steps))
            return JourneyResult(available=True, steps=steps, checked_fields=checked, mismatches=mismatches,
                                 consistency_status="MISMATCH" if mismatches else "MATCH" if checked else "OBSERVED")


journeys = JourneyMemory()
