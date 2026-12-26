"""Wayback Machine CDX API & Save Page Now (SPN / SPN2) client."""

from __future__ import annotations

import json
import os
import re
import urllib.parse
from collections import Counter
from dataclasses import dataclass, field

from kocw_archiver.http_client import PoliteHttpClient

CDX_API_URL = "https://web.archive.org/cdx/search/cdx"
SPN_SAVE_URL = "https://web.archive.org/save"
SPN_STATUS_URL = "https://web.archive.org/save/status"


@dataclass
class CdxCoverageReport:
    url_pattern: str
    param_name: str
    total_unique_urls: int
    unique_ids: set[str]
    earliest_timestamp: str | None
    latest_timestamp: str | None
    by_year: dict[str, int] = field(default_factory=dict)
    by_month_recent: dict[str, int] = field(default_factory=dict)

    def to_summary_dict(self) -> dict[str, object]:
        return {
            "url_pattern": self.url_pattern,
            "param_name": self.param_name,
            "total_unique_urls": self.total_unique_urls,
            "unique_id_count": len(self.unique_ids),
            "earliest_timestamp": self.earliest_timestamp,
            "latest_timestamp": self.latest_timestamp,
            "by_year": self.by_year,
            "by_month_recent": self.by_month_recent,
        }


@dataclass(frozen=True)
class ArchiveResult:
    url: str
    ok: bool
    snapshot_url: str | None = None
    job_id: str | None = None
    status_code: int | None = None
    message: str = ""


def parse_cdx_lines(
    lines: list[str],
    url_pattern: str,
    param_name: str,
) -> CdxCoverageReport:
    """Parse `original timestamp` lines returned by Wayback Machine CDX API."""
    param_re = re.compile(rf"(?:[?&]){re.escape(param_name)}=([^&#]+)", re.IGNORECASE)
    ids: set[str] = set()
    years: Counter[str] = Counter()
    months: Counter[str] = Counter()
    min_ts: str | None = None
    max_ts: str | None = None
    valid_count = 0

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        parts = line.split(" ")
        if len(parts) < 2:
            continue
        orig, ts = parts[0], parts[1]
        valid_count += 1
        if min_ts is None or ts < min_ts:
            min_ts = ts
        if max_ts is None or ts > max_ts:
            max_ts = ts
        if len(ts) >= 4:
            years[ts[:4]] += 1
        if len(ts) >= 6:
            months[ts[:6]] += 1
        match = param_re.search(orig)
        if match:
            ids.add(match.group(1))

    recent_months = dict(sorted(months.items())[-12:])
    return CdxCoverageReport(
        url_pattern=url_pattern,
        param_name=param_name,
        total_unique_urls=valid_count,
        unique_ids=ids,
        earliest_timestamp=min_ts,
        latest_timestamp=max_ts,
        by_year=dict(sorted(years.items())),
        by_month_recent=recent_months,
    )


def fetch_cdx_coverage(
    url_pattern: str = "www.kocw.net/home/cview.do*",
    param_name: str = "cid",
    client: PoliteHttpClient | None = None,
    timeout: float = 180.0,
) -> CdxCoverageReport:
    """Query Wayback Machine CDX API for HTTP 200 unique URLs matching `url_pattern`."""
    http = client or PoliteHttpClient(timeout=timeout)
    params = urllib.parse.urlencode(
        {
            "url": url_pattern,
            "filter": "statuscode:200",
            "collapse": "urlkey",
            "fl": "original,timestamp",
        }
    )
    body = http.get_text(f"{CDX_API_URL}?{params}", timeout=timeout)
    return parse_cdx_lines(body.splitlines(), url_pattern=url_pattern, param_name=param_name)


def save_page_now(
    target_url: str,
    *,
    client: PoliteHttpClient | None = None,
    access_key: str | None = None,
    secret_key: str | None = None,
    capture_outlinks: bool = False,
    skip_first_archive: bool = True,
) -> ArchiveResult:
    """Submit a single URL to Wayback Machine Save Page Now (SPN / SPN2).

    If `access_key` and `secret_key` (or `IA_ACCESS_KEY` / `IA_SECRET_KEY` env vars)
    are provided, uses authenticated SPN2 API for higher rate limits and JSON responses.
    Otherwise falls back to public SPN POST submission.
    """
    http = client or PoliteHttpClient(timeout=90.0)
    ak = access_key or os.environ.get("IA_ACCESS_KEY")
    sk = secret_key or os.environ.get("IA_SECRET_KEY")

    headers: dict[str, str] = {"Accept": "application/json"}
    if ak and sk:
        headers["Authorization"] = f"LOW {ak}:{sk}"

    payload: dict[str, str] = {"url": target_url}
    if capture_outlinks:
        payload["capture_outlinks"] = "1"
    if skip_first_archive:
        payload["skip_first_archive"] = "1"

    try:
        resp = http.request(
            SPN_SAVE_URL,
            method="POST",
            data=payload,
            headers=headers,
            timeout=90.0,
        )
    except Exception as exc:
        return ArchiveResult(url=target_url, ok=False, message=str(exc))

    # Authenticated SPN2 typically returns JSON with job_id or snapshot info
    body = resp.body.strip()
    if body.startswith("{"):
        try:
            parsed = json.loads(body)
            job_id = parsed.get("job_id")
            message = parsed.get("message", "")
            status = parsed.get("status", "")
            if job_id:
                return ArchiveResult(
                    url=target_url,
                    ok=True,
                    job_id=job_id,
                    status_code=resp.status,
                    message=message or f"Submitted (job_id={job_id})",
                )
            if status == "error":
                return ArchiveResult(
                    url=target_url,
                    ok=False,
                    status_code=resp.status,
                    message=message or "SPN2 returned error",
                )
        except json.JSONDecodeError:
            pass

    # Fallback: parse snapshot link from Content-Location header or HTML body
    content_loc = resp.headers.get("content-location", "")
    if content_loc.startswith("/web/"):
        return ArchiveResult(
            url=target_url,
            ok=True,
            snapshot_url=f"https://web.archive.org{content_loc}",
            status_code=resp.status,
            message="Archived via Content-Location",
        )

    match = re.search(r'(/web/\d{14}/https?://[^"\'\s<>]+)', body)
    if match:
        return ArchiveResult(
            url=target_url,
            ok=True,
            snapshot_url=f"https://web.archive.org{match.group(1)}",
            status_code=resp.status,
            message="Archived",
        )

    return ArchiveResult(
        url=target_url,
        ok=resp.status == 200,
        status_code=resp.status,
        message="Submitted (check Wayback Machine for snapshot availability)",
    )
