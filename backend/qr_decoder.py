"""Decode uploaded images and classify exact QR text without visiting links."""

import base64
import binascii
from io import BytesIO
from urllib.parse import urlsplit

import cv2
import numpy as np
from PIL import Image

from backend.vietqr_parser import parse_vietqr, qr_result

MAX_BYTES = 3 * 1024 * 1024
MAX_PIXELS = 8_000_000
MAX_SIDE = 8192
MIME_FORMATS = {"data:image/png;base64": "PNG", "data:image/jpeg;base64": "JPEG"}


def classify_qr(payload: str) -> dict:
    if payload.startswith("0002"):
        return parse_vietqr(payload)
    try:
        parts = urlsplit(payload)
        if parts.scheme in {"http", "https"} and parts.hostname:
            return qr_result("DECODED", "URL", url=payload)
    except ValueError:
        return qr_result("UNSUPPORTED", "UNSUPPORTED", "INVALID_URL")
    if parts.scheme or not payload.isprintable():
        return qr_result("UNSUPPORTED", "UNSUPPORTED", "UNSUPPORTED_FORMAT")
    return qr_result("UNSUPPORTED", "TEXT", "NON_PAYMENT_TEXT")


def _image_bytes(image):
    if isinstance(image, bytes):
        return image, None
    if not isinstance(image, str) or len(image) > 4 * ((MAX_BYTES + 2) // 3) + 32:
        raise ValueError
    expected_format = None
    if image.startswith("data:"):
        header, _, image = image.partition(",")
        expected_format = MIME_FORMATS.get(header.lower())
        if not expected_format:
            raise ValueError
    return base64.b64decode(image, validate=True), expected_format


def _try_frame(detector: cv2.QRCodeDetector, frame: np.ndarray) -> tuple[bool, str | None]:
    found, points = detector.detectMulti(frame)
    if found and len(points) > 1:
        return True, None
    value, _, _ = detector.detectAndDecode(frame)
    return False, value or None


def _pad_quiet_zone(image: np.ndarray) -> np.ndarray:
    pad = max(20, min(48, min(image.shape[:2]) // 8))
    return cv2.copyMakeBorder(image, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255)


def _recovery_frames(gray: np.ndarray):
    """Generate preprocessed frames only when fast-path decoding misses degraded QR images."""
    padded = _pad_quiet_zone(gray)
    yield padded
    if max(gray.shape) <= 640:
        up = cv2.resize(padded, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
        yield up
        _, up_otsu = cv2.threshold(up, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        yield up_otsu
    _, otsu = cv2.threshold(padded, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    yield otsu
    blurred = cv2.GaussianBlur(padded, (3, 3), 0)
    block = min(51, max(11, (min(padded.shape) // 8) | 1))
    yield cv2.adaptiveThreshold(blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, block, 5)
    yield 255 - padded


def decode_qr(image: bytes | str | None) -> dict:
    if image is None:
        return qr_result("NOT_PROVIDED")
    try:
        raw, expected = _image_bytes(image)
        if not 0 < len(raw) <= MAX_BYTES:
            raise ValueError
        with Image.open(BytesIO(raw), formats=("JPEG", "PNG")) as header:
            if expected and header.format != expected:
                raise ValueError
            if (header.width * header.height > MAX_PIXELS or max(header.size) > MAX_SIDE
                    or getattr(header, "n_frames", 1) != 1):
                raise ValueError
            header.verify()
        gray = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_GRAYSCALE)
        if gray is None:
            raise ValueError
    except (ValueError, binascii.Error, OSError, SyntaxError,
            Image.DecompressionBombError, cv2.error):
        return qr_result("INVALID_IMAGE", reason="INVALID_OR_OVERSIZED_IMAGE")

    detector = cv2.QRCodeDetector()
    try:
        frames = [gray]
        if min(gray.shape) >= 32:
            # Finder-pattern detection can fail at the original module pitch,
            # including on otherwise pristine, small QR screenshots.
            scale = min(0.75, 1400 / max(gray.shape))
            size = (max(1, round(gray.shape[1] * scale)), max(1, round(gray.shape[0] * scale)))
            frames.append(cv2.resize(gray, size, interpolation=cv2.INTER_AREA))
        # Check both scales before accepting a single destination.
        values = set()
        for frame in frames:
            multi, value = _try_frame(detector, frame)
            if multi:
                return qr_result("UNREADABLE", reason="SELECT_ONE_QR")
            if value:
                values.add(value)
        if len(values) > 1:
            return qr_result("UNREADABLE", reason="SELECT_ONE_QR")
        if values:
            return classify_qr(values.pop())

        for frame in _recovery_frames(gray):
            multi, value = _try_frame(detector, frame)
            if multi:
                return qr_result("UNREADABLE", reason="SELECT_ONE_QR")
            if value:
                return classify_qr(value)
    except (UnicodeError, cv2.error):
        pass
    return qr_result("UNREADABLE", reason="NO_READABLE_QR")
