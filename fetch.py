"""Daily run from the command line: fetch, score, validate, and only then publish.

    uv run python fetch.py [--out public/data] [--previous DIR] [--only SOURCE_ID]

The new files are written to a temporary directory beside --out and checked
there. Only a valid board replaces the old one; otherwise --out is left exactly
as it was and the exit code is 1.
"""

import argparse
import os
import shutil
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from morning_board.config import load_employers, load_fields
from morning_board.export import export_site
from morning_board.http import USER_AGENT, PoliteHttp
from morning_board.models import ConfigError
from morning_board.pipeline import load_previous, run_daily
from morning_board.validate import validate_export

FILES = ("jobs.json", "meta.json")  # published in this order: the page reads meta last


def _resolve(root: Path, value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else root / path


def _summary(report, matched: int) -> str:
    statuses = Counter(h.status for h in report.health)
    parts = ", ".join(f"{n} {s}" for s, n in sorted(statuses.items())) or "none"
    return f"employers: {parts}\nitems fetched: {len(report.items)}\nitems matched: {matched}"


def main(argv, *, root: Path, http, now: datetime, systems: dict) -> int:
    parser = argparse.ArgumentParser(prog="fetch.py")
    parser.add_argument("--out", default="public/data")
    parser.add_argument("--previous", default=None, help="directory of the last published files (default: --out)")
    parser.add_argument("--only", default=None, help="limit the run to one employer, as system:slug")
    args = parser.parse_args(argv)

    root = Path(root)
    out = _resolve(root, args.out)
    previous = load_previous(_resolve(root, args.previous) if args.previous else out)

    try:
        report = run_daily(root, now, http, previous=previous, systems=systems, only=args.only)
        fields = load_fields(root)
        employers = load_employers(root, fields)
    except ConfigError as exc:
        print(f"configuration error: {exc}", file=sys.stderr)
        return 1

    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=".board-", dir=out.parent))
    try:
        export_site(report, employers, fields, tmp, systems=systems)
        problems = validate_export(tmp)
        matched = len(report.carried) + sum(1 for i in report.items if i.id in report.matches)
        print(_summary(report, matched))
        if problems:
            print(f"INVALID, {out} left untouched:", file=sys.stderr)
            for problem in problems:
                print(f"  - {problem}", file=sys.stderr)
            return 1
        out.mkdir(parents=True, exist_ok=True)
        for name in FILES:
            os.replace(tmp / name, out / name)
        print(f"published to {out}")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    from sources import SYSTEMS

    here = Path(__file__).resolve().parent
    sys.exit(main(
        sys.argv[1:],
        root=here,
        http=PoliteHttp(cache_dir=here / "cache", user_agent=USER_AGENT),
        now=datetime.now(timezone.utc),
        systems=SYSTEMS,
    ))
