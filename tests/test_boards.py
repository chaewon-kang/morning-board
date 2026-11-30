"""Boards as a kind of source: the model, the file, the labels, the export and the check."""

import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from conftest import previous_item
from morning_board.classify import classify_item
from morning_board.config import load_boards
from morning_board.export import board_links, board_rows
from morning_board.models import Board, ConfigError, Employer, SourceHealth
from morning_board.validate import validate_export

GOOD = """\
- id: neurostars
  name: NeuroStars
  kind: feed
  url: https://example.org/jobs.rss
  origin: board
  why: a community board
- id: lab-feed
  name: Example Lab jobs
  kind: feed
  url: https://lab.example.org/jobs.xml
  origin: direct
  org: Example Lab
  region: UK
- id: hn-hiring
  name: Hacker News "Who is hiring?"
  kind: link
  url: https://news.ycombinator.com/
  origin: board
  reason: its terms forbid automated reading
"""


def write_boards(root, text):
    (root / "config").mkdir(exist_ok=True)
    (root / "config" / "boards.yaml").write_text(text, encoding="utf-8")
    return root


def entry(**over):
    values = {"id": "b1", "name": "B One", "kind": "feed", "url": "https://example.org/f", "origin": "board"}
    values.update(over)
    return "- " + json.dumps(values) + "\n"


def load_boards_from(text):
    with tempfile.TemporaryDirectory() as d:
        return load_boards(write_boards(Path(d), text))


# ------------------------------------------------------------------ the file

def test_a_valid_boards_file_loads(tmp_path):
    boards = load_boards(write_boards(tmp_path, GOOD))
    assert [b.id for b in boards] == ["neurostars", "lab-feed", "hn-hiring"]
    ns, lab, hn = boards
    assert (ns.origin, ns.org, ns.region, ns.slug) == ("board", "", None, "neurostars")
    assert (lab.origin, lab.org, lab.region) == ("direct", "Example Lab", "UK")
    assert (hn.kind, hn.url, hn.reason) == ("link", "https://news.ycombinator.com/", "its terms forbid automated reading")


def test_an_empty_list_is_valid_and_a_missing_file_is_not(tmp_path):
    assert load_boards(write_boards(tmp_path, "[]\n")) == []
    assert load_boards(write_boards(tmp_path, "# only a comment\n")) == []
    with pytest.raises(ConfigError, match="boards.yaml"):
        load_boards(tmp_path / "nowhere")


LINKED = {
    'Hacker News "Who is hiring?"', "jobs.ac.uk", "BRIC BioJob", "HigherEdJobs", "Nature Careers",
    "Science Careers", "Society for Neuroscience NeuroJobs", "사람인 (Saramin)", "잡코리아 (JobKorea)",
    "하이브레인넷 (HiBrain)",
}


def test_the_real_boards_file_loads(repo_root):
    boards = load_boards(repo_root)
    read = [(b.id, b.kind, b.origin) for b in boards if b.kind != "link"]
    assert read == [("neurostars", "feed", "board")]
    links = [b for b in boards if b.kind == "link"]
    assert {b.name for b in links} == LINKED
    for b in links:
        assert b.url.startswith("https://") and b.reason and b.origin == "board"
        assert not any(word in b.url for word in ("linkedin", "indeed"))


@pytest.mark.parametrize("text, words", [
    (entry(origin="direct"), "org"),
    (entry(origin="direct", org="Lab", region="XX"), "region"),
    (entry(origin="board", region="UK"), "region"),
    (entry(origin="board", org="Lab"), "org"),
    (entry(origin="maybe"), "origin"),
    (entry(kind="rss"), "kind"),
    (entry(kind="hn", url=""), "kind"),  # no adapter, and Hacker News is a link
    (entry(kind="link", url="", reason="r"), "url"),
    (entry(kind="link", url="ftp://example.org/", reason="r"), "url"),
    (entry(kind="link", url="https://example.org/"), "reason"),
    (entry(kind="link", url="https://example.org/", reason=" "), "reason"),
    (entry(kind="link", url="https://example.org/", reason="r", origin="direct", org="Lab"), "origin"),
    (entry(reason="a feed is read"), "reason"),
    (entry(kind="feed", url="ftp://example.org/f"), "url"),
    (entry(kind="feed", url=""), "url"),
    (entry(id="Not Hyphen"), "id"),
    (entry(id="under_score"), "id"),
    (entry(colour="red"), "colour"),
    (entry(name=""), "name"),
    ("- just a string\n", "mapping"),
    ("not: a list\n", "list"),
    (entry(id="same") + entry(id="same"), "same"),
])
def test_an_invalid_entry_raises_naming_the_file_and_the_entry(tmp_path, text, words):
    with pytest.raises(ConfigError) as err:
        load_boards(write_boards(tmp_path, text))
    assert "boards.yaml" in str(err.value) and words in str(err.value)


