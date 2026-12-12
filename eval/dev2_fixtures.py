"""Synthetic inputs for evaluation. Expected outcomes live in a separate file."""

import json
from binascii import crc_hqx

import cv2
import numpy as np

from demo.verify_qr import DEMO


def web_fixture(case):
    name = case.get("context_file") or (
        "dev2_portal_context.json" if case.get("context") == "portal" else "dev2_context.json")
    context = json.loads((DEMO / name).read_text("utf-8"))
    extracted = context["extracted"]
    quotes = extracted["evidence_quotes"]
    if "school_id" in case:
        extracted["university_id"] = case["school_id"]
    for field, (value, quote) in case.get("fields", {}).items():
        old = quotes.pop(field, None)
        if old:
            context["page_text"] = context["page_text"].replace(old, quote or "")
        elif quote:
            context["page_text"] += " " + quote
        if quote:
            quotes[field] = quote
        extracted[field] = value
    assert all(q in context["page_text"] for q in quotes.values())
    return context


def qr_png(payload):
    modules = cv2.QRCodeEncoder_create().encode(payload)
    quiet = cv2.copyMakeBorder(modules, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255)
    pixels = cv2.resize(quiet, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST)
    return cv2.imencode(".png", pixels)[1].tobytes()


def image_fixture(case):
    if "qr_text" in case:
        return qr_png(case["qr_text"])
    kind = case["image"]
    assets = DEMO / "assets"
    if kind.endswith(".png"):
        return (assets / kind).read_bytes()
    if kind == "invalid":
        return b"invalid image"
    if kind in {"blur", "multiple"}:
        frame = cv2.imread(str(assets / "account-a.png"), cv2.IMREAD_GRAYSCALE)
        if kind == "blur":
            frame = cv2.GaussianBlur(frame, (81, 81), 25)
        else:
            other = cv2.imread(str(assets / "account-b.png"), cv2.IMREAD_GRAYSCALE)
            frame = np.hstack([frame, other])
        return cv2.imencode(".png", frame)[1].tobytes()
    if kind not in {"virtual", "bad-crc", "static-no-amount"}:
        raise ValueError(f"Unknown QR fixture {kind}")
    account = "VIRTUALDEMO" if kind == "virtual" else "000DEMOA"
    beneficiary = f"000600000001{len(account):02}{account}"
    merchant = f"0010A00000072701{len(beneficiary):02}{beneficiary}0208QRIBFTTA"
    amount = "" if kind == "static-no-amount" else "540812500000"
    body = f"00020101021138{len(merchant):02}{merchant}5303704{amount}5802VN6304"
    crc = crc_hqx(body.encode(), 0xFFFF)
    if kind == "bad-crc":
        crc ^= 1
    return qr_png(body + f"{crc:04X}")
