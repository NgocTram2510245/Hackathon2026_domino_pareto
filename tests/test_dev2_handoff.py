import base64
import json
from datetime import date

import pytest
from pydantic import BaseModel

from backend.knowledge_base import find_bank, find_university
from backend.verification import verify_payment
from backend.verifier import determine_status, verify_consistency
from demo.verify_qr import DEMO
from eval.dev2_fixtures import qr_png

TODAY = date(2026, 12, 12)


class CheckedDomain(BaseModel):
    hostname: str
    status: str


def test_green_requires_every_required_check_even_when_existing_checks_pass():
    checks = [{"code": "QR_READ", "status": "PASS"}]
    assert determine_status(checks, {"QR_READ", "QR_DESTINATION"}) == "YELLOW"
    assert determine_status([], set()) == "YELLOW"
    checks.append({"code": "QR_ACCOUNT_MISMATCH", "status": "MISMATCH"})
    assert determine_status(checks, {"QR_DESTINATION"}) == "RED"


@pytest.fixture
def context():
    ctx = json.loads((DEMO / "dev2_context.json").read_text("utf-8"))["extracted"]
    ctx.pop("same_payment_request")
    return ctx


def scan(image, ctx, *, selected=True, mode="demo", domain=None):
    return verify_payment(domain or {"url": "http://school.localhost/tuition"}, ctx, image,
                          same_payment_request=selected, data_mode=mode, today=TODAY)


def get_check(result, code):
    return next(c for c in result["checks"] if c["code"] == code)


def test_dev1_pydantic_domain_and_base64_contract(context):
    from pydantic import RootModel

    domain = CheckedDomain(hostname="school.localhost", status="MATCH")
    image = "data:image/png;base64," + base64.b64encode((DEMO / "assets/account-b.png").read_bytes()).decode()
    result = scan(image, RootModel[dict](context), domain=domain)
    assert json.loads(json.dumps(result, allow_nan=False)) == result
    assert result["status"] == "RED" and result["domain"] == domain.model_dump()
    c = get_check(result, "QR_ACCOUNT_MISMATCH")
    refs = [e for e in result["evidence"] if e["id"] in c["evidence_ids"]]
    assert {(e["source"], e["field"], e["value"]) for e in refs} == {
        ("WEBSITE_TEXT", "account", "000DEMOA"), ("QR_DECODER", "account", "000DEMOB")}


def test_server_controls_scope_even_if_extract_contains_flags(context, monkeypatch):
    image = (DEMO / "assets/account-b.png").read_bytes()
    context.update(same_payment_request=True, data_mode="demo")
    assert scan(image, context, selected=False)["status"] == "YELLOW"
    monkeypatch.delenv("TRUSTGATE_DATA_MODE", raising=False)
    result = verify_payment(None, context, None, same_payment_request=False, today=TODAY)
    assert result["data_mode"] == "official" and result["university"] is None


@pytest.mark.parametrize("missing", ["bank_bin", "account"])
def test_partial_contract_never_contradicts_exclusive_policy(context, missing):
    school = find_university("DEMO", mode="demo")
    qr = {"status": "DECODED", "type": "VIETQR", "crc_valid": True,
          "account": "000DEMOA", "bank_bin": "000000", "amount": context["amount"]}
    del qr[missing]
    result = verify_consistency({"url": "http://school.localhost"}, context, qr, school,
                                same_payment_request=True, today=TODAY)
    assert result["status"] == "YELLOW"
    assert get_check(result, "ACCOUNT_POLICY")["status"] == "UNKNOWN"


@pytest.mark.parametrize("name,expected", [("  vietCOMbank ", "970436"), ("ocb", "970448"),
                                          ("Ngan hang TMCP Dau tu va Phat trien Viet Nam", "970418"),
                                          ("VCB hoặc BIDV", None), ("Unknown", None)])
def test_exact_bank_mapping(name, expected):
    assert (find_bank(name, TODAY) or {}).get("bank_bin") == expected


def test_bank_conflict_in_extraction_abstains(context):
    context.update(bank="BIDV")
    context["evidence_quotes"]["bank"] = "ngân hàng BIDV"
    result = scan((DEMO / "assets/account-a.png").read_bytes(), context)
    assert result["status"] == "YELLOW"
    assert get_check(result, "QR_BANK_UNKNOWN")["expected"] is None


def test_bank_mapping_cites_both_claim_and_dictionary(context):
    context.update(bank="BIDV", bank_bin=None)
    context["evidence_quotes"]["bank"] = "ngân hàng BIDV"
    result = scan((DEMO / "assets/account-a.png").read_bytes(), context)
    check = get_check(result, "QR_BANK_MISMATCH")
    assert (check["expected"], check["actual"]) == ("970418", "000000")
    refs = {e["source"] for e in result["evidence"] if e["id"] in check["evidence_ids"]}
    assert refs == {"BANK_DIRECTORY", "WEBSITE_TEXT", "QR_DECODER"}


def test_official_policy_requires_grounded_payment_flow(context):
    context.update(university_id="HCMUT", university_name="HCMUT", payment_flow="DIRECT_OUTSIDE_PORTAL")
    context["evidence_quotes"]["university_name"] = "HCMUT"
    args = dict(mode="official", domain={"url": "https://mybk.hcmut.edu.vn/"})
    image = (DEMO / "assets/account-a.png").read_bytes()
    assert scan(image, context, **args)["status"] == "YELLOW"
    context["evidence_quotes"]["payment_flow"] = "Chuyển khoản trực tiếp ngoài cổng để đóng học phí."
    result = scan(image, context, **args)
    c = get_check(result, "ACCOUNT_POLICY")
    assert result["status"] == "RED" and c["status"] == "MISMATCH"
    assert any(e.get("registry_id") == "MYBK-TUITION" and not e["synthetic"]
               for e in result["evidence"] if e["id"] in c["evidence_ids"])


def test_known_domain_without_claim_is_domain_only():
    result = scan(None, None, mode="official", domain={"url": "https://fpo.hcmute.edu.vn/"})
    assert result["status"] == "YELLOW"
    assert get_check(result, "PAGE_DOMAIN")["status"] == "PASS"
    assert get_check(result, "UNIVERSITY")["status"] == "UNKNOWN"


def test_qr_url_is_not_bound_to_an_unselected_request(context):
    result = scan(qr_png("http://impostor.localhost/tuition"), context, selected=False)
    assert result["qr"]["status"] == "DECODED"
    assert result["status"] == "YELLOW" and get_check(result, "QR_URL")["status"] == "UNKNOWN"
