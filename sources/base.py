"""The source protocol and the one place a source's health is judged.

An adapter module exposes SYSTEM, KIND = "job", METHOD = "api",
fetch(employer, http) -> list[Item] and a pure parse(body, employer) -> list[Item].
"""

import re
from datetime import datetime

from morning_board.http import HttpError, PoliteHttp, redact
from morning_board.models import Employer, Item, SourceHealth

_URL = re.compile(r"https?://\S+")
_REASON_LIMIT = 200


class SourceParseError(Exception):
    """A source answered, but not in the shape its adapter knows."""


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
