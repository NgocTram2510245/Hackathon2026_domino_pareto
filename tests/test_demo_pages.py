"""Demo pages under demo/pages, scanned the way the Chrome extension reads them."""

import base64
import hashlib
import json
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend import verifier
from backend.main import app

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "demo" / "pages"
ASSETS = ROOT / "demo" / "assets"
client = TestClient(app)

SKIP = {"nav", "header", "footer", "aside", "form", "button", "script", "style", "noscript",
        "template", "iframe", "svg", "canvas", "dialog", "select", "textarea"}
BLOCKS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "dt", "dd", "figcaption", "blockquote",
          "pre", "tr", "div", "article", "section", "main", "figure", "table", "ul", "ol", "dl"}


class MainContent(HTMLParser):
    """Approximates extension/extractor.js: text of <main>, one block per paragraph."""

    def __init__(self):
        super().__init__()
        self.depth_main = 0
        self.depth_skip = 0
        self.blocks, self.images, self.current = [], [], []

    def handle_starttag(self, tag, attrs):
        if tag == "main":
            self.depth_main += 1
        if tag in SKIP:
            self.depth_skip += 1
        if tag in BLOCKS:
            self.flush()
        if tag == "img" and self.depth_main:
            self.images.append(dict(attrs))

    def handle_endtag(self, tag):
        if tag in BLOCKS:
            self.flush()
        if tag in SKIP:
            self.depth_skip -= 1
        if tag == "main":
            self.depth_main -= 1

    def handle_data(self, data):
        if self.depth_main and not self.depth_skip:
            self.current.append(data)

    def flush(self):
        text = " ".join("".join(self.current).split())
        if text:
            self.blocks.append(text)
        self.current = []


@pytest.fixture
def demo_mode(monkeypatch):
    class RegistryDate(date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 12)

    monkeypatch.setattr(verifier, "date", RegistryDate)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("TRUSTGATE_DATA_MODE", "demo")


@pytest.mark.parametrize("page,host,status,mismatch", [
    ("valid.html", "school", "GREEN", None),
    ("fake-domain.html", "impostor", "RED", "PAGE_DOMAIN"),
    ("qr-mismatch.html", "school", "RED", "QR_ACCOUNT_MISMATCH"),
    ("unknown.html", "unknown", "YELLOW", None),
])
def test_demo_page_as_read_by_the_extension(demo_mode, page, host, status, mismatch):
    parser = MainContent()
    parser.feed((PAGES / page).read_text(encoding="utf-8"))
    qr_src = next(img["src"] for img in parser.images if img.get("src", "").startswith("/demo/assets/"))
    image = (ASSETS / Path(qr_src).name).read_bytes()
    body = client.post("/api/scan", json={
        "source": "extension",
        "url": f"http://{host}.localhost:8000/demo/{page}",
        "page_text": "\n\n".join(parser.blocks),
        "qr_image_base64": base64.b64encode(image).decode(),
    }).json()
    assert body["status"] == status, body["summary"]
    if mismatch:
        assert any(check["code"] == mismatch and check["status"] == "MISMATCH" for check in body["checks"])


def test_demo_pages_are_labelled_and_collect_nothing():
    pages = list(PAGES.glob("*.html"))
    assert len(pages) == 5
    for page in pages:
        html = page.read_text(encoding="utf-8")
        assert "DEMO" in html
        assert "<form" not in html and "<input" not in html


def test_demo_pages_are_served_but_starter_endpoints_hidden_from_docs():
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/scan" in paths
    assert "/api/ingest" not in paths and "/api/items" not in paths
    assert client.get("/demo/").status_code == 200
    assert client.get("/demo/valid.html").status_code == 200
    assert client.get("/demo/assets/account-b.png").headers["content-type"] == "image/png"
    assert client.get("/demo/dev2_context.json").status_code == 404
    assert client.get("/").status_code == 200
    assert client.get("/static/app.js").headers["cache-control"] == "no-cache"
    assert "cache-control" not in client.get("/api/health").headers


def test_extension_id_in_run_demo_matches_manifest_key():
    """The pinned manifest key and the origin that run_demo.bat allows must describe the same extension."""
    manifest = json.loads((ROOT / "extension" / "manifest.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256(base64.b64decode(manifest["key"])).digest()[:16]
    extension_id = "".join(chr(ord("a") + int(nibble, 16)) for nibble in digest.hex())
    launcher = (ROOT / "run_demo.bat").read_text(encoding="ascii")
    assert f"chrome-extension://{extension_id}" in launcher
    assert manifest["host_permissions"] == ["http://127.0.0.1:8000/*"]
