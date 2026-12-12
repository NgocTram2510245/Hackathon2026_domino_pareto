"""Validate shared HTTP inputs and expectations against Dev 2 with guarded fixture claims."""

import base64
import json
from datetime import date

import pytest

from backend.verification import verify_payment
from demo.verify_qr import DEMO
from eval.scan_contract import FIXTURES, assert_verdict, read_fixture


def test_shared_inputs():
    cases = read_fixture("expected")
    assert len(cases) == 5
    assert {p.stem for p in FIXTURES.glob("*.json")} == set(cases) | {"expected"}
    matched = read_fixture("01-green-matched")
    swapped = read_fixture("02-red-swapped")
    assert matched | {"qr_image_base64": swapped["qr_image_base64"]} == swapped
    for name, image in [(matched, "account-a.png"), (swapped, "account-b.png")]:
        assert base64.b64decode(name["qr_image_base64"], validate=True) == (DEMO / "assets" / image).read_bytes()
    assert read_fixture("05-yellow-unpaired")["qr_image_base64"] == swapped["qr_image_base64"]


@pytest.mark.parametrize("name,expected", read_fixture("expected").items())
def test_core_on_shared_request(name, expected):
    request = read_fixture(name)
    assert set(request) == {"url", "page_text", "source", "qr_image_base64"}
    assert request["source"] in {"web", "extension"}
    ctx = None
    if request["page_text"]:
        ctx = json.loads((DEMO / "dev2_context.json").read_text("utf-8"))["extracted"]
        ctx.pop("same_payment_request")
        if name == "04-yellow-manual":
            ctx["method"] = "BANK_TRANSFER"
            ctx["evidence_quotes"]["method"] = "chuyển khoản thủ công"
        if name == "05-yellow-unpaired":
            ctx["account"] = None
            ctx["evidence_quotes"].pop("account")
            ctx["evidence_quotes"]["action"] = "đóng 12.500.000 VND"
        assert all(q in request["page_text"] for q in ctx["evidence_quotes"].values())
    result = verify_payment({"url": request["url"], "hostname": "school.localhost", "status": "MATCH"},
                            ctx, request["qr_image_base64"], data_mode="demo", today=date(2026, 12, 12),
                            same_payment_request=name in {"01-green-matched", "02-red-swapped"})
    assert_verdict(result, request, expected)
