"""RSS and Atom feeds: a board's own public list of postings.

The answer must be a feed. Anything else (a sign-in page, an error page, JSON,
nothing) is a failure, never an empty board. Text from a feed is text: titles
and bodies lose their markup, and a board posting carries no employer and no
place unless the feed itself states one.
"""

import calendar
import io
import re
from datetime import datetime, timezone
from xml.sax import SAXException

import feedparser

from morning_board.http import PoliteHttp
from morning_board.models import Board, Item
from morning_board.text import html_to_text
from sources.base import SourceParseError, as_text

SYSTEM = "feed"
KIND = "job"
METHOD = "rss"

_SPACES = re.compile(r"\s+")
TITLE_LIMIT = 300  # a longer title is cut at a space and marked " …"
ID_LIMIT = 500  # an entry whose id is longer is skipped, like one with no title or link


def _when(entry) -> datetime | None:
    for key in ("published_parsed", "updated_parsed"):
        moment = dict.get(entry, key)  # not entry.get: feedparser's alias for a missing updated_parsed warns
        if moment:
            try:
                return datetime.fromtimestamp(calendar.timegm(moment), timezone.utc)
            except (TypeError, ValueError, OverflowError, OSError):
                continue
    return None


def _one_line(html) -> str:
    return _SPACES.sub(" ", html_to_text(as_text(html))).strip()


def _title(entry) -> str:
    title = _one_line(entry.get("title"))
    if len(title) <= TITLE_LIMIT:
        return title
    cut = title[:TITLE_LIMIT]
    if title[TITLE_LIMIT] != " " and " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip() + " …"


def _body(entry) -> str:
    content = entry.get("content")
    if isinstance(content, list) and content and isinstance(content[0], dict):
        text = html_to_text(as_text(content[0].get("value")))
        if text:
            return text
    return html_to_text(as_text(entry.get("summary")))


def _item(entry, board: Board) -> Item | None:
    title = _title(entry)
    url = as_text(entry.get("link")).strip()
    if not title or not url.startswith(("http://", "https://")):
        return None
    native_id = as_text(entry.get("id")).strip() or url
    if len(native_id) > ID_LIMIT:
        return None
    return Item(
        id=f"{SYSTEM}:{board.id}:{native_id}",
        kind=KIND,
        title=title,
        org=board.org,
        url=url,
        posted_at=_when(entry),
        location_raw=_one_line(entry.get("location")),
        description_text=_body(entry),
        source_id=f"{SYSTEM}:{board.id}",
        origin=board.origin,
        source_name=board.name if board.origin == "board" else "",
    )


def parse(body: bytes, board: Board) -> list[Item]:
    parsed = feedparser.parse(io.BytesIO(body))  # a stream, so a body is never taken for a file path
    if not parsed.get("version"):
        raise SourceParseError("feed answer is not RSS or Atom")
    if isinstance(parsed.get("bozo_exception"), SAXException):
        raise SourceParseError("feed answer is not well-formed XML")
    entries = parsed.get("entries") or []
    items = []
    for entry in entries:
        try:
            item = _item(entry, board)
        except Exception:  # one hostile entry must not stop its siblings
            item = None
        if item is not None:
            items.append(item)
    if entries and not items:
        raise SourceParseError(f"feed listed {len(entries)} entries and none had a title, a web link and a short id")
    return items


def fetch(board: Board, http: PoliteHttp) -> list[Item]:
    return parse(http.get(board.url), board)
