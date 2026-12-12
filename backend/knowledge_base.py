"""Local, provenance-scoped registries. Only server configuration selects demo data."""

import json
import os
import re
import unicodedata
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

DATA = Path(__file__).resolve().parents[1] / "data"
Scope = Literal["domain", "impersonation", "tuition_channel", "tuition_account", "tuition_policy", "reference_format"]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Source(Record):
    id: str
    source_url: str | None
    verified_at: date
    valid_until: date | None
    scope: Scope
    synthetic: bool
    note: str

    def applies(self, scope, today):
        return (self.scope == scope and self.verified_at <= today
                and (self.valid_until is None or today <= self.valid_until))


class Host(Record):
    hostname: str
    evidence_id: str


class Channel(Host):
    path: str


class Account(Record):
    bank_bin: str = Field(pattern=r"^[0-9]{6}$")
    account: str = Field(min_length=1, max_length=19)


class VerifiedAccount(Account):
    evidence_id: str


class Policy(Record):
    kind: Literal["exclusive_accounts", "no_direct_transfer"]
    evidence_id: str
    payment_flow: Literal["DIRECT_OUTSIDE_PORTAL"] | None = None
    accounts: list[Account] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_accounts(self):
        if (self.kind == "exclusive_accounts") != bool(self.accounts):
            raise ValueError("An exclusive policy requires its complete list of accounts")
        return self


class ReferenceFormat(Record):
    pattern: str
    evidence_id: str

    @model_validator(mode="after")
    def validate_pattern(self):
        try:
            groups = re.compile(self.pattern, re.ASCII).groupindex
        except re.error as exc:
            raise ValueError("Invalid reference pattern") from exc
        if "student_id" not in groups:
            raise ValueError("Reference pattern needs a named student_id group")
        return self


class University(Record):
    id: str
    name: str
    aliases: list[str]
    official_domains: list[Host]
    impersonating_domains: list[Host] = Field(default_factory=list)
    payment_channels: list[Channel]
    verified_accounts: list[VerifiedAccount]
    account_policy: Policy | None
    reference_format: ReferenceFormat | None = None
    evidence: list[Source]

    def source_record(self, entry):
        return next((s for s in self.evidence if s.id == entry.evidence_id), None)

    def source(self, entry, scope, today):
        source = self.source_record(entry)
        return source if source and source.applies(scope, today) else None

    def student_from_reference(self, reference, today):
        rule = self.reference_format
        if not rule or not reference or not self.source(rule, "reference_format", today):
            return None
        match = re.fullmatch(rule.pattern, reference, re.ASCII)
        return match.group("student_id") if match else None


def load_universities(*, mode=None) -> list[University]:
    mode = os.environ.get("TRUSTGATE_DATA_MODE", "official") if mode is None else mode
    files = {"official": "universities.json", "demo": "demo_universities.json"}
    if mode not in files:
        raise ValueError("Unknown TrustGate registry mode")
    raw = json.loads((DATA / files[mode]).read_text(encoding="utf-8"))
    schools = [University.model_validate(row) for row in raw]
    if len({school.id for school in schools}) != len(schools):
        raise ValueError("Duplicate university ID")
    for school in schools:
        ids = {s.id for s in school.evidence}
        if len(ids) != len(school.evidence):
            raise ValueError("Duplicate evidence ID")
        for source in school.evidence:
            if source.synthetic != (mode == "demo") or (not source.synthetic and
                    not (source.source_url or "").startswith("https://")):
                raise ValueError("Invalid registry provenance")
        entries = [*school.official_domains, *school.impersonating_domains,
                   *school.payment_channels, *school.verified_accounts]
        if school.account_policy:
            entries.append(school.account_policy)
        if school.reference_format:
            entries.append(school.reference_format)
        if any(e.evidence_id not in ids for e in entries):
            raise ValueError("Missing registry source")
    return schools


def find_university(university_id, *, mode=None) -> University | None:
    return next((s for s in load_universities(mode=mode) if s.id == university_id), None)


def find_bank(name: str, today: date | None = None) -> dict | None:
    """Resolve an exact alias, preserving the provenance of the BIN mapping."""
    def normalize(text):
        text = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
        return " ".join("".join(c for c in text if not unicodedata.combining(c)).split())

    if not isinstance(name, str) or not name.strip():
        return None
    registry = json.loads((DATA / "banks.json").read_text(encoding="utf-8"))
    if date.fromisoformat(registry["verified_at"]) > (today or date.today()):
        return None
    name = normalize(name)
    matches = [b for b in registry["banks"] if any(normalize(a) == name for a in b["aliases"])]
    if len(matches) == 1:
        return dict(bank_bin=matches[0]["bin"], source_url=registry["source_url"],
                    verified_at=registry["verified_at"])
    return None
