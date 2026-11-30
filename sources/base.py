"""The source protocol and the one place a source's health is judged.

An adapter module exposes SYSTEM, KIND = "job", METHOD = "api",
fetch(employer, http) -> list[Item] and a pure parse(body, employer) -> list[Item].
"""

import re
from datetime import datetime, timezone

from dateutil import parser as dateparser

from morning_board.http import HttpError, PoliteHttp, redact
from morning_board.models import Employer, Item, SourceHealth

_URL = re.compile(r"https?://\S+")
_REASON_LIMIT = 200

# Only these codes are spelled out; the bare code is never appended, because a
# later stage would read ", CA" as California.
COUNTRY_NAMES = {"US": "United States", "CA": "Canada", "GB": "United Kingdom", "KR": "South Korea"}


class SourceParseError(Exception):
    """A source answered, but not in the shape its adapter knows."""


def as_text(value) -> str:
    """The value if it is a string, else an empty string."""
    return value if isinstance(value, str) else ""


def parse_iso_utc(value) -> datetime | None:
    """An ISO 8601 string as a timezone-aware UTC time (naive reads as UTC); None if missing or unusable."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        moment = dateparser.isoparse(value.strip())
    except (ValueError, OverflowError):
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def _short(text: str) -> str:
    return _URL.sub(lambda m: redact(m.group()), text)[:_REASON_LIMIT]


def check(module, employer: Employer, http: PoliteHttp, now: datetime) -> tuple[list[Item], SourceHealth]:
    """Fetch one employer through one adapter; never raise, always say how it went."""
    source_id = f"{module.SYSTEM}:{employer.slug}"

    def health(status: str, count: int, reason: str = "") -> SourceHealth:
        return SourceHealth(source_id, status, count, now, reason)

    try:
        items = module.fetch(employer, http)
    except HttpError as exc:
        return [], health("failed", 0, _short(exc.reason))
    except SourceParseError as exc:
        return [], health("failed", 0, _short(str(exc)))
    except Exception as exc:  # one broken adapter must not stop a daily run
        return [], health("failed", 0, f"unexpected {type(exc).__name__}")
    if not items:
        return [], health("empty", 0)
    return items, health("ok", len(items))
