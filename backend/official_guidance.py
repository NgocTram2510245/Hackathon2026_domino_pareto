"""Read tuition guidance from official, preconfigured registry URLs."""

import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from functools import lru_cache
from html.parser import HTMLParser
from io import BytesIO
from time import monotonic
from urllib.parse import urlsplit

import httpx
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from backend.knowledge_base import Source, University

MAX_DOCUMENT_BYTES = 1_500_000
MAX_PDF_PAGES = 8
CACHE_SECONDS = 300
_IGNORED = {"aside", "footer", "form", "iframe", "nav", "noscript", "script", "style", "template"}
_BLOCKS = {"article", "br", "div", "h1", "h2", "h3", "h4", "li", "main", "p", "section", "tr"}
_TRANSFER_RESTRICTION = re.compile(r"không thanh toán học phí (?:bằng hình thức )?chuyển khoản qua ngân hàng[.!]?", re.I)


@dataclass(frozen=True)
class OfficialGuidance:
    source: Source | None = None
    quote: str | None = None
    retrieved_at: str | None = None
    payment_url: str | None = None
    blocks_direct_transfer: bool = False


class _DocumentText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paragraphs = []
        self._parts = []
        self._ignored = []

    def _flush(self):
        paragraph = " ".join("".join(self._parts).split())
        if paragraph:
            self.paragraphs.append(paragraph)
        self._parts.clear()

    def handle_starttag(self, tag, attrs):
        if tag in _IGNORED:
            self._ignored.append(tag)
        elif tag in _BLOCKS and not self._ignored:
            self._flush()

    def handle_endtag(self, tag):
        if self._ignored:
            if tag == self._ignored[-1]:
                self._ignored.pop()
        elif tag in _BLOCKS:
            self._flush()

    def handle_data(self, data):
        if not self._ignored:
            self._parts.append(data)

    def close(self):
        super().close()
        self._flush()


@lru_cache(maxsize=24)
def _read_document(url: str, cache_window: int) -> tuple[tuple[str, ...], str]:
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username is not None or parts.port not in (None, 443):
        raise ValueError("Official guidance requires an HTTPS source URL")

    with httpx.stream(
        "GET", url, follow_redirects=False, trust_env=False, timeout=httpx.Timeout(5, connect=2),
        headers={"Accept": "text/html, application/pdf", "Accept-Encoding": "identity"},
    ) as response:
        response.raise_for_status()
        content_type = response.headers.get("content-type", "").partition(";")[0].strip().lower()
        if content_type not in {"text/html", "application/pdf"}:
            raise ValueError("Unsupported official guidance format")
        content = bytearray()
        for chunk in response.iter_bytes():
            if len(content) + len(chunk) > MAX_DOCUMENT_BYTES:
                raise ValueError("Official guidance document exceeds the response limit")
            content.extend(chunk)
        encoding = response.encoding or "utf-8"

    if content_type == "application/pdf":
        reader = PdfReader(BytesIO(content))
        paragraphs = tuple(
            " ".join(line.split())
            for index in range(min(len(reader.pages), MAX_PDF_PAGES))
            for line in reader.pages[index].extract_text().splitlines()
            if line.strip()
        )
    else:
        parser = _DocumentText()
        parser.feed(content.decode(encoding, errors="replace"))
        parser.close()
        paragraphs = tuple(parser.paragraphs)
    return paragraphs, datetime.now(timezone.utc).isoformat(timespec="seconds")


def inspect_official_guidance(school: University, today: date) -> OfficialGuidance:
    payment_urls = {f"https://{entry.hostname}{entry.path}" for entry in school.payment_channels
                    if school.source(entry, "tuition_channel", today)}
    for source in school.evidence:
        if (source.synthetic or not source.source_url or source.scope not in {"tuition_policy", "tuition_channel"}
                or not source.applies(source.scope, today)):
            continue
        try:
            paragraphs, retrieved_at = _read_document(source.source_url, int(monotonic() // CACHE_SECONDS))
        except (httpx.HTTPError, ValueError, LookupError, PdfReadError):
            continue

        if source.scope == "tuition_policy":
            quote = next((p for p in paragraphs if _TRANSFER_RESTRICTION.fullmatch(p)), None)
            if quote:
                return OfficialGuidance(source, quote, retrieved_at, blocks_direct_transfer=True)

        if source.scope == "tuition_channel":
            for paragraph in paragraphs:
                links = (token.rstrip(".,;:!?)\"]") for token in re.findall(r"https://[^\s<>]+", paragraph))
                payment_url = next((token for token in links if token in payment_urls), None)
                if payment_url:
                    return OfficialGuidance(source, paragraph, retrieved_at, payment_url=payment_url)
            if source.source_url in payment_urls:
                # A registered partner portal may describe itself without restating its own URL.
                quote = next((p for p in paragraphs if "học phí" in p.casefold()
                              and "thanh toán" in p.casefold()
                              and re.search(rf"\b{re.escape(school.id)}\b", p, re.I)), None)
                if quote:
                    return OfficialGuidance(source, quote, retrieved_at, payment_url=source.source_url)

    return OfficialGuidance()
