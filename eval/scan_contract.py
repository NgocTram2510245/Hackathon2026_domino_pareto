"""Checks shared by core fixture tests and the Dev 1 HTTP acceptance suite."""

import json
from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[1] / "backend/fixtures/scan_contract"


def read_fixture(name):
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def assert_fields(record, expected):
    for key, value in expected.items():
        assert key in record, f"Missing field {key}"
        assert type(record[key]) is type(value) and record[key] == value, (key, record[key], value)


def assert_verdict(result, request, expected):
    assert_fields(result, {"status": expected["status"], "data_mode": "demo"})
    assert result["recommendation"] and result["summary"]
    assert_fields(result["qr"], expected["qr"])
    assert {"url", "reason"} <= result["qr"].keys()
    assert_fields(result["extracted"] or {}, expected["extracted"])
    checks = {c["code"]: c for c in result["checks"]}
    evidence = {e["id"]: e for e in result["evidence"]}
    assert len(checks) == len(result["checks"]) and len(evidence) == len(result["evidence"])
    for c in checks.values():
        assert {"expected", "actual", "message", "evidence_ids"} <= c.keys()
        assert c["status"] in {"PASS", "MISMATCH", "UNKNOWN"}
        assert isinstance(c["evidence_ids"], list) and set(c["evidence_ids"]) <= evidence.keys()
    for code, status in expected["checks"].items():
        assert checks[code]["status"] == status, (code, checks[code]["status"], status)
    if expected["status"] == "GREEN":
        assert all(c["status"] == "PASS" for c in checks.values())
    if expected["status"] == "YELLOW":
        assert all(c["status"] != "MISMATCH" for c in checks.values())

    def refs(code):
        return [evidence[i] for i in checks[code]["evidence_ids"]]

    def school_source(code, scope):
        assert any(e["source"] == "KNOWLEDGE_BASE" and e.get("scope") == scope
                   and e.get("synthetic") is True and e.get("verified_at")
                   and "source_url" in e and "valid_until" in e for e in refs(code)), code

    school_source("PAGE_DOMAIN", "domain")
    assert any(e["source"] == "PAGE_URL" and e["value"] in (request["url"], "school.localhost")
               for e in refs("PAGE_DOMAIN"))
    if "ACCOUNT_POLICY" in expected["checks"]:
        school_source("ACCOUNT_POLICY", "tuition_policy")
    for code in ("QR_ACCOUNT_PASS", "QR_ACCOUNT_MISMATCH"):
        if code not in expected["checks"]:
            continue
        account = expected["extracted"]["account"]
        target = expected["qr"]["account"]
        assert_fields(checks[code], {"expected": account, "actual": target})
        assert any(e["source"] == "WEBSITE_TEXT" and e["field"] == "account" and e["value"] == account
                   and account in e.get("quote", "") and e["quote"] in request["page_text"] for e in refs(code))
        assert any(e["source"] == "QR_DECODER" and e["field"] == "account" and e["value"] == target
                   for e in refs(code))
    if expected["qr"]["status"] == "DECODED" and expected["checks"]["PAYMENT_CONTEXT"] == "UNKNOWN":
        for c in checks.values():
            if c["code"].startswith(("QR_ACCOUNT_", "QR_BANK_", "QR_AMOUNT_")) or c["code"] == "ACCOUNT_POLICY":
                assert c["status"] == "UNKNOWN", c["code"]
