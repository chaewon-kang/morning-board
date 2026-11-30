"""Read a few addresses once, politely, and write down every answer.

    python scripts/probe.py TARGETS_FILE OUT_DIR

A research tool, run from a GitHub runner on a throwaway branch (see
probe/README.md). One GET per address, no retry, no cache. A failure is
recorded in the result, never raised, so one bad address leaves the rest intact.
"""

import json
import re
import sys
import time
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlsplit

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from morning_board.http import MAX_REDIRECTS, USER_AGENT  # noqa: E402

MAX_TARGETS = 60
HEAD_CHARS = 120_000
MAX_HEAD_CHARS = 1_000_000
MAX_BODY_BYTES = 5_000_000  # a research probe has no use for more than this of one answer
MIN_INTERVAL = 2.0
TIMEOUT = 20.0
_OVERRIDE = re.compile(r"\s+\|\s+head=(\S*)\s*$")
_RESULT_FILE = re.compile(r"[0-9]{2}\.json")
_CHARSET = re.compile(r"charset\s*=\s*[\"']?([\w.:-]+)", re.IGNORECASE)


def make_client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    """The probe's own client: the project's User-Agent, redirects capped, certificates checked."""
    return httpx.Client(
        headers={"User-Agent": USER_AGENT},
        timeout=TIMEOUT,
        follow_redirects=True,
        max_redirects=MAX_REDIRECTS,
        transport=transport,
    )


def read_targets(path: Path) -> list[str]:
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    stripped = (line.strip() for line in lines)
    return [line for line in stripped if line and not line.startswith("#")]


def is_textual(content_type: str) -> bool:
    kind = content_type.split(";", 1)[0].strip().lower()
    return kind.startswith("text/") or "xml" in kind or "json" in kind


def parse_target(line: str, default_head: int = HEAD_CHARS) -> tuple[str, int]:
    """Split `ADDRESS | head=N` into the address and the head length (a bad N is ignored)."""
    match = _OVERRIDE.search(line)
    if not match:
        return line.strip(), default_head
    value = match.group(1)
    head = default_head
    if len(value) <= 7 and value.isascii() and value.isdigit() and int(value) > 0:
        head = min(int(value), MAX_HEAD_CHARS)
    return line[: match.start()].strip(), head


def decode_head(body: bytes, content_type: str, head_chars: int = HEAD_CHARS) -> str:
    match = _CHARSET.search(content_type)
    charset = match.group(1) if match else "utf-8"
    try:
        text = body.decode(charset, errors="replace")
    except LookupError:
        text = body.decode("utf-8", errors="replace")
    return text[:head_chars]


def write_json(path: Path, data) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    path.write_bytes(text.encode("utf-8"))


def blank(url: str, error: str | None) -> dict:
    return {
        "url": url,
        "status": None,
        "content_type": "",
        "final_url": "",
        "bytes": 0,
        "truncated": False,
        "body_head": "",
        "error": error,
    }


def fetch_one(client: httpx.Client, url: str, head_chars: int, max_body: int) -> dict:
    record = blank(url, None)
    try:
        with client.stream("GET", url) as response:
            body = b""
            truncated = False
            for chunk in response.iter_bytes():
                body += chunk
                if len(body) > max_body:
                    body, truncated = body[:max_body], True
                    break
        content_type = response.headers.get("content-type", "")
        record.update(
            status=response.status_code,
            content_type=content_type,
            final_url=str(response.url),
            bytes=len(body),
            truncated=truncated,
            body_head=decode_head(body, content_type, head_chars) if is_textual(content_type) else "",
        )
    except Exception as exc:  # noqa: BLE001 - a failure is data here, whatever its type
        record["status"] = None
        record["error"] = type(exc).__name__
    return record


def run_probe(
    targets: list[str],
    out_dir: Path,
    client: httpx.Client,
    *,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    min_interval: float = MIN_INTERVAL,
    head_chars: int = HEAD_CHARS,
    max_body: int = MAX_BODY_BYTES,
) -> list[dict]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.iterdir():  # an earlier run's own files only; nothing else, nothing outside
        if old.is_file() and (_RESULT_FILE.fullmatch(old.name) or old.name == "index.json"):
            old.unlink()
    last_request: dict[str, float] = {}
    index: list[dict] = []
    for n, line in enumerate(targets, start=1):
        url, head = parse_target(line, head_chars)
        if n > MAX_TARGETS:
            index.append(
                {"n": n, "url": url, "status": None, "bytes": 0, "truncated": False,
                 "error": f"skipped: over the limit of {MAX_TARGETS}"}
            )
            continue
        error = None
        host = None
        if not url.startswith(("http://", "https://")):
            error = "refused: not http(s)"
        else:
            try:
                host = urlsplit(url).hostname
            except ValueError:
                pass
            if not host:
                error = "refused: invalid address"
        if error:
            record = blank(url, error)
        else:
            last = last_request.get(host)
            if last is not None:
                remaining = last + min_interval - clock()
                if remaining > 0:
                    sleep(remaining)
            last_request[host] = clock()
            record = fetch_one(client, url, head, max_body)
            last_request[host] = clock()
        write_json(out_dir / f"{n:02d}.json", record)
        index.append(
            {"n": n, "url": url, "status": record["status"], "bytes": record["bytes"],
             "truncated": record["truncated"], "error": record["error"]}
        )
    write_json(out_dir / "index.json", index)
    return index


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: python scripts/probe.py TARGETS_FILE OUT_DIR", file=sys.stderr)
        return 2
    targets = read_targets(Path(argv[1]))
    with make_client() as client:
        index = run_probe(targets, Path(argv[2]), client)
    for row in index:
        print(f"{row['n']:02d} {row['status']} {row['bytes']} {row['error'] or ''} {row['url'].split('?', 1)[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
