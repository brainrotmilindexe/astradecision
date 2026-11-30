"""HTTP client with timeouts, exponential backoff, rate limiting and provenance.

Every call returns a ``FetchResult`` that captures the exact URL, query
parameters, retrieval timestamp, HTTP status, attempt count and a SHA-256 of the
payload, so the raw bytes can always be tied to a recorded request.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from urllib.parse import urlencode

import httpx

from app.core.config import HTTP_MAX_RETRIES, HTTP_TIMEOUT_SECONDS, HTTP_USER_AGENT
from app.core.logging import get_logger

logger = get_logger(__name__)

_RATE_LOCK = threading.Lock()
_LAST_CALL: dict[str, float] = {}
_MIN_INTERVAL_SECONDS = 0.6  # be polite to the public JPL endpoints


class ApiError(RuntimeError):
    """Raised when a public API call fails after all retries."""

    def __init__(self, message: str, *, url: str | None = None, status: int | None = None,
                 payload: str | None = None, attempts: int = 0):
        super().__init__(message)
        self.url = url
        self.status = status
        self.payload = payload
        self.attempts = attempts


@dataclass
class FetchResult:
    url: str
    params: dict
    retrieved_at: str
    status_code: int
    attempts: int
    elapsed_ms: int
    checksum: str
    payload: dict
    version: str | None = None
    source: str | None = None
    raw_bytes: int = 0
    headers: dict = field(default_factory=dict)

    def meta(self) -> dict:
        return {
            "url": self.url,
            "params": self.params,
            "retrieved_at": self.retrieved_at,
            "status_code": self.status_code,
            "attempts": self.attempts,
            "elapsed_ms": self.elapsed_ms,
            "checksum_sha256": self.checksum,
            "version": self.version,
            "source": self.source,
            "bytes": self.raw_bytes,
        }


def _throttle(host: str) -> None:
    with _RATE_LOCK:
        last = _LAST_CALL.get(host, 0.0)
        wait = _MIN_INTERVAL_SECONDS - (time.monotonic() - last)
        if wait > 0:
            time.sleep(wait)
        _LAST_CALL[host] = time.monotonic()


def fetch_json(url: str, params: dict | None = None, *, timeout: float | None = None,
               max_retries: int | None = None) -> FetchResult:
    params = {k: v for k, v in (params or {}).items() if v is not None}
    query = urlencode(params, doseq=True)
    full_url = f"{url}?{query}" if query else url
    host = httpx.URL(url).host or url
    timeout = timeout or HTTP_TIMEOUT_SECONDS
    attempts_allowed = max_retries if max_retries is not None else HTTP_MAX_RETRIES

    last_error: Exception | None = None
    started = time.perf_counter()
    for attempt in range(1, attempts_allowed + 1):
        _throttle(host)
        try:
            with httpx.Client(timeout=timeout, headers={"User-Agent": HTTP_USER_AGENT},
                              follow_redirects=True) as client:
                response = client.get(full_url)
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            if response.status_code == 429 or response.status_code >= 500:
                raise ApiError(
                    f"upstream returned HTTP {response.status_code}",
                    url=full_url, status=response.status_code,
                    payload=response.text[:500], attempts=attempt,
                )
            if response.status_code >= 400:
                # Client errors are not retryable; surface the JPL message.
                detail = response.text[:800]
                try:
                    parsed = response.json()
                    detail = parsed.get("message") or parsed.get("error") or detail
                except Exception:  # pragma: no cover - defensive
                    pass
                raise ApiError(
                    f"HTTP {response.status_code}: {detail}",
                    url=full_url, status=response.status_code, payload=detail, attempts=attempt,
                )
            content_type = response.headers.get("content-type", "")
            if "json" not in content_type.lower():
                raise ApiError(f"unexpected content type '{content_type}'", url=full_url,
                               status=response.status_code, attempts=attempt)
            payload = response.json()
            if isinstance(payload, dict) and payload.get("error"):
                raise ApiError(f"API error: {payload['error']}", url=full_url,
                               status=response.status_code, attempts=attempt)
            signature = payload.get("signature", {}) if isinstance(payload, dict) else {}
            return FetchResult(
                url=url,
                params=params,
                retrieved_at=datetime.now(timezone.utc).isoformat(),
                status_code=response.status_code,
                attempts=attempt,
                elapsed_ms=elapsed_ms,
                checksum=hashlib.sha256(response.content).hexdigest(),
                payload=payload,
                version=signature.get("version"),
                source=signature.get("source"),
                raw_bytes=len(response.content),
            )
        except (httpx.TimeoutException, httpx.TransportError, ApiError) as exc:
            last_error = exc
            retryable = not (isinstance(exc, ApiError) and exc.status and 400 <= exc.status < 500
                             and exc.status not in (408, 429))
            if attempt >= attempts_allowed or not retryable:
                break
            backoff = min(2 ** (attempt - 1) * 1.5, 20.0)
            logger.warning("request failed (attempt %s/%s): %s; retrying in %.1fs",
                           attempt, attempts_allowed, exc, backoff)
            time.sleep(backoff)
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    if isinstance(last_error, ApiError):
        last_error.attempts = last_error.attempts or attempts_allowed
        raise last_error
    raise ApiError(f"request failed: {last_error}", url=full_url, attempts=attempts_allowed)


def write_raw_json(path, payload: dict) -> str:
    """Persist raw API payload verbatim plus a checksum sidecar."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=1, sort_keys=True)
    path.write_text(text, encoding="utf-8")
    checksum = hashlib.sha256(text.encode("utf-8")).hexdigest()
    path.with_suffix(path.suffix + ".sha256").write_text(checksum + "\n", encoding="utf-8")
    return checksum
