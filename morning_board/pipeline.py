"""One daily run: fetch every fetchable employer, label what came back, score it.

One broken source never sinks the run. A failed employer keeps yesterday's
postings, honestly marked stale; an employer that truly lists nothing loses them.
The only state carried between runs is the previously published JSON.
"""

import json
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

from morning_board.classify import classify_item, load_rules
from morning_board.config import load_employers, load_fields
from morning_board.http import PoliteHttp
from morning_board.matching import match_all
from morning_board.models import Item, Match, SourceHealth
from sources.base import check


@dataclass(frozen=True)
class RunReport:
    generated_at: datetime
    items: list[Item]  # freshly fetched only
    matches: dict[str, list[Match]]
    health: list[SourceHealth]
    first_seen: dict[str, str]
    stale_ids: frozenset[str]
    carried: tuple[dict, ...]  # yesterday's exported items of failed employers, stale: true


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


def _carry(old: dict, slugs: set[str]) -> dict | None:
    """Yesterday's exported item, stale, keeping only matches to fields that still exist."""
    matches = old.get("matches")
    kept = [m for m in matches if isinstance(m, dict) and m.get("field") in slugs] if isinstance(matches, list) else []
    return dict(old, stale=True, matches=kept) if kept else None


def run_daily(
    root: Path,
    now: datetime,
    http: PoliteHttp,
    previous: dict | None = None,
    systems: dict | None = None,
    only: str | None = None,
) -> RunReport:
    """`only` limits the run to one employer, given as its source id or `system:slug`.
    A limited run is for probing; its report is never exported."""
    if systems is None:
        from sources import SYSTEMS as systems
    root = Path(root)
    fields = load_fields(root)
    employers = load_employers(root, fields)
    rules = load_rules(root)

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

    for employer in employers:
        module = systems.get(employer.system)
        if module is None:  # link-only, or a system with no adapter yet
            continue
        source_id = f"{module.SYSTEM}:{employer.slug}"
        if only is not None and only not in (source_id, f"{employer.system}:{employer.slug}"):
            continue
        fetched, status = check(module, employer, http, now)
        labelled: list[Item] = []
        if status.status != "failed":
            try:
                labelled = [classify_item(item, employer, rules) for item in fetched]
            except Exception as exc:  # one employer's odd posting must not sink the run
                reason = f"unexpected {type(exc).__name__} in classification"
                status = replace(status, status="failed", count=0, reason=reason)
        if status.status == "failed":
            yesterday = [c for old in old_by_source.get(source_id, []) if (c := _carry(old, slugs))]
            if yesterday:
                carried += yesterday
                status = replace(status, status="stale", count=len(yesterday))
        health.append(status)
        for item in labelled:
            if item.id not in seen:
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
    )
