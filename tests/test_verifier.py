import json
from datetime import date
from pathlib import Path

import pytest

from backend.knowledge_base import find_university
from backend.qr_decoder import classify_qr, decode_qr
from backend.verifier import check_location, verify_consistency

DEMO = Path(__file__).resolve().parents[1] / "demo"
TODAY = date(2026, 12, 12)


@pytest.fixture
def scan():
    context = json.loads((DEMO / "dev2_context.json").read_text(encoding="utf-8"))
    assert all(q in context["page_text"] for q in context["extracted"]["evidence_quotes"].values())
    return dict(domain={"url": context["url"]}, extracted=context["extracted"],
                qr=decode_qr((DEMO / "assets/account-a.png").read_bytes()),
                university=find_university("DEMO", mode="demo"), today=TODAY)


def verify(scan, status):
    result = verify_consistency(**scan)
    assert result["status"] == status
    ids = {e["id"] for e in result["evidence"]}
    assert all(set(c["evidence_ids"]) <= ids for c in result["checks"])
    assert all(len(c["evidence_ids"]) >= 2 for c in result["checks"] if c["status"] == "MISMATCH")
    return {c["code"]: c for c in result["checks"]}


def test_matching_image_and_evidence(scan):
    verify(scan, "GREEN")
    refs = verify_consistency(**scan)["evidence"]
    assert all(e["synthetic"] and e["source_url"] is None for e in refs if e["source"] == "KNOWLEDGE_BASE")


def test_null_inputs_abstain():
    assert verify_consistency(None, None, None, None)["status"] == "YELLOW"


def test_domain_checker_contract(scan):
    scan["domain"] = {"hostname": "school.localhost", "status": "UNKNOWN"}
    verify(scan, "YELLOW")
    scan["domain"]["status"] = "MATCH"
    verify(scan, "GREEN")
    scan["domain"]["hostname"] = "unknown.localhost"
    verify(scan, "YELLOW")


def test_swap_only_image(scan):
    scan["qr"] = decode_qr((DEMO / "assets/account-b.png").read_bytes())
    checks = verify(scan, "RED")
    assert checks["QR_AMOUNT_PASS"]["actual"] == 12500000
    mismatch = checks["QR_ACCOUNT_MISMATCH"]
    assert (mismatch["expected"], mismatch["actual"]) == ("000DEMOA", "000DEMOB")
    assert {i.split("_")[0] for i in mismatch["evidence_ids"]} == {"WEB", "QR"}
    assert checks["ACCOUNT_POLICY"]["status"] == "MISMATCH"


@pytest.mark.parametrize("field,value,code", [("amount", 42, "QR_AMOUNT_MISMATCH"),
                                             ("bank_bin", "000001", "QR_BANK_MISMATCH")])
def test_grounded_web_mismatch(scan, field, value, code):
    scan["extracted"][field] = value
    scan["extracted"]["evidence_quotes"][field] = str(value)
    assert verify(scan, "RED")[code]["expected"] == value


def test_independent_conflict_even_when_school_unknown(scan):
    scan["university"] = None
    scan["qr"] = decode_qr((DEMO / "assets/account-b.png").read_bytes())
    verify(scan, "RED")


@pytest.mark.parametrize("field,value", [("same_payment_request", None), ("same_payment_request", False)])
def test_do_not_combine_ambiguous_requests(scan, field, value):
    scan["extracted"][field] = value
    scan["qr"] = decode_qr((DEMO / "assets/account-b.png").read_bytes())
    verify(scan, "YELLOW")


def test_amount_and_evidence_gaps(scan):
    scan["qr"]["amount"] = None
    verify(scan, "YELLOW")
    scan["extracted"]["amount"] = None
    verify(scan, "GREEN")
    scan["extracted"]["amount_required"] = True
    verify(scan, "YELLOW")


def test_missing_grounding(scan):
    scan["extracted"]["evidence_quotes"].pop("account")
    scan["extracted"]["account"] = "other"
    verify(scan, "YELLOW")


def test_policy_only_with_applicable_evidence(scan):
    school = scan["university"]
    school.account_policy.kind = "no_direct_transfer"
    school.account_policy.accounts = []
    verify(scan, "RED")
    policy_source = next(s for s in school.evidence if s.scope == "tuition_policy")
    policy_source.valid_until = date(2026, 12, 11)
    verify(scan, "YELLOW")
    policy_source.valid_until = None
    policy_source.scope = "domain"
    verify(scan, "YELLOW")


