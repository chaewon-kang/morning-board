"""Check every fetchable employer in config/employers.yaml with the project's own adapter.

    uv run python scripts/verify_employers.py [--write]

Prints one line per employer: `status count name`. Link-only entries are printed
as `link-only` and never requested. With --write, `verified` and `verified_result`
of the fetchable entries are updated in config/employers.yaml.
"""

import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from morning_board.config import load_employers, load_fields  # noqa: E402
from morning_board.http import USER_AGENT, PoliteHttp  # noqa: E402
from sources import SYSTEMS  # noqa: E402
from sources.base import check  # noqa: E402

DIRECTORY = ROOT / "config" / "employers.yaml"


def verified_result(health) -> str:
    if health.status == "ok":
        return f"ok: {health.count} postings"
    if health.status == "empty":
        return "empty: 0 postings"
    return f"failed: {health.reason}"


def write_directory(path: Path, entries: list) -> None:
    """Write the directory with LF line endings on every platform, replacing the file in one step."""
    text = yaml.safe_dump(entries, sort_keys=False, allow_unicode=True, width=1000)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    os.replace(tmp, path)


def main(argv: list[str]) -> int:
    write = "--write" in argv
    employers = load_employers(ROOT, load_fields(ROOT))
    now = datetime.now(timezone.utc)
    http = PoliteHttp(Path(tempfile.mkdtemp(prefix="employers-")), user_agent=USER_AGENT)
    results: dict[tuple[str, str], str] = {}
    for e in employers:
        module = SYSTEMS.get(e.system)
        if e.system == "link_only" or module is None:
            print(f"link-only 0 {e.name}" if e.system == "link_only" else f"no-adapter 0 {e.name}")
            continue
        _items, health = check(module, e, http, now)
        print(f"{health.status} {health.count} {e.name}")
        results[(e.system, e.slug)] = verified_result(health)
    if write:
        entries = yaml.safe_load(DIRECTORY.read_text(encoding="utf-8"))
        today = now.date().isoformat()
        for entry in entries:
            result = results.get((entry["system"], entry["slug"]))
            if result is not None:
                entry["verified"], entry["verified_result"] = today, result
        write_directory(DIRECTORY, entries)
    return 1 if any(not r.startswith("ok") for r in results.values()) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
