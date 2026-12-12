import base64
from binascii import crc_hqx
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image

from backend.qr_decoder import MAX_BYTES, classify_qr, decode_qr
from backend.vietqr_parser import parse_vietqr

ASSETS = Path(__file__).resolve().parents[1] / "demo" / "assets"
# Fixed vector independent of the parser or OpenCV encoder.
BODY = "00020101021138520010A000000727012200060000000108000DEMOA0208QRIBFTTA53037045802VN"


def with_crc(body):
    body += "6304"
    return body + f"{crc_hqx(body.encode(), 0xFFFF):04X}"


def test_static_without_amount():
    qr = parse_vietqr(BODY + "6304B4AA")
    assert qr["initiation_method"] == "11"
    assert (qr["status"], qr["account"], qr["bank_bin"], qr["amount"]) == (
        "DECODED", "000DEMOA", "000000", None)


def test_dynamic_account_vector_from_napas_section_6_1_3():
    qr = parse_vietqr("00020101021238570010A00000072701270006970403011300110123456780208"
                      "QRIBFTTA530370454061800005802VN62340107NPS68690819thanh toan don hang63042E2E")
    assert (qr["initiation_method"], qr["crc_valid"], qr["amount"]) == ("12", True, 180000)
    assert (qr["invoice_reference"], qr["description"]) == ("NPS6869", "thanh toan don hang")
    assert qr["payment_reference"] is None and qr["student_id"] is None


def test_dynamic_optional_and_prompted_fields_are_unknown():
    qr = parse_vietqr(with_crc(BODY.replace("010211", "010212") + "62070503***"))
    assert qr["status"] == "DECODED" and qr["initiation_method"] == "12"
    assert all(qr[key] is None for key in ("student_id", "payment_reference", "amount", "description"))


@pytest.mark.parametrize("image,reason,crc", [("bad-crc", "INVALID_CRC", False),
                                            ("unsupported", "UNSUPPORTED_SERVICE", True)])
def test_unusable_dynamic_image_discloses_no_payment_fields(image, reason, crc):
    qr = decode_qr((ASSETS / "dynamic" / f"{image}.png").read_bytes())
    assert (qr["status"], qr["reason"], qr["crc_valid"]) == ("UNSUPPORTED", reason, crc)
    assert all(qr[k] is None for k in ("account", "bank_bin", "amount", "description",
                                       "payment_reference", "invoice_reference", "student_id"))


@pytest.mark.parametrize("body", [
    BODY.replace("3852", "3851"), BODY + "5303704", BODY.replace("0108", "0008"),
    BODY.replace("A000000727", "A000000000"), BODY.replace("QRIBFTTA", "QRIBFTTC"),
    BODY.replace("010211", "010213"), BODY.replace("5303704", "5303840"),
    BODY.replace("5802VN", ""), BODY + "5403NaN", BODY + "54010",
    BODY + "54031.5", BODY.replace("0006000000", "0006ABCDEF"), BODY + "62040805",
    BODY + "63041234", BODY + "550202", BODY.replace("010211", ""),
])
def test_rejects_invalid_structure_and_unsupported_transfers(body):
    qr = parse_vietqr(with_crc(body))
    assert qr["status"] == "UNSUPPORTED"
    assert qr["account"] is None and qr["amount"] is None


def test_crc_covers_original_bytes_and_is_last():
    good = with_crc(BODY + "5406125.00")
    assert parse_vietqr(good)["amount"] == 125
    bad = parse_vietqr(good.replace("DEMOA", "DEMOB"))
    assert bad["reason"] == "INVALID_CRC" and bad["crc_valid"] is False
    assert parse_vietqr(good + "5901A")["reason"] == "INVALID_CRC_FIELD"


@pytest.mark.parametrize("name,account", [("a", "000DEMOA"), ("b", "000DEMOB")])
def test_demo_png_bytes_base64_and_data_uri(name, account):
    raw = (ASSETS / f"account-{name}.png").read_bytes()
    encoded = base64.b64encode(raw).decode()
    for image in (raw, encoded, "data:image/png;base64," + encoded):
        qr = decode_qr(image)
        assert qr["status"] == "DECODED" and qr["crc_valid"] is True
        assert (qr["account"], qr["bank_bin"], qr["amount"], qr["description"]) == (
            account, "000000", 12500000, "DEMO ONLY!")