def test_unlisted_virtual_account_without_exclusive_policy(scan):
    scan["university"].account_policy = None
    scan["qr"]["account"] = scan["extracted"]["account"] = "VIRTUAL001"
    scan["extracted"]["evidence_quotes"]["account"] = "Tài khoản VIRTUAL001"
    verify(scan, "YELLOW")


@pytest.mark.parametrize("url,status", [
    ("http://partner.localhost/tuition", "GREEN"), ("http://partner.localhost/tuition-extra", "YELLOW"),
    ("https://school.localhost.example.org/tuition", "YELLOW"), ("http://impostor.localhost/", "RED"),
    ("http://partner.localhost/tuition?next=/", "YELLOW"), ("http://unknown.localhost", "YELLOW"),
])
def test_page_host_and_partner_scope(scan, url, status):
    scan["domain"] = {"url": url}
    verify(scan, status)


@pytest.mark.parametrize("url,status", [
    ("http://school.localhost:8000/demo/valid.html", "GREEN"),
    ("http://impostor.localhost:8000/demo/fake-domain.html", "RED"),
    ("https://school.localhost.example.org:8443/tuition", "YELLOW"),
])
def test_demo_page_served_by_dev_server_port(scan, url, status):
    scan["domain"] = {"url": url}
    verify(scan, status)


def test_official_hosts_keep_default_ports():
    school = find_university("HCMUTE", mode="official")
    assert check_location("https://fpo.hcmute.edu.vn/", school, TODAY)[0] == "PASS"
    assert check_location("https://fpo.hcmute.edu.vn:8443/", school, TODAY)[0] == "UNKNOWN"
    assert check_location("https://e-bills.vn/pay/hcmute", school, TODAY, destination=True)[0] == "PASS"
    assert check_location("https://e-bills.vn:8443/pay/hcmute", school, TODAY, destination=True)[0] == "UNKNOWN"


def test_demo_qr_destination_keeps_default_port():
    school = find_university("DEMO", mode="demo")
    assert check_location("http://partner.localhost/tuition", school, TODAY, destination=True)[0] == "PASS"
    assert check_location("http://partner.localhost:8000/tuition", school, TODAY, destination=True)[0] == "UNKNOWN"


@pytest.mark.parametrize("url,status", [
    ("http://partner.localhost/tuition", "GREEN"), ("http://impostor.localhost/", "RED"),
    ("http://school.localhost/tuition", "YELLOW"), ("https://unknown.example", "YELLOW"),
    ("http://partner.localhost:8081/tuition", "YELLOW"), ("http://partner.localhost@elsewhere.example/tuition", "YELLOW"),
])
def test_url_qr_requires_scoped_channel(scan, url, status):
    scan["qr"] = classify_qr(url)
    ctx = scan["extracted"]
    ctx.update(method="URL", account=None, bank_bin=None, amount=None)
    ctx["evidence_quotes"]["method"] = "cổng thanh toán"
    verify(scan, status)
    if status == "GREEN":
        ctx["amount_required"] = True
        verify(scan, "YELLOW")


@pytest.mark.parametrize("qr", [decode_qr(None), decode_qr(b"invalid"), classify_qr("ghi chú"),
                                classify_qr("0002016304FFFF")])
def test_unusable_qr_abstains(scan, qr):
    scan["qr"] = qr
    verify(scan, "YELLOW")


def test_registry_isolation_and_unverified_official_destination(scan, monkeypatch):
    monkeypatch.delenv("TRUSTGATE_DATA_MODE", raising=False)
    assert find_university("DEMO") is None
    for school_id in ("HCMUT", "HCMUTE"):
        school = find_university(school_id)
        scan.update(university=school, domain={"hostname": school.official_domains[0].hostname})
        scan["extracted"]["university_id"] = school.id
        scan["extracted"]["evidence_quotes"]["university_name"] = school.name
        verify(scan, "YELLOW")
    monkeypatch.setenv("TRUSTGATE_DATA_MODE", "demo")
    assert find_university("HCMUT") is None
    assert find_university("DEMO") is not None
