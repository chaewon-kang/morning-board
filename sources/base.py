"""The source protocol and the one place a source's health is judged.

An adapter module exposes SYSTEM, KIND = "job", METHOD = "api",
fetch(employer, http) -> list[Item] and a pure parse(body, employer) -> list[Item].
"""

import re
from datetime import datetime, timezone

from dateutil import parser as dateparser

from morning_board.http import HttpError, PoliteHttp, redact
from morning_board.models import Employer, Item, SourceHealth
from morning_board.text import clean

_URL = re.compile(r"https?://\S+")
_REASON_LIMIT = 200

# Only these codes are spelled out; the bare code is never appended, because a
# later stage would read ", CA" as California.
COUNTRY_NAMES = {"US": "United States", "CA": "Canada", "GB": "United Kingdom", "KR": "South Korea"}


class SourceParseError(Exception):
    """A source answered, but not in the shape its adapter knows."""


def as_text(value) -> str:
    """The value if it is a string, with any broken character cleaned out
    (`morning_board.text.clean`), else an empty string."""
    return clean(value) if isinstance(value, str) else ""


def with_country(location: str, country: str | None) -> str:
    """The location text with its country named, never as a bare code.

    `country` is a raw value: a two-letter code (only the codes in COUNTRY_NAMES
    become names, any other contributes nothing) or a country name (used as is).
    A country already named in the text is not added again; an empty location
    with a usable country is the country name alone.
    """
    value = as_text(country).strip()
    name = COUNTRY_NAMES.get(value.upper(), "") if len(value) == 2 else value
    if not name or name.lower() in location.lower():
        return location
    return f"{location}, {name}" if location else name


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


def _host_trouble(exc: HttpError) -> bool:
    """A timeout or transport error, a 429 or a 5xx: the host is struggling, not the list."""
    if exc.status is None:
        return exc.reason.startswith("transport error")
    return exc.status == 429 or exc.status >= 500


def _short(text: str) -> str:
    return _URL.sub(lambda m: redact(m.group()), text)[:_REASON_LIMIT]


def check(module, employer: Employer, http: PoliteHttp, now: datetime) -> tuple[list[Item], SourceHealth]:
    """Fetch one employer through one adapter; never raise, always say how it went."""
    source_id = f"{module.SYSTEM}:{employer.slug}"

    def health(status: str, count: int, reason: str = "", host_trouble: bool = False) -> SourceHealth:
        return SourceHealth(source_id, status, count, now, reason, host_trouble)

    try:
        items = module.fetch(employer, http)
    except HttpError as exc:
        return [], health("failed", 0, _short(exc.reason), host_trouble=_host_trouble(exc))
    except SourceParseError as exc:
        return [], health("failed", 0, _short(str(exc)))
    except Exception as exc:  # one broken adapter must not stop a daily run
        return [], health("failed", 0, f"unexpected {type(exc).__name__}")
    if not items:
        return [], health("empty", 0)
    return items, health("ok", len(items))