def test_board_slug_is_its_id():
    b = Board(id="x-y", name="X", kind="link", url="https://example.org/", origin="board", org="", region=None,
              why="", verified="", verified_result="")
    assert b.slug == "x-y"


# ------------------------------------------------------------------ the label

def test_a_board_item_with_no_place_and_no_employer_is_unknown(rules, make_item):
    item = make_item(org="", location_raw="", origin="board", source_name="NeuroStars",
                     source_id="feed:neurostars")
    out = classify_item(item, None, rules)  # no employer, no prior: nothing is borrowed
    assert (out.region, out.eligible_regions) == ("UNKNOWN", ())
    assert out.org == "" and out.source_name == "NeuroStars" and out.origin == "board"


def test_prior_is_used_without_an_employer_and_ignored_with_one(rules, make_item):
    item = make_item(location_raw="")
    assert classify_item(item, None, rules, prior="UK").region == "UK"
    assert classify_item(item, None, rules).region == "UNKNOWN"
    us = Employer(name="A", type="company", system="greenhouse", slug="a",
                  careers_url="https://example.org", region="US")
    assert classify_item(item, us, rules, prior="UK").region == "US"


# ------------------------------------------------------------------ excerpts

TELLING = ("We study sleep with EEG.\nVisa sponsorship is available for this position.\n"
           "We sponsor H-1B visas.\nSalary: $41,600 per year")


def test_a_board_without_excerpts_gives_a_count_and_no_words(rules, make_item):
    item = make_item(org="", location_raw="", origin="board", source_id="feed:b", description_text=TELLING)
    out = classify_item(item, None, rules, excerpts=False)
    assert (out.visa_quotes, out.pay_quote, out.visa_more) == ((), "", 2)
    assert out.visa_mentions == ("H-1B",)  # a label, not the post's words
    quoted = classify_item(item, None, rules)  # an employer's own posting: unchanged
    assert len(quoted.visa_quotes) == 2 and quoted.pay_quote == "$41,600 per year" and quoted.visa_more == 0


def test_the_count_leaves_out_the_noise_rank_and_korean_postings(rules, make_item):
    noise = make_item(description_text="Our executive sponsors support remote work.", location_raw="")
    assert classify_item(noise, None, rules).visa_quotes  # rank 4: quoted when a slot is free
    assert classify_item(noise, None, rules, excerpts=False).visa_more == 0  # but never counted
    kr = make_item(description_text=TELLING, location_raw="Seoul, South Korea")
    out = classify_item(kr, None, rules, excerpts=False)
    assert (out.region, out.visa_quotes, out.visa_more) == ("KR", (), 0)


def test_excerpts_is_false_unless_a_board_says_true(tmp_path):
    (plain,) = load_boards(write_boards(tmp_path, entry()))
    assert plain.excerpts is False
    (allowed,) = load_boards(write_boards(tmp_path, entry(excerpts=True)))
    assert allowed.excerpts is True
    with pytest.raises(ConfigError, match="boards.yaml.*excerpts"):
        load_boards(write_boards(tmp_path, entry(excerpts="yes")))


def test_neurostars_posts_are_not_quoted(repo_root):
    (neurostars,) = [b for b in load_boards(repo_root) if b.id == "neurostars"]
    assert neurostars.excerpts is False


# ------------------------------------------------------------------ export

def health(source_id, status="ok", reason=""):
    return SourceHealth(source_id, status, 0, datetime(2026, 11, 30, tzinfo=timezone.utc), reason)


def test_board_rows_carry_the_health_and_the_count():
    boards = load_boards_from(GOOD)
    items = [{"source_id": "feed:neurostars"}, {"source_id": "feed:neurostars"}, {"source_id": "greenhouse:x"}]
    rows = board_rows(boards, {"feed:neurostars": health("feed:neurostars", "failed", "HTTP 503")}, items)
    assert rows[0] == {"id": "neurostars", "name": "NeuroStars", "kind": "feed", "origin": "board",
                       "status": "failed", "count": 2, "reason": "HTTP 503"}
    assert [r["id"] for r in rows] == ["neurostars", "lab-feed"]  # a link board is not read, so has no row
    assert rows[1]["status"] == "unknown" and rows[1]["count"] == 0  # no health entry: never "ok"
    assert board_rows([], {}, items) == []


def test_board_links_carry_name_address_and_reason_only():
    boards = load_boards_from(GOOD)
    assert board_links(boards) == [{
        "name": 'Hacker News "Who is hiring?"', "url": "https://news.ycombinator.com/",
        "reason": "its terms forbid automated reading",
    }]
    assert board_links([]) == []


