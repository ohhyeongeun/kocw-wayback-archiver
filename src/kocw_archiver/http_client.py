"""Polite HTTP client with exponential backoff for KOCW and Wayback Machine."""

from __future__ import annotations

import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Mapping

DEFAULT_USER_AGENT = (
    "kocw-wayback-archiver/0.1.0 "
    "(+https://github.com/ohhyeongeun/kocw-wayback-archiver; polite web-archiving CLI)"
)
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


@dataclass(frozen=True)
class HttpResponse:
    status: int
    body: str
    headers: dict[str, str]
    url: str


class PoliteHttpClient:
    """Minimal stdlib HTTP client with retry, backoff, and request pacing."""

    def __init__(
        self,
        user_agent: str = DEFAULT_USER_AGENT,
        timeout: float = 60.0,
        max_retries: int = 4,
        backoff_base: float = 5.0,
    ) -> None:
        self.user_agent = user_agent
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_base = backoff_base

    def request(
        self,
        url: str,
        *,
        method: str = "GET",
        data: Mapping[str, str] | None = None,
        headers: Mapping[str, str] | None = None,
        timeout: float | None = None,
    ) -> HttpResponse:
        req_headers = {"User-Agent": self.user_agent}
        if headers:
            req_headers.update(headers)

        encoded_data: bytes | None = None
        if data is not None:
            encoded_data = urllib.parse.urlencode(data).encode("utf-8")
            req_headers.setdefault(
                "Content-Type", "application/x-www-form-urlencoded"
            )

        effective_timeout = timeout if timeout is not None else self.timeout
        last_error: Exception | None = None

        for attempt in range(self.max_retries + 1):
            req = urllib.request.Request(
                url, data=encoded_data, headers=req_headers, method=method
            )
            try:
                with urllib.request.urlopen(req, timeout=effective_timeout) as resp:
                    raw = resp.read().decode("utf-8", errors="replace")
                    return HttpResponse(
                        status=getattr(resp, "status", 200),
                        body=raw,
                        headers={k.lower(): v for k, v in resp.headers.items()},
                        url=resp.geturl(),
                    )
            except urllib.error.HTTPError as exc:
                last_error = exc
                if (
                    exc.code in RETRYABLE_STATUS_CODES
                    and attempt < self.max_retries
                ):
                    retry_after = exc.headers.get("Retry-After") if exc.headers else None
                    if retry_after and retry_after.isdigit():
                        sleep_for = float(retry_after)
                    else:
                        sleep_for = self.backoff_base * (attempt + 1)
                    time.sleep(sleep_for)
                    continue
                raise
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_error = exc
                if attempt < self.max_retries:
                    time.sleep(self.backoff_base * (attempt + 1))
                    continue
                raise

        assert last_error is not None
        raise last_error

    def get_text(
        self,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        timeout: float | None = None,
    ) -> str:
        return self.request(url, method="GET", headers=headers, timeout=timeout).body
