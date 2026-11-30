"""Score one item against one field, and every item against every field."""

import re
from datetime import datetime
from functools import lru_cache

from morning_board.models import ConfigError, Field, Item, Match
from morning_board.text import norm

HALF_LIFE_DAYS = 14
UNDATED_DECAY = 0.5
NO_SPONSOR_FACTOR = 0.25
US_BOOST = 1.1
BOARD_FACTOR = 0.85

TITLE_POINTS = 3
DESCRIPTION_POINTS = 1


@lru_cache(maxsize=None)
def _compile(pattern: str) -> re.Pattern:
    """A literal is NFC and case-insensitive, with a word boundary at any edge
    that is an ASCII letter or digit; `re:` is a plain regular expression."""
    if pattern.startswith("re:"):
        try:
            return re.compile(pattern[3:], re.IGNORECASE)
        except re.error as err:
            raise ConfigError(f"invalid regular expression {pattern!r}: {err}") from err
    text = norm(pattern)
    head = r"(?<![a-z0-9])" if text[:1].isascii() and text[:1].isalnum() else ""
    tail = r"(?![a-z0-9])" if text[-1:].isascii() and text[-1:].isalnum() else ""
    return re.compile(head + re.escape(text) + tail)


def _find(pattern: str, text: str) -> str | None:
    """The text matched by the pattern in already-normalized text, or None."""
    m = _compile(pattern).search(text)
    return m.group(0) if m else None


def _age_days(item: Item, now: datetime) -> float:
    return max((now - item.posted_at).total_seconds() / 86400, 0.0)


def score_item(item: Item, field: Field, now: datetime) -> Match | None:
    if field.sources != "all" and not item.source_id.startswith(tuple(field.sources)):
        return None

    title, desc = norm(item.title), norm(item.description_text)

    if any(_find(p, title) is not None for p in field.exclude):
        return None
    for group in field.require_any:
        if not any(_find(p, title) is not None or _find(p, desc) is not None for p in group):
            return None

    points, why, title_hit = 0, [], False
    for pattern in field.include:
        in_title = _find(pattern, title)
        found = in_title if in_title is not None else _find(pattern, desc)
        if found is None:
            continue
        points += TITLE_POINTS if in_title is not None else DESCRIPTION_POINTS
        title_hit = title_hit or in_title is not None
        label = pattern if not pattern.startswith("re:") else found.lower()
        if label not in why:
            why.append(label)
    if points == 0:
        return None

    key = "opp" if item.kind == "opportunity" else item.kind
    if item.posted_at is None:
        decay = UNDATED_DECAY
    else:
        decay = 2 ** (-_age_days(item, now) / HALF_LIFE_DAYS)
    score = points * field.weight[key] * decay
    if item.kind == "job" and item.region != "KR" and item.sponsorship == "no":
        score *= NO_SPONSOR_FACTOR
    if item.region == "US":
        score *= US_BOOST
    if item.origin == "board":
        score *= BOARD_FACTOR
    return Match(item_id=item.id, field=field.slug, score=score, why=tuple(why), title_hit=title_hit)


def match_all(items: list[Item], fields: list[Field], now: datetime) -> dict[str, list[Match]]:
    """Item id -> its matches, best first; items with no match are left out."""
    result: dict[str, list[Match]] = {}
    for item in items:
        matches = [m for f in fields if (m := score_item(item, f, now)) is not None]
        if matches:
            result[item.id] = sorted(matches, key=lambda m: -m.score)
    return result
