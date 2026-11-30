"""Ashby Job Postings API: the public, documented list of an employer's open postings."""

import json

from morning_board.http import PoliteHttp
from morning_board.models import Employer, Item
from morning_board.text import html_to_text
from sources.base import COUNTRY_NAMES, SourceParseError, as_text, parse_iso_utc

SYSTEM = "ashby"
KIND = "job"
METHOD = "api"

URL = "https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true"


def _country(posting: dict) -> str:
    address = posting.get("address")
    postal = address.get("postalAddress") if isinstance(address, dict) else None
    value = as_text(postal.get("addressCountry") if isinstance(postal, dict) else None).strip()
    if len(value) == 2:
        return COUNTRY_NAMES.get(value.upper(), "")
    return value


def _location(posting: dict) -> str:
    names = [as_text(posting.get("location")).strip()]
    secondary = posting.get("secondaryLocations")
    for entry in secondary if isinstance(secondary, list) else []:
        names.append(as_text(entry.get("location")).strip() if isinstance(entry, dict) else "")
    location = "; ".join(n for n in names if n)
    country = _country(posting)
    if country and country.lower() not in location.lower():
        location += f", {country}"
    return location


def _description(posting: dict, workplace: str) -> str:
    parts = []
    if workplace:
        parts.append(f"Workplace type: {workplace}.")
    plain = as_text(posting.get("descriptionPlain")).strip()
    parts.append(plain or html_to_text(as_text(posting.get("descriptionHtml"))))
    pay = posting.get("compensation")
    summary = as_text(pay.get("compensationTierSummary") if isinstance(pay, dict) else None).strip()
    if summary:
        parts.append(f"Compensation: {summary}.")
    return "\n".join(p for p in parts if p)


def _item(posting: dict, employer: Employer) -> Item | None:
    native_id, title, url = as_text(posting.get("id")).strip(), as_text(posting.get("title")).strip(), as_text(posting.get("jobUrl")).strip()
    if not native_id or not title or not url:
        return None
    workplace = as_text(posting.get("workplaceType")).strip()
    tags = (posting.get("department"), posting.get("team"), posting.get("employmentType"), workplace)
    return Item(
        id=f"{SYSTEM}:{employer.slug}:{native_id}",
        kind=KIND,
        title=title,
        org=employer.name,
        url=url,
        posted_at=parse_iso_utc(posting.get("publishedAt")),
        location_raw=_location(posting),
        description_text=_description(posting, workplace),
        source_id=f"{SYSTEM}:{employer.slug}",
        origin="direct",
        raw_tags=tuple(t.strip() for t in tags if isinstance(t, str) and t.strip()),
    )


def parse(body: bytes, employer: Employer) -> list[Item]:
    try:
        data = json.loads(body)
    except (ValueError, UnicodeDecodeError):
        raise SourceParseError("ashby answer is not JSON") from None
    if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
        raise SourceParseError("ashby answer has no jobs list")
    # A posting marked unlisted is not on the public board; it is not a bad posting.
    listed = [p for p in data["jobs"] if not (isinstance(p, dict) and p.get("isListed") is False)]
    items = [item for item in (_item(p, employer) if isinstance(p, dict) else None for p in listed) if item is not None]
    if listed and not items:
        raise SourceParseError(f"ashby listed {len(listed)} postings and none had an id, title and link")
    return items


def fetch(employer: Employer, http: PoliteHttp) -> list[Item]:
    return parse(http.get(URL.format(slug=employer.slug)), employer)
