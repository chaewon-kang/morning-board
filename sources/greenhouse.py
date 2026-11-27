"""Greenhouse Job Board API: the public, documented list of an employer's open postings."""

import json
from datetime import datetime, timezone

from dateutil import parser as dateparser

from morning_board.http import PoliteHttp
from morning_board.models import Employer, Item
from morning_board.text import html_to_text
from sources.base import SourceParseError

SYSTEM = "greenhouse"
KIND = "job"
METHOD = "api"

URL = "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"


def _when(value) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        moment = dateparser.isoparse(value.strip())
    except (ValueError, OverflowError):
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def _names(entries) -> tuple[str, ...]:
    if not isinstance(entries, list):
        return ()
    return tuple(e["name"] for e in entries if isinstance(e, dict) and isinstance(e.get("name"), str) and e["name"])


def _text(value) -> str:
    return value if isinstance(value, str) else ""


def _item(job, employer: Employer) -> Item | None:
    if not isinstance(job, dict):
        return None
    native_id, title, url = job.get("id"), _text(job.get("title")).strip(), _text(job.get("absolute_url")).strip()
    if isinstance(native_id, bool) or not isinstance(native_id, (int, str)) or native_id == "" or not title or not url:
        return None
    location = job.get("location")
    location_raw = _text(location.get("name")) if isinstance(location, dict) else ""
    posted = _when(job.get("first_published")) or _when(job.get("updated_at"))
    return Item(
        id=f"{SYSTEM}:{employer.slug}:{native_id}",
        kind=KIND,
        title=title,
        org=employer.name,
        url=url,
        posted_at=posted,
        location_raw=location_raw,
        description_text=html_to_text(_text(job.get("content"))),
        source_id=f"{SYSTEM}:{employer.slug}",
        origin="direct",
        raw_tags=_names(job.get("departments")) + _names(job.get("offices")),
    )


def parse(body: bytes, employer: Employer) -> list[Item]:
    try:
        data = json.loads(body)
    except (ValueError, UnicodeDecodeError):
        raise SourceParseError("greenhouse answer is not JSON") from None
    if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
        raise SourceParseError("greenhouse answer has no jobs list")
    jobs = data["jobs"]
    items = [item for item in (_item(job, employer) for job in jobs) if item is not None]
    if jobs and not items:
        raise SourceParseError(f"greenhouse listed {len(jobs)} postings and none had an id, title and link")
    return items


def fetch(employer: Employer, http: PoliteHttp) -> list[Item]:
    return parse(http.get(URL.format(slug=employer.slug)), employer)
