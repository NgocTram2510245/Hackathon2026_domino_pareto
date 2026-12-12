"""Public types for the payment obligation layer."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class PaymentClaim(BaseModel):
    kind: Literal["REQUEST", "REMINDER", "OPTIONAL", "NOTICE", "REFUND", "SCHOLARSHIP",
                  "PAID", "ILLUSTRATION", "INFORMATION"]
    payment_requested: bool = False
    payment_mandatory: bool | None = None
    university_id: str | None = None
    payment_type: str | None = None
    amount: int | None = Field(default=None, gt=0)
    currency: Literal["VND"] | None = None
    academic_year: str | None = None
    semester: int | None = None
    target_group: str | None = None
    deadline: date | None = None
    payment_method: str | None = None
    document_reference: str | None = None
    multiple_components: bool = False
    personal_reference_present: bool = False


class EvidenceSpan(BaseModel):
    field: str
    page_number: int | None = None
    quoted_text: str
    source_url: str | None = None


class OfficialCitation(BaseModel):
    citation_id: str
    document_id: str
    title: str
    document_number: str | None = None
    published_at: date | None = None
    issuing_department: str | None = None
    source_url: str | None = None
    attachment_url: str | None = None
    notice_url: str | None = None
    page_number: int | None = None
    quoted_text: str
    retrieved_at: datetime
    source_validation_status: Literal["OFFICIAL", "SYNTHETIC_TEST_FIXTURE"]
    relevance_status: Literal["SUPPORTING_EVIDENCE", "CONFLICTING_EVIDENCE",
                              "RELATED_DOCUMENT", "OUTDATED_DOCUMENT"]
    reason: str
    supported_fields: list[str] = Field(default_factory=list)
    conflicting_fields: list[str] = Field(default_factory=list)
    evidence_spans: list[EvidenceSpan] = Field(default_factory=list)


class FieldComparison(BaseModel):
    field: str
    claimed_value: str | int | None = None
    official_value: str | int | None = None
    status: Literal["MATCHED", "MISMATCHED", "PARTIAL_MATCH", "NOT_FOUND", "NOT_APPLICABLE", "UNKNOWN"]
    evidence_ids: list[str] = Field(default_factory=list)


class SourceCheck(BaseModel):
    url: str
    status: Literal["READ", "CACHE_HIT", "SOURCE_UNAVAILABLE", "DOCUMENT_UNREADABLE", "SOURCE_REJECTED"]
    http_status: int | None = None


class ObligationResult(BaseModel):
    status: Literal["NOT_APPLICABLE", "OFFICIAL_NOTICE_MATCHED", "OFFICIAL_NOTICE_PARTIAL_MATCH",
                    "OFFICIAL_NOTICE_CONFLICT", "OFFICIAL_NOTICE_NOT_FOUND", "OFFICIAL_SOURCE_UNAVAILABLE",
                    "NOTICE_OUTDATED", "DOCUMENT_UNREADABLE", "DOCUMENT_APPLICABILITY_UNKNOWN",
                    "PERSONAL_AMOUNT_UNVERIFIED", "OFFICIAL_DOCUMENT_CONFLICT"]
    claim: PaymentClaim
    claimed_amount: int | None = None
    official_amount: int | None = None
    difference_amount: int | None = None
    material_conflict: bool = False
    field_comparisons: list[FieldComparison] = Field(default_factory=list)
    official_citations: list[OfficialCitation] = Field(default_factory=list)
    sources_checked: list[SourceCheck] = Field(default_factory=list)
    search_queries: list[str] = Field(default_factory=list)
    search_limit_reached: bool = False
    search_completed: bool = False
    verified_at: datetime | None = None
    limitations: list[str] = Field(default_factory=list)
    message: str = ""
