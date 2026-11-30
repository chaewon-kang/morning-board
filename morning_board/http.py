"""The one polite HTTP client every source uses.

GET only, http(s) only, paced per host, cached on disk, retried a little,
and never willing to print a secret.
"""

import hashlib
import os
import re
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from urllib.parse import unquote, urlsplit

import httpx

USER_AGENT = "morning-board/0.1 (personal job board; polite)"

MAX_REDIRECTS = 5
MAX_RETRY_AFTER = 60.0
_SECRET_KEY = re.compile(r"key|token|secret", re.IGNORECASE)
_MASK = "REDACTED"


def redact(url: str) -> str:
    """Mask query values whose key contains key, token or secret, and any password."""
    base, hash_, fragment = url.partition("#")
    base, question, query = base.partition("?")
    if question:
        parts = []
        for part in query.split("&"):
            name, equals, _value = part.partition("=")
            if equals and _SECRET_KEY.search(unquote(name)):
                part = f"{name}={_MASK}"
            parts.append(part)
        base = f"{base}?{'&'.join(parts)}"
    scheme, sep, rest = base.partition("://")
    if sep:
        authority, slash, tail = rest.partition("/")
        if "@" in authority:
            authority = f"{_MASK}@{authority.rsplit('@', 1)[1]}"
        base = f"{scheme}://{authority}{slash}{tail}"
    return f"{base}{hash_}{fragment}"


class HttpError(Exception):
    """A fetch that did not end in a body. `reason` and the message never hold a raw URL."""

    def __init__(self, url: str, status: int | None, reason: str):
        self.status = status
        self.reason = f"{reason} ({redact(url)})"
        super().__init__(self.reason)


class PoliteHttp:
    def __init__(
        self,
        cache_dir: Path,
        *,
        user_agent: str,
        min_interval: float = 2.0,
        timeout: float = 20.0,
        retries: int = 2,
        ttl_seconds: int = 86400,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self._cache_dir = Path(cache_dir)
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        self._min_interval = min_interval
        self._retries = retries
        self._ttl = ttl_seconds
        self._clock = clock
        self._sleep = sleep
        self._last_request: dict[str, float] = {}
        self._client = httpx.Client(
            headers={"User-Agent": user_agent},
            timeout=timeout,
            follow_redirects=True,
            max_redirects=MAX_REDIRECTS,
            transport=transport,
        )

    def get(self, url: str) -> bytes:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise HttpError(url, None, "only http and https URLs are fetched")
        cached = self._read_cache(url)
        if cached is not None:
            return cached

        attempts = self._retries + 1
        for attempt in range(1, attempts + 1):
            self._pace(parts.hostname)
            wait = self._min_interval
            try:
                response = self._client.get(url)
            except httpx.TooManyRedirects:
                raise HttpError(url, None, f"more than {MAX_REDIRECTS} redirects") from None
            except httpx.TransportError as exc:
                failure = HttpError(url, None, f"transport error {type(exc).__name__}")
            except httpx.HTTPError as exc:
                raise HttpError(url, None, f"request failed {type(exc).__name__}") from None
            else:
                status = response.status_code
                if 200 <= status < 300:
                    try:
                        self._write_cache(url, response.content)
                    except OSError:
                        pass  # the cache is a convenience; the body was fetched
                    return response.content
                failure = HttpError(url, status, f"HTTP {status}")
                if status == 429:
                    asked = _retry_after_seconds(response.headers.get("Retry-After"))
                    if asked is not None:
                        if asked > MAX_RETRY_AFTER:
                            raise HttpError(url, 429, f"server asked for a {asked:g} second wait") from None
                        wait = max(wait, asked)
                elif status < 500:
                    raise failure from None
            if attempt == attempts:
                raise failure from None
            self._sleep(wait)
        raise AssertionError("unreachable")  # pragma: no cover

    def _pace(self, host: str) -> None:
        last = self._last_request.get(host)
        if last is not None:
            remaining = last + self._min_interval - self._clock()
            if remaining > 0:
                self._sleep(remaining)
        self._last_request[host] = self._clock()

    def _cache_path(self, url: str) -> Path:
        return self._cache_dir / hashlib.sha256(url.encode("utf-8")).hexdigest()

    def _read_cache(self, url: str) -> bytes | None:
        path = self._cache_path(url)
        try:
            if time.time() - path.stat().st_mtime > self._ttl:
                return None
            return path.read_bytes()
        except OSError:
            return None

    def _write_cache(self, url: str, body: bytes) -> None:
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self._cache_dir, suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(body)
            os.replace(tmp, self._cache_path(url))
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise


def _retry_after_seconds(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        seconds = float(value.strip())
    except ValueError:
        return None
    return seconds if seconds >= 0 else None
