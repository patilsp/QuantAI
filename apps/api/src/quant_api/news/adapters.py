"""News provider adapter interface & official RSS/Atom parser (HTTPS-only, XSS-sanitized)."""

import html
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Protocol
from urllib.parse import urlsplit

import httpx

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")


@dataclass(frozen=True, slots=True)
class RawNewsEntry:
    title: str
    source_url: str
    published_ts: datetime | None
    snippet: str | None
    raw_payload: dict[str, str | None]


class NewsProviderAdapter(Protocol):
    async def fetch(self, url: str) -> list[RawNewsEntry]: ...


def validate_https_url(raw_url: str) -> str:
    """Strictly require https:// URLs to prevent javascript:/file:/http SSRF or XSS."""
    cleaned = raw_url.strip()
    parts = urlsplit(cleaned)
    if parts.scheme.lower() != "https" or not parts.netloc:
        raise ValueError(f"Only valid https:// URLs are permitted: {raw_url!r}")
    return cleaned


def sanitize_plain_text(raw: str | None, *, max_length: int = 500) -> str:
    """Strip HTML tags, unescape entities, and collapse whitespace."""
    if not raw:
        return ""
    stripped = _HTML_TAG_RE.sub(" ", raw)
    unescaped = html.unescape(stripped)
    collapsed = _WHITESPACE_RE.sub(" ", unescaped).strip()
    return collapsed[:max_length]


def _parse_pub_date(raw: str | None) -> datetime | None:
    if not raw or not raw.strip():
        return None
    text = raw.strip()
    try:
        dt = parsedate_to_datetime(text)
        return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
    except (TypeError, ValueError):
        pass
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
    except ValueError:
        return None


def parse_rss_or_atom_xml(xml_text: str) -> list[RawNewsEntry]:
    """Parse standard RSS 2.0 or Atom XML safely using stdlib ElementTree."""
    root = ET.fromstring(xml_text)  # noqa: S314
    entries: list[RawNewsEntry] = []

    # RSS 2.0 <item> elements
    for item in root.findall(".//item"):
        title = sanitize_plain_text(item.findtext("title"), max_length=300)
        link = (item.findtext("link") or "").strip()
        if not title or not link:
            continue
        try:
            safe_url = validate_https_url(link)
        except ValueError:
            continue
        pub_raw = item.findtext("pubDate")
        desc = sanitize_plain_text(item.findtext("description"), max_length=1000) or None
        entries.append(
            RawNewsEntry(
                title=title,
                source_url=safe_url,
                published_ts=_parse_pub_date(pub_raw),
                snippet=desc,
                raw_payload={
                    "title": title,
                    "link": safe_url,
                    "pubDate": pub_raw,
                    "description": desc,
                },
            )
        )

    # Atom <entry> elements
    atom_ns = "{http://www.w3.org/2005/Atom}"
    for entry in root.findall(f".//{atom_ns}entry"):
        title = sanitize_plain_text(entry.findtext(f"{atom_ns}title"), max_length=300)
        link_el = entry.find(f"{atom_ns}link")
        href = (link_el.attrib.get("href") if link_el is not None else "") or ""
        if not title or not href:
            continue
        try:
            safe_url = validate_https_url(href)
        except ValueError:
            continue
        pub_raw = entry.findtext(f"{atom_ns}updated") or entry.findtext(f"{atom_ns}published")
        summary = sanitize_plain_text(entry.findtext(f"{atom_ns}summary"), max_length=1000) or None
        entries.append(
            RawNewsEntry(
                title=title,
                source_url=safe_url,
                published_ts=_parse_pub_date(pub_raw),
                snippet=summary,
                raw_payload={
                    "title": title,
                    "link": safe_url,
                    "updated": pub_raw,
                    "summary": summary,
                },
            )
        )

    return entries


class OfficialRssAdapter:
    """Async HTTP RSS/Atom fetcher for official RBI, SEBI, NSE, and approved wire feeds."""

    def __init__(
        self, *, http_client: httpx.AsyncClient | None = None, timeout: float = 10.0
    ) -> None:
        self._http_client = http_client
        self._timeout = timeout

    async def fetch(self, url: str) -> list[RawNewsEntry]:
        safe_url = validate_https_url(url)
        owned = self._http_client is None
        client = self._http_client or httpx.AsyncClient(
            timeout=self._timeout, follow_redirects=True
        )
        try:
            response = await client.get(safe_url, headers={"User-Agent": "QuantAI-NewsBot/0.1"})
            response.raise_for_status()
            return parse_rss_or_atom_xml(response.text)
        finally:
            if owned:
                await client.aclose()
