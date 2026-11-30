"""One daily run: fetch every fetchable employer, then every board, label what came back, score it.

One broken source never sinks the run. A failed employer keeps yesterday's
postings, honestly marked stale; an employer that truly lists nothing loses them.
The only state carried between runs is the previously published JSON.
"""

import json
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, datetime
from pathlib import Path

from morning_board.classify import classify_item, load_rules
from morning_board.config import load_boards, load_employers, load_fields
from morning_board.http import PoliteHttp
from morning_board.matching import HALF_LIFE_DAYS, match_all
from morning_board.models import Item, Match, SourceHealth
from morning_board.validate import is_web_url
from sources.base import check

BREAKER_FAILURES = 3  # employers of one system (boards of one kind) in a row whose host failed
RUN_BUDGET_SECONDS = 8 * 60  # the job's limit is 20 minutes; this leaves room to publish
STALE_DAYS = 7  # a carried posting stale for longer is dropped: the seven-day grace of QUESTIONS.md Q12
SCORE_PLACES = 3  # decimal places of an exported score


@dataclass(frozen=True)
class RunReport:
    generated_at: datetime
    items: list[Item]  # freshly fetched only
    matches: dict[str, list[Match]]
    health: list[SourceHealth]
    first_seen: dict[str, str]
    stale_ids: frozenset[str]
    carried: tuple[dict, ...]  # yesterday's exported items of failed employers, stale: true
    dropped_bad_link: int = 0  # postings whose link was not http(s), left out


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_previous(directory: Path) -> dict | None:
    """The last published jobs.json and meta.json, or None if absent or invalid. Never raises."""
    try:
        jobs = _read_json(Path(directory) / "jobs.json")
        meta = _read_json(Path(directory) / "meta.json")
        if not (isinstance(jobs, dict) and isinstance(meta, dict)):
            return None
        if jobs.get("schema") != 1 or meta.get("schema") != 1:
            return None
        items = jobs.get("items")
        if not isinstance(items, list):
            return None
        for item in items:
            if not (isinstance(item, dict) and isinstance(item.get("id"), str)
                    and isinstance(item.get("source_id"), str)):
                return None
        return {"jobs": jobs, "meta": meta}
    except Exception:  # unreadable, undecodable, malformed: all mean "no yesterday"
        return None


def _carry(old: dict, slugs: set[str], today: date, decay: float) -> dict | None:
    """Yesterday's exported item, stale since the day it was first carried,
    keeping only matches to fields that still exist. A dated item's scores
    decay as a fresh one's would; one stale for more than STALE_DAYS is dropped."""
    since = old.get("stale_since") if old.get("stale") is True else None
    try:
        since_day = date.fromisoformat(since) if isinstance(since, str) else today
    except ValueError:
        since_day = today
    if (today - since_day).days > STALE_DAYS:
        return None
    factor = decay if old.get("posted_at") else 1.0
    matches = old.get("matches")
    kept = []
    for m in matches if isinstance(matches, list) else []:
        if not (isinstance(m, dict) and m.get("field") in slugs):
            continue
        # A board exported before title_hit existed: count the match as a title
        # hit, so the page's default filter hides nothing by accident.
        m = dict(m, title_hit=m.get("title_hit", True))
        if isinstance(m.get("score"), (int, float)):
            m["score"] = round(m["score"] * factor, SCORE_PLACES)
        kept.append(m)
    return dict(old, stale=True, stale_since=since_day.isoformat(), matches=kept) if kept else None


def _without_quotes(carried: dict) -> dict:
    """A carried item of a board whose posts are not quoted: no visa or pay
    quote, and the quotes it held counted with the visa sentences left out."""
    quotes = carried.get("visa_quotes")
    more = carried.get("visa_more")
    more = more if isinstance(more, int) and not isinstance(more, bool) and more > 0 else 0
    return dict(carried, visa_quotes=[], pay_quote="",
                visa_more=more + (len(quotes) if isinstance(quotes, list) else 0))


def _decay_since(previous: dict | None, now: datetime) -> float:
    """2 ** (-days / HALF_LIFE_DAYS) for the days since the previous board was made; 1 if unknown."""
    try:
        then = datetime.fromisoformat(previous["jobs"]["generated_at"])
        days = max((now - then).total_seconds() / 86400, 0.0)
    except (TypeError, KeyError, ValueError):
        return 1.0
    return 2 ** (-days / HALF_LIFE_DAYS)


