import json
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest

from morning_board.http import USER_AGENT, PoliteHttp
from morning_board.models import Board
from sources import SYSTEMS, feed
from sources.base import SourceParseError
from sources.feed import parse

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "feed" / "neurostars.xml"
BODY = FIXTURE.read_bytes()

BOARD = Board(id="neurostars", name="NeuroStars", kind="feed", url="https://neurostars.org/tag/jobs.rss",
              origin="board", org="", region=None)
OWN = Board(id="lab-feed", name="Example Lab", kind="feed", url="https://lab.example.org/jobs.rss",
            origin="direct", org="Example Lab", region="US")


def rss(*items: str) -> bytes:
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>{"".join(items)}</channel></rss>'.encode()


def entry(title="Technician", link="https://e.org/1", extra="") -> str:
    parts = []
    if title is not None:
        parts.append(f"<title>{title}</title>")
    if link is not None:
        parts.append(f"<link>{link}</link>")
    return f"<item>{''.join(parts)}{extra}</item>"


@pytest.fixture(scope="module")
def items():
    return parse(BODY, BOARD)


def test_constants_and_registry():
    assert (feed.SYSTEM, feed.KIND, feed.METHOD) == ("feed", "job", "rss")
    assert SYSTEMS["feed"] is feed


def test_every_entry_is_parsed(items):
    assert len(items) == 5


def test_first_entry(items):
    first = items[0]
    assert first.title == "Post-doc vacancy in the SPM team"
    assert first.url == "https://neurostars.org/t/post-doc-vacancy-in-the-spm-team/39086"
    assert first.posted_at == datetime(2026, 11, 6, 11, 11, 2, tzinfo=timezone.utc)
    assert first.posted_at.utcoffset().total_seconds() == 0


def test_identity_of_a_board_item(items):
    first = items[0]
    assert first.id == "feed:neurostars:neurostars.org-topic-39086"
    assert first.source_id == "feed:neurostars"
    assert (first.kind, first.origin, first.org, first.source_name) == ("job", "board", "", "NeuroStars")
    assert first.location_raw == ""
    assert first.region == "UNKNOWN"


def test_an_employers_own_feed_keeps_its_declared_org_and_no_source_name():
    item = parse(rss(entry()), OWN)[0]
    assert (item.origin, item.org, item.source_name) == ("direct", "Example Lab", "")


def test_the_id_falls_back_to_the_link():
    assert parse(rss(entry(link="https://e.org/7")), BOARD)[0].id == "feed:neurostars:https://e.org/7"


def test_descriptions_are_text_not_markup(items):
    for item in items:
        assert "<" not in item.description_text and "&lt;" not in item.description_text
    assert items[0].description_text.startswith("Hi NeuroStars Community,\n")
    assert "SPM" in items[0].description_text


def test_a_title_with_markup_comes_out_as_text():
    body = rss(entry(title="&lt;b&gt;Lab&lt;/b&gt; Tech &amp;amp; &lt;script&gt;alert(1)&lt;/script&gt;Help"))
    title = parse(body, BOARD)[0].title
    assert "<" not in title and ">" not in title and "alert" not in title
    assert title.startswith("Lab Tech")


def test_a_title_is_one_line():
    assert parse(rss(entry(title="Lab\n   Tech")), BOARD)[0].title == "Lab Tech"


def test_an_entry_without_a_link_is_skipped_and_its_siblings_read():
    result = parse(rss(entry(link=None), entry(title="Kept", link="https://e.org/2")), BOARD)
    assert [i.title for i in result] == ["Kept"]


def test_an_entry_without_a_title_is_skipped():
    assert [i.title for i in parse(rss(entry(title=None), entry(title="Kept")), BOARD)] == ["Kept"]


@pytest.mark.parametrize("link", ["javascript:alert(1)", "mailto:a@b.c", "data:text/html,x", "//host/p", "ftp://h/p"])
def test_a_link_that_is_not_http_is_dropped(link):
    result = parse(rss(entry(link=link), entry(title="Kept", link="https://e.org/2")), BOARD)
    assert [i.title for i in result] == ["Kept"]