def test_jpeg_and_multiple_codes():
    pictures = [cv2.imread(str(ASSETS / f"account-{x}.png"), cv2.IMREAD_GRAYSCALE) for x in "ab"]
    assert decode_qr(cv2.imencode(".jpg", pictures[0])[1].tobytes())["account"] == "000DEMOA"
    both = cv2.imencode(".png", np.hstack(pictures))[1].tobytes()
    assert decode_qr(both)["reason"] == "SELECT_ONE_QR"


@pytest.mark.parametrize("value", ["", "%%%=", b"text", b"0" * (MAX_BYTES + 1),
                                   "data:image/gif;base64,R0lGODlh"])
def test_invalid_upload(value):
    assert decode_qr(value)["status"] == "INVALID_IMAGE"


def test_dimensions_and_image_statuses():
    stream = BytesIO()
    Image.new("1", (3000, 3000)).save(stream, "PNG")
    assert decode_qr(stream.getvalue())["status"] == "INVALID_IMAGE"
    stream = BytesIO()
    Image.new("L", (100, 100), 255).save(stream, "PNG")
    assert decode_qr(stream.getvalue())["status"] == "UNREADABLE"
    assert decode_qr(None)["status"] == "NOT_PROVIDED"
    assert decode_qr("data:image/jpeg;base64," + base64.b64encode(stream.getvalue()).decode())["status"] == "INVALID_IMAGE"


@pytest.mark.parametrize("value,kind", [("https://partner.localhost/tuition", "URL"),
                                        ("lời nhắn", "TEXT"), ("tel:123", "UNSUPPORTED")])
def test_classify_non_vietqr(value, kind):
    assert classify_qr(value)["type"] == kind


def test_other_emvco_network_is_recognized_without_exposing_a_destination():
    qr = classify_qr(with_crc("00020101021126080004TEST5204599953038405802US5904Test6004City"))
    assert (qr["status"], qr["reason"], qr["crc_valid"]) == ("UNSUPPORTED", "UNSUPPORTED_EMVCO", True)
    assert qr["account"] is None and qr["amount"] is None


def _crop_tight(gray: np.ndarray) -> np.ndarray:
    ys, xs = np.where(gray < 128)
    return gray[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def test_decodes_tightly_cropped_qr_without_quiet_zone():
    gray = cv2.imread(str(ASSETS / "account-a.png"), cv2.IMREAD_GRAYSCALE)
    tight = _crop_tight(gray)
    encoded = cv2.imencode(".png", tight)[1].tobytes()
    qr = decode_qr(encoded)
    assert (qr["status"], qr["account"], qr["crc_valid"]) == ("DECODED", "000DEMOA", True)


def test_decodes_small_low_contrast_uneven_lighting_and_inverted_qr():
    gray = cv2.imread(str(ASSETS / "account-a.png"), cv2.IMREAD_GRAYSCALE)
    small = cv2.resize(gray, (96, 96), interpolation=cv2.INTER_AREA)
    low_contrast = np.clip(115 + (gray.astype(np.float32) / 255.0) * 60, 0, 255).astype(np.uint8)
    gradient = np.linspace(-65, 35, gray.shape[1], dtype=np.float32)[None, :]
    uneven = np.clip(gray.astype(np.float32) * 0.65 + 45 + gradient, 0, 255).astype(np.uint8)
    inverted = 255 - gray

    for variant in (small, low_contrast, uneven, inverted):
        encoded = cv2.imencode(".png", variant)[1].tobytes()
        qr = decode_qr(encoded)
        assert (qr["status"], qr["account"], qr["crc_valid"]) == ("DECODED", "000DEMOA", True)


def test_recovery_preserves_multi_qr_rejection():
    pictures = []
    for name in ("a", "b"):
        gray = _crop_tight(cv2.imread(str(ASSETS / f"account-{name}.png"), cv2.IMREAD_GRAYSCALE))
        low = np.clip(115 + (gray.astype(np.float32) / 255.0) * 60, 0, 255).astype(np.uint8)
        pictures.append(cv2.copyMakeBorder(low, 24, 24, 24, 24, cv2.BORDER_CONSTANT, value=175))
    both = cv2.imencode(".png", np.hstack(pictures))[1].tobytes()
    assert decode_qr(both)["reason"] == "SELECT_ONE_QR"
