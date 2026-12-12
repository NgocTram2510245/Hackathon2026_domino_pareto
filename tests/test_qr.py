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
    assert (qr["status"], qr["account"], qr["bank_bin"], qr["amount"]) == (
        "DECODED", "000DEMOA", "000000", None)


@pytest.mark.parametrize("body", [
    BODY.replace("3852", "3851"), BODY + "5303704", BODY.replace("0108", "0008"),
    BODY.replace("A000000727", "A000000000"), BODY.replace("QRIBFTTA", "QRIBFTTC"),
    BODY.replace("010211", "010212"), BODY.replace("5303704", "5303840"),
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
