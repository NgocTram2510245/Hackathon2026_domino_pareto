"""Bounded retrieval of HTML/PDF from the server-owned university allowlist."""

import hashlib
import http.client
import ipaddress
import json
import re
import socket
import ssl
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from io import BytesIO
from time import monotonic
from urllib.parse import quote, urljoin, urlsplit

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from backend.knowledge_base import DATA
from backend.obligation_claim import normalize_text
from backend.official_guidance import _DocumentText
from backend.obligation_models import SourceCheck

TLS = ssl.create_default_context()
MAX_PAGES = 12
MAX_TEXT = 100_000


@dataclass(frozen=True)
class Document:
    url: str | None
    content_hash: str
    title: str
    passages: tuple[tuple[int | None, str], ...]
    retrieved_at: datetime
    links: tuple[tuple[str, str], ...] = ()
    synthetic: bool = False
    parent_url: str | None = None
    text_complete: bool = True


@lru_cache(maxsize=1)
def source_registry():
    return json.loads((DATA / "official_payment_sources.json").read_text(encoding="utf-8"))


def allowed_url(url, hosts):
    if len(url) > 2048 or re.search(r"[\x00-\x20\x7f\\]", url):
        return None
    try:
        parts = urlsplit(url)
        if (parts.scheme == "https" and parts.hostname in hosts
                and parts.username is None and parts.password is None and parts.port in (None, 443)):
            return parts
    except ValueError:
        pass
    return None


def same_page(url, scanned):
    if not scanned:
        return False
    a, b = urlsplit(url), urlsplit(scanned)
    return a.hostname == b.hostname and a.path.rstrip("/") == b.path.rstrip("/")


def public_address(host):
    addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(addr[4][0]).is_global
                            or ipaddress.ip_address(addr[4][0]).is_multicast for addr in addresses):
        raise ValueError("Address outside the public web")
    return addresses[0][4][0]


class PublicHTTPSConnection(http.client.HTTPSConnection):
    def connect(self):
        # Pin the checked IP while preserving hostname verification and TLS SNI.
        raw = socket.create_connection((public_address(self.host), 443), timeout=self.timeout)
        try:
            self.sock = TLS.wrap_socket(raw, server_hostname=self.host)
        except OSError:
            raw.close()
            raise


class NoticeHTML(_DocumentText):
    def __init__(self):
        super().__init__()
        self.links = []
        self.title = ""
        self.in_title = False
        self.anchor = None
        self.anchor_text = []
        self.heading_start = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in {"h1", "title"} and not self.title:
            self.in_title = True
        if tag == "a" and attrs.get("href") and len(self.links) < 250:
            self.anchor, self.anchor_text = attrs["href"], []
        if tag in {"iframe", "embed", "object"}:
            link = attrs.get("src") or attrs.get("data") or ""
            if re.search(r"\.pdf(?:$|[?#])", link, re.I) and len(self.links) < 250:
                self.links.append((link, "PDF"))
        if tag in {"td", "th"} and not self._ignored:
            self._parts.append(" ")
        super().handle_starttag(tag, attrs)
        if tag == "h1" and self.heading_start is None and not self._ignored:
            self.heading_start = len(self.paragraphs)

    def handle_endtag(self, tag):
        if tag in {"h1", "title"}:
            self.in_title = False
        if tag == "a" and self.anchor:
            self.links.append((self.anchor, " ".join(self.anchor_text)[:300]))
            self.anchor = None
        super().handle_endtag(tag)

    def handle_data(self, data):
        if self.in_title:
            self.title += data.strip()[:240]
        if self.anchor:
            self.anchor_text.append(data)
        super().handle_data(data)


def extract_document(url, mime, body, encoding="utf-8", *, synthetic=False):
    links = ()
    complete = True
    if mime == "application/pdf":
        if not body.startswith(b"%PDF-"):
            raise ValueError("Missing PDF signature")
        pdf = PdfReader(BytesIO(body))
        title = str(pdf.metadata.title or "") if pdf.metadata else ""
        pages = [(pdf.pages[index].extract_text() or "") for index in range(min(len(pdf.pages), MAX_PAGES))]
        complete = len(pdf.pages) <= MAX_PAGES and all(page.strip() and len(page) <= MAX_TEXT for page in pages)
        passages = tuple((index + 1, " ".join(line.split())) for index, page in enumerate(pages)
                         for line in page[:MAX_TEXT].splitlines() if line.strip())
    else:
        parser = NoticeHTML()
        parser.feed(body.decode(encoding, errors="replace"))
        parser.close()
        title = parser.title
        lines = parser.paragraphs[parser.heading_start or 0:]
        end = next((i for i, line in enumerate(lines) if normalize_text(line) in {
            "truy cap nhanh", "bai viet lien quan", "tin tuc noi bat", "dang ky nhan ban tin"
        }), len(lines))
        passages = tuple((None, line) for line in dict.fromkeys(lines[:end]))
        links = tuple((urljoin(url, href), label) for href, label in parser.links) if url else ()
    if not passages:
        raise ValueError("No readable text")
    fallback_title = next((line for _, line in passages if len(line) >= 12), passages[0][1])
    return Document(url, hashlib.sha256(body).hexdigest(), (title or fallback_title)[:240],
                    passages[:2000], datetime.now(timezone.utc), links, synthetic,
                    text_complete=complete and len(passages) <= 2000)


def fetch_document(url, hosts, scanned, deadline, max_bytes):
    original = url
    http_status = None
    for _ in range(3):
        parts = allowed_url(url, hosts)
        if not parts or same_page(url, scanned):
            return None, SourceCheck(url=original, status="SOURCE_REJECTED", http_status=http_status)
        remaining = deadline - monotonic()
        if remaining <= 0:
            break
        target = quote(parts.path or "/", safe="/%:@!$&'()*+,;=-._~")
        if parts.query:
            target += "?" + quote(parts.query, safe="=%&;/:?+,-._~")
        conn = PublicHTTPSConnection(parts.hostname, timeout=min(2.5, remaining))
        try:
            conn.request("GET", target, headers={"Accept": "text/html, application/pdf",
                                                "Accept-Encoding": "identity", "User-Agent": "SafeGateAI/1.0"})
            with conn.getresponse() as response:
                http_status = response.status
                if response.status in {301, 302, 303, 307, 308} and response.getheader("Location"):
                    url = urljoin(url, response.getheader("Location"))
                    continue
                if response.status != 200:
                    break
                mime = response.headers.get_content_type()
                if mime not in {"text/html", "application/pdf"} or response.getheader("Content-Encoding") not in (None, "identity"):
                    return None, SourceCheck(url=url, status="DOCUMENT_UNREADABLE", http_status=http_status)
                body = bytearray()
                while chunk := response.read1(32_768):
                    body.extend(chunk)
                    if len(body) > max_bytes or monotonic() > deadline:
                        return None, SourceCheck(url=url, status="DOCUMENT_UNREADABLE", http_status=http_status)
                try:
                    document = extract_document(url, mime, body, response.headers.get_content_charset("utf-8"))
                except (PdfReadError, ValueError, LookupError, RecursionError, OSError, TypeError):
                    return None, SourceCheck(url=url, status="DOCUMENT_UNREADABLE", http_status=http_status)
                return document, SourceCheck(url=url, status="READ", http_status=http_status)
        except ValueError:
            return None, SourceCheck(url=original, status="SOURCE_REJECTED", http_status=http_status)
        except (OSError, http.client.HTTPException):
            break
        finally:
            conn.close()
    return None, SourceCheck(url=original, status="SOURCE_UNAVAILABLE", http_status=http_status)
