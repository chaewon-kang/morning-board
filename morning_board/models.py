"""Core types. Frozen dataclasses; enumerated values are checked on creation."""

from dataclasses import dataclass
from datetime import datetime

REGIONS = ("KR", "US", "CA", "UK", "GLOBAL", "OTHER", "UNKNOWN")
KINDS = ("job", "opportunity", "news")
ORIGINS = ("direct", "board")
REMOTE = ("onsite", "hybrid", "remote", "remote_global", "unknown")
YES_NO_UNKNOWN = ("yes", "no", "unknown")


class ConfigError(ValueError):
    """A configuration file is malformed; the message names the file."""


def _check(name: str, value: str, allowed: tuple[str, ...]) -> None:
    if value not in allowed:
        raise ValueError(f"{name} must be one of {allowed}, got {value!r}")


@dataclass(frozen=True)
class Item:
    id: str
    kind: str
    title: str
    org: str
    url: str
    posted_at: datetime | None
    location_raw: str
    description_text: str
    source_id: str
    origin: str
    region: str = "UNKNOWN"
    eligible_regions: tuple[str, ...] = ()
    remote: str = "unknown"
    sponsorship: str = "unknown"
    visa_mentions: tuple[str, ...] = ()
    paid: str = "unknown"
    h1b_lottery_exempt: bool = False
    raw_tags: tuple[str, ...] = ()

    def __post_init__(self):
        _check("kind", self.kind, KINDS)
        _check("origin", self.origin, ORIGINS)
        _check("region", self.region, REGIONS)
        for r in self.eligible_regions:
            _check("eligible_regions entry", r, REGIONS)
        _check("remote", self.remote, REMOTE)
        _check("sponsorship", self.sponsorship, YES_NO_UNKNOWN)
        _check("paid", self.paid, YES_NO_UNKNOWN)
        if self.posted_at is not None and self.posted_at.utcoffset() is None:
            raise ValueError("posted_at must be timezone-aware")


@dataclass(frozen=True)
class Field:
    slug: str
    name: str
    include: tuple[str, ...]
    exclude: tuple[str, ...]
    require_any: tuple[tuple[str, ...], ...]
    weight: dict[str, float]
    sources: tuple[str, ...] | str
    employers: tuple[dict, ...] = ()
    feeds: tuple[dict, ...] = ()


@dataclass(frozen=True)
class Employer:
    name: str
    type: str
    system: str
    slug: str
    careers_url: str
    region: str
    fields: tuple[str, ...] = ()
    h1b_lottery_exempt: bool = False
    why: str = ""
    verified: str = ""
    verified_result: str = ""


@dataclass(frozen=True)
class Match:
    item_id: str
    field: str
    score: float
    why: tuple[str, ...]
    title_hit: bool = True  # at least one keyword was found in the title, not only in the description


@dataclass(frozen=True)
class SourceHealth:
    source_id: str
    status: str  # ok | empty | stale | failed | disabled
    count: int
    checked_at: datetime
    reason: str = ""
    host_trouble: bool = False  # failed by timeout, transport error, 429 or 5xx: the host, not the posting list
