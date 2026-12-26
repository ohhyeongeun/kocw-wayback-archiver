"""KOCW (Korea Open CourseWare) course URL discovery helpers."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Iterable

from kocw_archiver.http_client import PoliteHttpClient

KOCW_BASE = "http://www.kocw.net"
KOCW_INDEX_URL = f"{KOCW_BASE}/home/index.do"
KOCW_CVIEW_TEMPLATE = f"{KOCW_BASE}/home/cview.do?cid={{cid}}"
KOCW_KEMVIEW_TEMPLATE = f"{KOCW_BASE}/home/search/kemView.do?kemId={{kem_id}}"

CID_PATTERN = re.compile(r"(?:[?&]|\\u0026)cid=([a-zA-Z0-9]{8,32})")
KEMID_PATTERN = re.compile(r"(?:[?&]|\\u0026)kemId=([0-9]{3,12})")


@dataclass(frozen=True)
class DiscoveredCourses:
    cids: list[str]
    kem_ids: list[str]

    def cview_urls(self) -> list[str]:
        return [KOCW_CVIEW_TEMPLATE.format(cid=cid) for cid in self.cids]

    def kemview_urls(self) -> list[str]:
        return [KOCW_KEMVIEW_TEMPLATE.format(kem_id=kid) for kid in self.kem_ids]


def extract_cids(html: str) -> list[str]:
    """Extract unique KOCW `cid` values from HTML while preserving order."""
    return list(dict.fromkeys(CID_PATTERN.findall(html)))


def extract_kem_ids(html: str) -> list[str]:
    """Extract unique KOCW `kemId` values from HTML while preserving order."""
    return list(dict.fromkeys(KEMID_PATTERN.findall(html)))


def normalize_cview_url(cid_or_url: str) -> str:
    """Normalize a bare cid or full KOCW cview URL to canonical HTTP form."""
    text = cid_or_url.strip()
    if text.startswith(("http://", "https://")):
        return text
    return KOCW_CVIEW_TEMPLATE.format(cid=text)


def discover_from_urls(
    urls: Iterable[str],
    client: PoliteHttpClient | None = None,
    delay_seconds: float = 1.0,
) -> DiscoveredCourses:
    """Fetch one or more KOCW pages and extract all referenced course IDs."""
    http = client or PoliteHttpClient()
    seen_cids: dict[str, None] = {}
    seen_kems: dict[str, None] = {}

    url_list = list(urls)
    for idx, url in enumerate(url_list):
        html = http.get_text(url, timeout=30.0)
        for cid in extract_cids(html):
            seen_cids.setdefault(cid, None)
        for kem_id in extract_kem_ids(html):
            seen_kems.setdefault(kem_id, None)
        if delay_seconds > 0 and idx < len(url_list) - 1:
            time.sleep(delay_seconds)

    return DiscoveredCourses(
        cids=list(seen_cids.keys()),
        kem_ids=list(seen_kems.keys()),
    )