def test_export_lists_the_boards_it_does_not_read(board_root, systems, now, tmp_path):
    from morning_board.config import load_employers, load_fields
    from morning_board.export import export_site
    from morning_board.pipeline import run_daily

    boards = load_boards(write_boards(board_root, GOOD))
    systems = {"greenhouse": systems["greenhouse"]}  # no feed adapter: the feeds fail, nothing is asked
    report = run_daily(board_root, now, http=None, systems=systems)
    fields = load_fields(board_root)
    export_site(report, load_employers(board_root, fields), fields, tmp_path, systems=systems, boards=boards)
    meta = json.loads((tmp_path / "meta.json").read_text(encoding="utf-8"))
    assert [b["id"] for b in meta["boards"]] == ["neurostars", "lab-feed"]
    assert meta["board_links"] == board_links(boards) and len(meta["board_links"]) == 1
    assert validate_export(tmp_path) == []


def test_export_carries_source_name_and_an_empty_boards_list(board_root, systems, now, tmp_path):
    from test_export import exported, read

    exported(board_root, systems, now, tmp_path)
    jobs, meta = read(tmp_path, "jobs.json"), read(tmp_path, "meta.json")
    assert all(i["source_name"] == "" for i in jobs["items"])
    assert meta["boards"] == []
    assert validate_export(tmp_path) == []


def test_export_keeps_a_board_name_and_an_empty_employer(board_root, systems, now, tmp_path, make_item):
    from morning_board.config import load_employers, load_fields
    from morning_board.export import export_site
    from morning_board.pipeline import run_daily

    report = run_daily(board_root, now, http=None, previous=None, systems=systems)
    board_item = make_item(id="feed:neurostars:1", org="", origin="board", source_name="NeuroStars",
                           source_id="feed:neurostars", location_raw="", title="Product Designer")
    report.items.append(board_item)
    report.matches[board_item.id] = report.matches["fake:good:1"]
    report.first_seen[board_item.id] = "2026-11-27"
    fields = load_fields(board_root)
    export_site(report, load_employers(board_root, fields), fields, tmp_path, systems=systems)
    jobs = json.loads((tmp_path / "jobs.json").read_text(encoding="utf-8"))
    item = {i["id"]: i for i in jobs["items"]}[board_item.id]
    assert (item["org"], item["source_name"], item["origin"]) == ("", "NeuroStars", "board")
    assert validate_export(tmp_path) == []


# ------------------------------------------------------------------ validation

def write_pair(root, items, meta_extra=None):
    meta = {"schema": 1, "generated_at": "2026-11-27T06:00:00+00:00",
            "fields": [{"slug": "design", "name": "Design"}], "regions": ["KR"]}
    meta.update(meta_extra or {})
    jobs = {"schema": 1, "generated_at": "2026-11-27T06:00:00+00:00", "items": items}
    (root / "jobs.json").write_text(json.dumps(jobs), encoding="utf-8")
    (root / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    return root


def test_a_board_from_before_this_change_still_validates(tmp_path):
    old = previous_item("x:y:1", "x:y")  # no source_name; meta has no boards and no board_links
    assert "source_name" not in old
    assert validate_export(write_pair(tmp_path, [old])) == []


def test_present_board_links_are_type_checked(tmp_path):
    item = previous_item("x:y:1", "x:y")
    good = {"name": "HigherEdJobs", "url": "https://www.higheredjobs.com/", "reason": "terms not read"}
    assert validate_export(write_pair(tmp_path, [item], {"board_links": [good]})) == []
    assert validate_export(write_pair(tmp_path, [item], {"board_links": []})) == []
    for broken in ("nope", [3], [{**good, "url": "javascript:alert(1)"}], [{**good, "name": ""}],
                   [{**good, "reason": None}], [{k: v for k, v in good.items() if k != "url"}]):
        problems = validate_export(write_pair(tmp_path, [item], {"board_links": broken}))
        assert any("board_links" in p for p in problems), broken


def test_an_empty_employer_is_valid_but_the_key_must_exist(tmp_path):
    ok = previous_item("feed:b:1", "feed:b", org="", origin="board", source_name="B")
    assert validate_export(write_pair(tmp_path, [ok])) == []
    gone = previous_item("feed:b:2", "feed:b")
    del gone["org"]
    assert any("missing 'org'" in p for p in validate_export(write_pair(tmp_path, [gone])))
    bad = previous_item("feed:b:3", "feed:b", org=5)
    assert any("org" in p for p in validate_export(write_pair(tmp_path, [bad])))


def test_present_source_name_and_boards_are_type_checked(tmp_path):
    item = previous_item("x:y:1", "x:y")
    assert any("source_name" in p for p in validate_export(write_pair(tmp_path, [{**item, "source_name": 3}])))
    row = {"id": "b", "name": "B", "kind": "feed", "origin": "board", "status": "ok", "count": 1, "reason": ""}
    assert validate_export(write_pair(tmp_path, [item], {"boards": [row]})) == []
    assert validate_export(write_pair(tmp_path, [item], {"boards": []})) == []
    missing_id = {k: v for k, v in row.items() if k != "id"}
    for broken in ("nope", [3], [{**row, "count": "1"}], [{**row, "name": None}], [missing_id]):
        problems = validate_export(write_pair(tmp_path, [item], {"boards": broken}))
        assert any("boards" in p for p in problems)