def test_a_long_title_is_cut_at_a_space_and_marked():
    title = "Research Technician " + "in the sleep laboratory " * 20
    (item,) = parse(rss(entry(title=title)), BOARD)
    assert len(item.title) <= 302 and item.title.endswith(" …")
    head = item.title[:-2]
    assert title.startswith(head) and title[len(head)] == " " and not head.endswith(" ")
    (short,) = parse(rss(entry(title="x" * 300)), BOARD)
    assert short.title == "x" * 300
    (unbroken,) = parse(rss(entry(title="x" * 1000)), BOARD)
    assert unbroken.title == "x" * 300 + " …"


def test_an_entry_with_a_very_long_id_is_skipped_and_counted():
    long_id = entry(title="Long", extra="<guid>" + "g" * 501 + "</guid>")
    ok_id = entry(title="Kept", link="https://e.org/2", extra="<guid>" + "g" * 500 + "</guid>")
    assert [i.title for i in parse(rss(long_id, ok_id), BOARD)] == ["Kept"]
    long_link = entry(title="Long", link="https://e.org/" + "p" * 500)  # no guid: the link is the id
    with pytest.raises(SourceParseError, match="2 entries"):
        parse(rss(long_id, long_link), BOARD)


def test_a_feed_whose_every_entry_is_unusable_is_a_failure():
    with pytest.raises(SourceParseError, match="2"):
        parse(rss(entry(link=None), entry(link="javascript:x")), BOARD)


def test_an_empty_feed_is_an_empty_list():
    assert parse(rss(), BOARD) == []
    assert parse(b'<feed xmlns="http://www.w3.org/2005/Atom"><title>t</title></feed>', BOARD) == []


