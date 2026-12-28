"""Write the two files the page reads: jobs.json and meta.json.

Output is deterministic: sorted keys, items sorted by id, UTF-8, LF line
endings, so the same inputs and the same `now` give identical bytes.
"""

import json
from pathlib import Path

from morning_board.models import Board, Employer, Field, Item
from morning_board.pipeline import SCORE_PLACES, RunReport
from morning_board.restrictions import job_restrictions
from morning_board.text import clean

EXPORT_REGIONS = ["KR", "US", "CA", "UK", "GLOBAL"]


def _dump(path: Path, obj: dict) -> None:
    # A broken character that got past the adapters is cleaned here too, so
    # one posting can never stop the whole board from being written.
    text = clean(json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=1) + "\n")
    path.write_bytes(text.encode("utf-8"))


def _item_dict(item: Item, report: RunReport) -> dict:
    citizenship, no_sponsorship = job_restrictions(item.title, item.description_text)
    return {
        "id": item.id,
        "kind": item.kind,
        "title": item.title,
        "org": item.org,
        "url": item.url,
        "posted_at": item.posted_at.isoformat() if item.posted_at else None,
        "first_seen": report.first_seen[item.id],
        "location_raw": item.location_raw,
        "region": item.region,
        "eligible_regions": list(item.eligible_regions),
        "remote": item.remote,
        "sponsorship": "unknown",  # constant, for a cached copy of the page from before quotes
        "citizenship_required": citizenship,
        "no_visa_sponsorship": no_sponsorship,
        "visa_mentions": list(item.visa_mentions),
        "visa_quotes": list(item.visa_quotes),
        "visa_more": item.visa_more,
        "paid": item.paid,
        "pay_quote": item.pay_quote,
        "origin": item.origin,
        "h1b_lottery_exempt": item.h1b_lottery_exempt,
        "source_id": item.source_id,
        "source_name": item.source_name,
        "stale": False,
        "matches": [
            {"field": m.field, "score": round(m.score, SCORE_PLACES), "why": list(m.why), "title_hit": m.title_hit}
            for m in report.matches[item.id]
        ],
    }


def _exported_items(report: RunReport) -> list[dict]:
    """Fresh items with a match, then carried ones; the first of any repeated id wins."""
    by_id: dict[str, dict] = {}
    for item in report.items:
        if item.id in report.matches:
            by_id.setdefault(item.id, _item_dict(item, report))
    for old in report.carried:
        by_id.setdefault(old["id"], _carried_dict(old))
    return [by_id[i] for i in sorted(by_id)]


def _carried_dict(old: dict) -> dict:
    """Yesterday's item in today's shape: a board published before source_name
    or the quotes existed gets them empty, and its verdicts are not carried
    (an old "no" for pay was read from prose, which never hides a job now)."""
    return {
        "source_name": "", "visa_quotes": [], "visa_more": 0, "pay_quote": "", **old,
        "sponsorship": "unknown", "paid": "unknown",
    }


def _source_status(statuses: list[str]) -> str:
    if all(s == "empty" for s in statuses):
        return "empty"
    if all(s in ("ok", "empty") for s in statuses):
        return "ok"
    if all(s in ("failed", "stale") for s in statuses):
        return "failed"
    return "partial"


def board_rows(boards: list[Board], health: dict, items: list[dict]) -> list[dict]:
    """One row per board that is read, for meta.json. A board's source id is
    "<kind>:<id>"; a board with no health entry is "unknown", never "ok"."""
    rows = []
    for b in boards:
        if b.kind == "link":
            continue
        source_id = f"{b.kind}:{b.id}"
        h = health.get(source_id)
        rows.append({
            "id": b.id, "name": b.name, "kind": b.kind, "origin": b.origin,
            "status": h.status if h else "unknown",
            "count": sum(1 for i in items if i["source_id"] == source_id),
            "reason": h.reason if h else "",
        })
    return rows


def board_links(boards: list[Board]) -> list[dict]:
    """The boards the page lists but never reads, for meta.json: name, address, reason."""
    return [{"name": b.name, "url": b.url, "reason": b.reason} for b in boards if b.kind == "link"]


def export_site(
    report: RunReport,
    employers: list[Employer],
    fields: list[Field],
    out_dir: Path,
    systems: dict | None = None,
    boards: list[Board] | None = None,
) -> None:
    if systems is None:
        from sources import SYSTEMS as systems
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    generated = report.generated_at.isoformat()

    items = _exported_items(report)
    count_by_source: dict[str, int] = {}
    for item in items:
        count_by_source[item["source_id"]] = count_by_source.get(item["source_id"], 0) + 1
    health = {h.source_id: h for h in report.health}

    employer_rows = []
    by_system: dict[str, list[str]] = {}  # adapter key -> employer statuses
    for e in employers:
        module = systems.get(e.system)
        if module is None:
            status, count, reason = "link-only", 0, e.verified_result
        else:
            source_id = f"{module.SYSTEM}:{e.slug}"
            h = health[source_id]
            status, reason = h.status, h.reason
            count = count_by_source.get(source_id, 0)
            by_system.setdefault(e.system, []).append(status)
        employer_rows.append({
            "name": e.name, "type": e.type, "system": e.system,
            "careers_url": e.careers_url, "region": e.region,
            "h1b_lottery_exempt": e.h1b_lottery_exempt,
            "status": status, "count": count, "reason": reason,
        })

    sources = []
    for system, statuses in by_system.items():
        prefix = f"{systems[system].SYSTEM}:"
        sources.append({
            "id": system,
            "status": _source_status(statuses),
            "ok": sum(s in ("ok", "empty") for s in statuses),
            "failed": sum(s in ("failed", "stale") for s in statuses),
            "count": sum(n for sid, n in count_by_source.items() if sid.startswith(prefix)),
            "checked_at": generated,
        })
    if "saramin" not in systems:
        sources.append({
            "id": "saramin", "status": "disabled", "reason": "no key",
            "ok": 0, "failed": 0, "count": 0, "checked_at": generated,
        })

    _dump(out_dir / "jobs.json", {"schema": 1, "generated_at": generated, "items": items})
    _dump(out_dir / "meta.json", {
        "schema": 1,
        "generated_at": generated,
        "fields": [{"slug": f.slug, "name": f.name} for f in fields],
        "regions": EXPORT_REGIONS,
        "sources": sources,
        "employers": employer_rows,
        "boards": board_rows(boards or [], health, items),
        "board_links": board_links(boards or []),
        "counts": {"fetched": len(report.items), "matched": len(items), "dropped_bad_link": report.dropped_bad_link},
    })
