from __future__ import annotations

import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from html import unescape

from app.config import Settings, get_settings
from app.models import EvidenceCaptureStatus, EvidenceItem, utc_now


class EvidenceFetchError(RuntimeError):
    pass


@dataclass
class EvidenceFetchResult:
    final_url: str
    title: str | None
    canonical_url: str | None
    domain: str | None
    meta_description: str | None
    summary: str | None


def _extract_tag_text(html: str, pattern: str) -> str | None:
    match = re.search(pattern, html, flags=re.IGNORECASE | re.DOTALL)
    if not match:
        return None
    return unescape(match.group(1).strip())


def _html_to_text(html: str) -> str:
    without_scripts = re.sub(r"<script\b[^>]*>.*?</script>", " ", html, flags=re.IGNORECASE | re.DOTALL)
    without_styles = re.sub(r"<style\b[^>]*>.*?</style>", " ", without_scripts, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<[^>]+>", " ", without_styles)
    text = unescape(text)
    return re.sub(r"\s+", " ", text).strip()


class EvidenceFetchService:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()

    def fetch_url(self, source_url: str) -> EvidenceFetchResult:
        request = urllib.request.Request(
            source_url,
            headers={
                "User-Agent": self.settings.fetch_user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.settings.fetch_timeout_seconds) as response:
                raw = response.read()
                final_url = response.geturl()
                charset = response.headers.get_content_charset() or "utf-8"
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
            raise EvidenceFetchError(str(exc)) from exc

        html = raw.decode(charset, errors="replace")
        parsed_url = urllib.parse.urlparse(final_url)
        title = _extract_tag_text(html, r"<title[^>]*>(.*?)</title>")
        meta_description = _extract_tag_text(
            html,
            r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']',
        ) or _extract_tag_text(
            html,
            r'<meta[^>]+content=["\'](.*?)["\'][^>]+name=["\']description["\']',
        )
        canonical_url = _extract_tag_text(
            html,
            r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\'](.*?)["\']',
        ) or _extract_tag_text(
            html,
            r'<link[^>]+href=["\'](.*?)["\'][^>]+rel=["\']canonical["\']',
        )
        text = _html_to_text(html)
        summary = text[:400].strip() if text else None
        if summary and len(text) > 400:
            summary = f"{summary}..."

        return EvidenceFetchResult(
            final_url=final_url,
            title=title,
            canonical_url=canonical_url,
            domain=parsed_url.netloc or None,
            meta_description=meta_description,
            summary=summary,
        )

    def fetch_into_record(self, evidence_item: EvidenceItem) -> EvidenceItem:
        if not evidence_item.source_url:
            evidence_item.capture_status = EvidenceCaptureStatus.FAILED
            evidence_item.last_fetched_at = utc_now()
            raise EvidenceFetchError("Evidence item has no source URL to fetch.")

        result = self.fetch_url(evidence_item.source_url)
        fetched_at = utc_now()
        evidence_item.canonical_url = result.canonical_url or result.final_url
        evidence_item.source_domain = result.domain
        evidence_item.source_title = result.title
        evidence_item.meta_description = result.meta_description
        evidence_item.extracted_summary = result.summary
        evidence_item.capture_status = EvidenceCaptureStatus.NEEDS_REVIEW
        evidence_item.captured_at = evidence_item.captured_at or fetched_at
        evidence_item.last_fetched_at = fetched_at
        evidence_item.freshness_date = fetched_at.date()
        evidence_item.updated_at = fetched_at
        return evidence_item