def run_daily(
    root: Path,
    now: datetime,
    http: PoliteHttp,
    previous: dict | None = None,
    systems: dict | None = None,
    only: str | None = None,
    budget_seconds: float = RUN_BUDGET_SECONDS,
    clock: Callable[[], float] = time.monotonic,
) -> RunReport:
    """`only` limits the run to one employer, given as its source id or `system:slug`.
    A limited run is for probing; its report is never exported.

    A slow host must not use up the job's time limit: after BREAKER_FAILURES
    employers of one system in a row fail because the host is struggling, the
    rest of that system is not asked today, and once `budget_seconds` of
    `clock` have passed no further employer is asked. Each employer not asked
    is failed and keeps yesterday's postings like any other failure."""
    if systems is None:
        from sources import SYSTEMS as systems
    root = Path(root)
    fields = load_fields(root)
    employers = load_employers(root, fields)
    rules = load_rules(root)
    started = clock()
    troubles: dict[str, int] = {}  # system -> employers in a row whose host failed
    decay = _decay_since(previous, now)

    old_items = previous["jobs"]["items"] if previous else []
    old_by_source: dict[str, list[dict]] = {}
    old_first_seen: dict[str, str] = {}
    for old in old_items:
        old_by_source.setdefault(old["source_id"], []).append(old)
        if isinstance(old.get("first_seen"), str):
            old_first_seen[old["id"]] = old["first_seen"]

    slugs = {f.slug for f in fields}
    today = now.date().isoformat()
    items: list[Item] = []
    seen: set[str] = set()
    health: list[SourceHealth] = []
    carried: list[dict] = []
    dropped_bad_link = 0

    # (adapter, target, system or kind, classifier). Employers come first, then boards;
    # an employer with no adapter is link-only and left out, a board with none is reported.
    # A board of kind "link" is never fetched: the page only lists it.
    targets = []
    for employer in employers:
        module = systems.get(employer.system)
        if module is not None:
            targets.append((module, employer, employer.system,
                            lambda item, employer=employer: classify_item(item, employer, rules)))
    for board in load_boards(root):
        if board.kind == "link":
            continue
        targets.append((systems.get(board.kind), board, board.kind,
                        lambda item, board=board: classify_item(item, None, rules, prior=board.region,
                                                                excerpts=board.excerpts)))

    for module, target, system, classify in targets:
        source_id = f"{module.SYSTEM if module else system}:{target.slug}"
        if only is not None and only not in (source_id, f"{system}:{target.slug}"):
            continue
        if module is None:
            fetched, status = [], SourceHealth(source_id, "failed", 0, now, f"no adapter for kind {system}")
        elif troubles.get(system, 0) >= BREAKER_FAILURES:
            fetched, status = [], SourceHealth(source_id, "failed", 0, now, "host unavailable")
        elif clock() - started >= budget_seconds:
            fetched, status = [], SourceHealth(source_id, "failed", 0, now, "run budget used up")
        else:
            fetched, status = check(module, target, http, now)
            troubles[system] = troubles.get(system, 0) + 1 if status.host_trouble else 0
        labelled: list[Item] = []
        if status.status != "failed":
            try:
                labelled = [classify(item) for item in fetched]
            except Exception as exc:  # one source's odd posting must not sink the run
                reason = f"unexpected {type(exc).__name__} in classification"
                status = replace(status, status="failed", count=0, reason=reason)
        if status.status == "failed":
            yesterday = [c for old in old_by_source.get(source_id, [])
                         if (c := _carry(old, slugs, now.date(), decay))]
            if getattr(target, "excerpts", True) is False:  # a board whose posts are not quoted
                yesterday = [_without_quotes(c) for c in yesterday]
            if yesterday:
                carried += yesterday
                status = replace(status, status="stale", count=len(yesterday))
        health.append(status)
        for item in labelled:
            if not is_web_url(item.url):  # one bad link must not block the whole board
                dropped_bad_link += 1
            elif item.id not in seen:
                seen.add(item.id)
                items.append(item)

    return RunReport(
        generated_at=now,
        items=items,
        matches=match_all(items, fields, now),
        health=health,
        first_seen={i.id: old_first_seen.get(i.id, today) for i in items},
        stale_ids=frozenset(c["id"] for c in carried),
        carried=tuple(carried),
        dropped_bad_link=dropped_bad_link,
    )