@pytest.mark.parametrize("body", [
    b"<html><body><h1>Please sign in</h1></body></html>",
    b"<!doctype html><html><title>Error</title><p>503</p></html>",
    b'{"error": "nope"}',
    b"",
    b"   \n",
    b"\xff\xfe\x00\x01 binary",
    b'<rss version="2.0"><channel><title>t</title><item><title>cut</title><link>https://e.org/1</link>',
    BODY[: len(BODY) // 2],
])
def test_an_answer_that_is_not_a_feed_is_a_failure(body):
    with pytest.raises(SourceParseError):
        parse(body, BOARD)


def test_a_body_that_is_a_local_path_is_never_opened(tmp_path):
    # A real feed on disk; an answer whose bytes are exactly its path must not be read from it.
    local = tmp_path / "local.xml"
    local.write_bytes(rss(entry(title="From disk")))
    with pytest.raises(SourceParseError):
        parse(str(local).encode(), BOARD)


def test_atom_is_read_too():
    body = (b'<feed xmlns="http://www.w3.org/2005/Atom"><title>t</title><entry><id>tag:x,1</id>'
            b'<title>Atom job</title><link href="https://e.org/a"/><updated>2026-11-01T10:00:00+09:00</updated>'
            b'<summary type="html">&lt;p&gt;Body&lt;/p&gt;</summary></entry></feed>')
    item = parse(body, BOARD)[0]
    assert (item.id, item.title, item.url) == ("feed:neurostars:tag:x,1", "Atom job", "https://e.org/a")
    assert item.posted_at == datetime(2026, 11, 1, 1, 0, tzinfo=timezone.utc)
    assert item.description_text == "Body"


def test_posted_at_falls_back_to_none():
    assert parse(rss(entry()), BOARD)[0].posted_at is None
    assert parse(rss(entry(extra="<pubDate>not a date</pubDate>")), BOARD)[0].posted_at is None


def test_an_explicit_location_element_is_kept_and_the_body_is_never_mined():
    explicit = parse(rss(entry(extra="<location>Paris, France</location>")), BOARD)[0]
    assert explicit.location_raw == "Paris, France"
    mined = parse(rss(entry(extra="<description>Based in London, England.</description>")), BOARD)[0]
    assert mined.location_raw == ""


# The whole-project review's input: a post that does hold visa and pay wording.
TELLING_POST = entry(
    title="EEG Technician", link="https://neurostars.org/t/eeg-technician/1",
    extra="<description><![CDATA[<p>We study sleep with EEG.</p>"
          "<p>Visa sponsorship is available for this position.</p>"
          "<p>Salary: $41,600 per year</p>]]></description>",
)
SLEEP_FIELD = """\
name: Sleep
include: [eeg, technician]
exclude: []
require_any: []
weight: {job: 1, opp: 1, news: 1}
sources: all
"""


class FeedAnswer:
    """Stands in for the polite client and records what was asked."""

    def __init__(self, body: bytes):
        self.body, self.asked = body, []

    def get(self, url):
        self.asked.append(url)
        return self.body


def run_and_export(tmp_path, repo_root, boards_yaml: str) -> dict:
    """The daily run's own path: run_daily, then export_site, then the check."""
    from fetch import main

    root = tmp_path / "root"
    (root / "config").mkdir(parents=True)
    (root / "fields").mkdir()
    for name in ("regions.yaml", "visa.yaml"):
        (root / "config" / name).write_bytes((repo_root / "config" / name).read_bytes())
    (root / "fields" / "sleep.yaml").write_text(SLEEP_FIELD, encoding="utf-8")
    (root / "config" / "employers.yaml").write_text("[]\n", encoding="utf-8")
    (root / "config" / "boards.yaml").write_text(boards_yaml, encoding="utf-8")
    http = FeedAnswer(rss(TELLING_POST))
    now = datetime(2026, 11, 30, tzinfo=timezone.utc)
    assert main(["--out", "out"], root=root, http=http, now=now, systems=SYSTEMS) == 0
    assert http.asked == ["https://neurostars.org/tag/jobs.rss"]
    return {name: (root / "out" / name).read_text(encoding="utf-8") for name in ("jobs.json", "meta.json")}


NEUROSTARS = """\
- id: neurostars
  name: NeuroStars
  kind: feed
  url: https://neurostars.org/tag/jobs.rss
  origin: board
"""


def test_the_body_is_kept_for_matching_but_none_of_it_is_exported(tmp_path, repo_root):
    """A board's posts are not quoted (excerpts is false unless the board says
    true): the card gets the count of visa sentences, a label, and no words of the post."""
    files = run_and_export(tmp_path, repo_root, NEUROSTARS)
    for text in files.values():
        for words in ("We study sleep", "Visa sponsorship is available", "41,600", "per year", "description_text"):
            assert words not in text, words
    (item,) = json.loads(files["jobs.json"])["items"]
    assert (item["visa_quotes"], item["pay_quote"], item["visa_more"]) == ([], "", 1)
    assert item["source_name"] == "NeuroStars" and item["org"] == ""


def test_a_board_that_allows_excerpts_is_quoted(tmp_path, repo_root):
    files = run_and_export(tmp_path, repo_root, NEUROSTARS + "  excerpts: true\n")
    (item,) = json.loads(files["jobs.json"])["items"]
    assert item["visa_quotes"] == ["Visa sponsorship is available for this position."]
    assert (item["pay_quote"], item["visa_more"]) == ("$41,600 per year", 0)


def test_one_hostile_entry_does_not_stop_its_siblings():
    hostile = entry(title="x" * 100000, link="https://e.org/h", extra="<pubDate>99999-99-99 ‮ bad</pubDate>")
    result = parse(rss(entry(title="First"), hostile, entry(title="Last", link="https://e.org/3")), BOARD)
    assert result[0].title == "First" and result[-1].title == "Last"


def test_parse_emits_no_warnings(recwarn):
    parse(BODY, BOARD)
    assert not recwarn.list


def test_fetch_gets_the_board_address(tmp_path):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((str(request.url), request.headers["user-agent"]))
        return httpx.Response(200, content=BODY)

    http = PoliteHttp(tmp_path, user_agent=USER_AGENT, transport=httpx.MockTransport(handler))
    assert len(feed.fetch(BOARD, http)) == 5
    assert seen == [(BOARD.url, USER_AGENT)]
