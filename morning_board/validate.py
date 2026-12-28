"""Check an exported board before it is allowed to replace the published one."""

import json
import re
from pathlib import Path

from morning_board.models import REGIONS

ITEM_KEYS = (
    "id", "kind", "title", "org", "url", "posted_at", "first_seen", "location_raw",
    "region", "eligible_regions", "remote", "sponsorship", "visa_mentions", "paid",
    "origin", "h1b_lottery_exempt", "source_id", "stale", "matches",
)
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
QUOTE_MAX = 244  # 240 characters and a mark ("… " or " …") at each end


def is_web_url(url) -> bool:
    """The only links the board publishes: http:// or https://."""
    return isinstance(url, str) and url.startswith(("http://", "https://"))


def _load(directory: Path, name: str, problems: list[str]):
    try:
        data = json.loads((directory / name).read_text(encoding="utf-8"))
    except Exception as exc:  # unreadable, undecodable, too deeply nested
        problems.append(f"{name}: cannot read: {type(exc).__name__}")
        return None
    if not isinstance(data, dict):
        problems.append(f"{name}: expected an object at the top level")
        return None
    if data.get("schema") != 1:
        problems.append(f"{name}: schema must be 1")
    return data


def _has_key(node, key: str) -> bool:
    if isinstance(node, dict):
        return key in node or any(_has_key(v, key) for v in node.values())
    if isinstance(node, list):
        return any(_has_key(v, key) for v in node)
    return False


def _check_item(item, slugs: set[str], where: str) -> list[str]:
    if not isinstance(item, dict):
        return [f"{where}: not an object"]
    problems = [f"{where}: missing '{k}'" for k in ITEM_KEYS if k not in item]
    if not isinstance(item.get("id"), str):
        problems.append(f"{where}: id must be a string")
    if not is_web_url(item.get("url")):
        problems.append(f"{where}: url must start with http:// or https://")
    since = item.get("stale_since")
    if item.get("stale") is True:
        if not (isinstance(since, str) and _DATE.fullmatch(since)):
            problems.append(f"{where}: a stale item needs stale_since as YYYY-MM-DD")
    elif "stale_since" in item:
        problems.append(f"{where}: stale_since on an item that is not stale")
    if not isinstance(item.get("region"), str) or item["region"] not in REGIONS:
        problems.append(f"{where}: unknown region {item.get('region')!r}")
    eligible = item.get("eligible_regions", [])
    if not isinstance(eligible, list) or any(not isinstance(r, str) or r not in REGIONS for r in eligible):
        problems.append(f"{where}: unknown eligible_regions {eligible!r}")
    if not isinstance(item.get("org"), str) and "org" in item:
        problems.append(f"{where}: org must be a string (empty when the employer is not stated)")
    if "source_name" in item and not isinstance(item["source_name"], str):
        problems.append(f"{where}: source_name must be a string")
    for key in ("citizenship_required", "no_visa_sponsorship"):
        if key in item and not isinstance(item[key], bool):
            problems.append(f"{where}: {key} must be a boolean")
    # The quotes are optional: a board published before 2026-11-30 has neither.
    quotes = item.get("visa_quotes", [])
    if not isinstance(quotes, list) or any(not isinstance(q, str) or len(q) > QUOTE_MAX for q in quotes):
        problems.append(f"{where}: visa_quotes must be a list of strings of at most {QUOTE_MAX} characters")
    pay = item.get("pay_quote", "")
    if not isinstance(pay, str) or len(pay) > QUOTE_MAX:
        problems.append(f"{where}: pay_quote must be a string of at most {QUOTE_MAX} characters")
    more = item.get("visa_more", 0)
    if not isinstance(more, int) or isinstance(more, bool) or more < 0:
        problems.append(f"{where}: visa_more must be a whole number, 0 or more")
    matches = item.get("matches", [])
    if not isinstance(matches, list):
        problems.append(f"{where}: matches must be a list")
    else:
        for m in matches:
            field = m.get("field") if isinstance(m, dict) else None
            if not isinstance(field, str) or field not in slugs:
                problems.append(f"{where}: match names a field not in meta.fields")
            elif not isinstance(m.get("title_hit"), bool):
                problems.append(f"{where}: a match needs title_hit, true or false")
    return problems


_BOARD_STRING_KEYS = ("id", "name", "kind", "origin", "status", "reason")


def _check_boards(boards) -> list[str]:
    """meta.boards is optional (a board published before boards existed has none); when present it is typed."""
    if not isinstance(boards, list):
        return ["meta.json: boards must be a list"]
    problems = []
    for n, row in enumerate(boards):
        if not isinstance(row, dict):
            problems.append(f"meta.json: boards[{n}] is not an object")
            continue
        for k in _BOARD_STRING_KEYS:
            if not isinstance(row.get(k), str):
                problems.append(f"meta.json: boards[{n}] needs '{k}' as a string")
        count = row.get("count")
        if not isinstance(count, int) or isinstance(count, bool):
            problems.append(f"meta.json: boards[{n}] needs 'count' as a whole number")
    return problems


def _check_board_links(links) -> list[str]:
    """meta.board_links is optional (a board published before links existed has none); when present it is typed."""
    if not isinstance(links, list):
        return ["meta.json: board_links must be a list"]
    problems = []
    for n, row in enumerate(links):
        if not isinstance(row, dict):
            problems.append(f"meta.json: board_links[{n}] is not an object")
            continue
        for k in ("name", "reason"):
            if not isinstance(row.get(k), str) or not row[k].strip():
                problems.append(f"meta.json: board_links[{n}] needs '{k}' as a non-empty string")
        if not is_web_url(row.get("url")):
            problems.append(f"meta.json: board_links[{n}] needs a 'url' starting with http:// or https://")
    return problems


def validate_export(out_dir: Path) -> list[str]:
    """Problems found in out_dir/jobs.json and meta.json; an empty list means valid. Never raises."""
    try:
        return _validate(Path(out_dir))
    except Exception as exc:  # a shape nobody foresaw is itself a problem
        return [f"unexpected {type(exc).__name__} while validating"]


def _validate(out_dir: Path) -> list[str]:
    problems: list[str] = []
    jobs = _load(out_dir, "jobs.json", problems)
    meta = _load(out_dir, "meta.json", problems)

    slugs: set[str] = set()
    if meta is not None:
        fields = meta.get("fields")
        if isinstance(fields, list):
            slugs = {f["slug"] for f in fields if isinstance(f, dict) and isinstance(f.get("slug"), str)}
        else:
            problems.append("meta.json: fields must be a list")
        if "boards" in meta:
            problems += _check_boards(meta["boards"])
        if "board_links" in meta:
            problems += _check_board_links(meta["board_links"])

    if jobs is not None:
        items = jobs.get("items")
        if not isinstance(items, list) or not items:
            problems.append("jobs.json: no items (an empty board never replaces a good one)")
        else:
            ids: set = set()
            for n, item in enumerate(items):
                problems += _check_item(item, slugs, f"item {n}")
                item_id = item.get("id") if isinstance(item, dict) else None
                if not isinstance(item_id, str):
                    continue
                if item_id in ids:
                    problems.append(f"item {n}: duplicate id {item_id!r}")
                ids.add(item_id)
        if _has_key(jobs, "description_text"):
            problems.append("jobs.json: contains description_text")
    if meta is not None and _has_key(meta, "description_text"):
        problems.append("meta.json: contains description_text")
    return problems
