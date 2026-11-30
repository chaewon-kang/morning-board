"""Lever Postings API: the public, documented list of an employer's open postings."""

import json
from datetime import datetime, timezone

from morning_board.http import PoliteHttp
from morning_board.models import Employer, Item
from morning_board.text import html_to_text
from sources.base import SourceParseError

SYSTEM = "lever"
KIND = "job"
METHOD = "api"

URL = "https://api.lever.co/v0/postings/{slug}?mode=json"

# Only these codes are spelled out; the bare code is never appended, because a
# later stage would read ", CA" as California.
COUNTRIES = {"US": "United States", "CA": "Canada", "GB": "United Kingdom", "KR": "South Korea"}


def _text(value) -> str:
    return value if isinstance(value, str) else ""


def _when(value) -> datetime | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        return datetime.fromtimestamp(value / 1000, timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None


def _location(posting: dict, categories: dict) -> str:
    places = categories.get("allLocations")
    names = [p.strip() for p in places if isinstance(p, str) and p.strip()] if isinstance(places, list) else []
    location = "; ".join(names) if len(names) > 1 else _text(categories.get("location")).strip()
    country = COUNTRIES.get(_text(posting.get("country")).strip().upper())
    if country and country.lower() not in location.lower():
        location += f", {country}"
    return location


def _plain(posting: dict, plain_key: str, html_key: str) -> str:
    plain = _text(posting.get(plain_key)).strip()
    return plain or html_to_text(_text(posting.get(html_key)))


def _description(posting: dict, workplace: str) -> str:
    parts = []
    if workplace and workplace != "unspecified":
        parts.append(f"Workplace type: {workplace}.")
    parts.append(_plain(posting, "descriptionPlain", "description"))
    lists = posting.get("lists")
    for entry in lists if isinstance(lists, list) else []:
        if isinstance(entry, dict):
            parts.append(_text(entry.get("text")).strip())
            parts.append(html_to_text(_text(entry.get("content"))))
    parts.append(_plain(posting, "additionalPlain", "additional"))
    parts.append(html_to_text(_text(posting.get("salaryDescription"))))
    return "\n".join(p for p in parts if p)


def _item(posting, employer: Employer) -> Item | None:
    if not isinstance(posting, dict):
        return None
    native_id, title, url = _text(posting.get("id")).strip(), _text(posting.get("text")).strip(), _text(posting.get("hostedUrl")).strip()
    if not native_id or not title or not url:
        return None
    categories = posting.get("categories")
    if not isinstance(categories, dict):
        categories = {}
    workplace = _text(posting.get("workplaceType")).strip()
    tags = (categories.get("team"), categories.get("department"), categories.get("commitment"), workplace)
    return Item(
        id=f"{SYSTEM}:{employer.slug}:{native_id}",
        kind=KIND,
        title=title,
        org=employer.name,
        url=url,
        posted_at=_when(posting.get("createdAt")),
        location_raw=_location(posting, categories),
        description_text=_description(posting, workplace),
        source_id=f"{SYSTEM}:{employer.slug}",
        origin="direct",
        raw_tags=tuple(t.strip() for t in tags if isinstance(t, str) and t.strip()),
    )


def parse(body: bytes, employer: Employer) -> list[Item]:
    try:
        data = json.loads(body)
    except (ValueError, UnicodeDecodeError):
        raise SourceParseError("lever answer is not JSON") from None
    if not isinstance(data, list):
        raise SourceParseError("lever answer is not a list of postings")
    items = [item for item in (_item(posting, employer) for posting in data) if item is not None]
    if data and not items:
        raise SourceParseError(f"lever listed {len(data)} postings and none had an id, title and link")
    return items


def fetch(employer: Employer, http: PoliteHttp) -> list[Item]:
    return parse(http.get(URL.format(slug=employer.slug)), employer)
