"""One posting with a broken character never stops the board.

An unpaired surrogate (half of an emoji, cut) used to make the export raise
UnicodeEncodeError, so the daily run published nothing. The inputs are the
whole-project review's (step 2).
"""

import json

import pytest

from morning_board.config import load_employers, load_fields
from morning_board.export import _dump, export_site
from morning_board.pipeline import run_daily
from morning_board.text import clean, html_to_text
from morning_board.validate import validate_export
from sources.base import as_text

FIELD = """\
name: Engineering
include: [engineer, product]
exclude: []
require_any: []
weight: {job: 1, opp: 1, news: 1}
sources: all
"""

# The bodies as they arrive: JSON escapes for half of an emoji.
ASHBY_TITLE = (rb'{"jobs": [{"id": "1", "title": "Engineer \ud83d", "jobUrl": "https://e.org/1", '
               rb'"location": "Boston, MA", "descriptionPlain": "Body"}]}')
ASHBY_VISA = (rb'{"jobs": [{"id": "1", "title": "Engineer", "jobUrl": "https://e.org/1", '
              rb'"location": "Boston, MA", "descriptionPlain": "We sponsor visas \ud83d for this role."}]}')
GREENHOUSE_TITLE = (rb'{"jobs": [{"id": 1, "title": "Product \udc00 Engineer", '
                    rb'"absolute_url": "https://e.org/1", "location": {"name": "Boston, MA"}, '
                    rb'"content": "&lt;p&gt;Body&lt;/p&gt;"}]}')


class OneAnswer:
    """Stands in for the polite client: every request gets the same body."""

    def __init__(self, body: bytes):
        self.body = body

    def get(self, url):
        return self.body


def board_with(tmp_path, repo_root, system):
    root = tmp_path / "root"
    (root / "config").mkdir(parents=True)
    (root / "fields").mkdir()
    for name in ("regions.yaml", "visa.yaml"):
        (root / "config" / name).write_bytes((repo_root / "config" / name).read_bytes())
    (root / "fields" / "engineering.yaml").write_text(FIELD, encoding="utf-8")
    (root / "config" / "employers.yaml").write_text(
        f"- {{name: Example, type: company, system: {system}, slug: example, "
        "careers_url: 'https://example.org/jobs', region: US}\n", encoding="utf-8")
    (root / "config" / "boards.yaml").write_text("[]\n", encoding="utf-8")
    return root


@pytest.mark.parametrize("system, body", [
    ("ashby", ASHBY_TITLE),
    ("ashby", ASHBY_VISA),
    ("greenhouse", GREENHOUSE_TITLE),
])
def test_a_broken_character_is_exported_as_valid_utf8(tmp_path, repo_root, now, system, body):
    from sources import SYSTEMS

    root = board_with(tmp_path, repo_root, system)
    report = run_daily(root, now, OneAnswer(body), systems=SYSTEMS)
    assert [h.status for h in report.health] == ["ok"]
    fields = load_fields(root)
    out = tmp_path / "public"
    export_site(report, load_employers(root, fields), fields, out, systems=SYSTEMS)
    for name in ("jobs.json", "meta.json"):
        (out / name).read_bytes().decode("utf-8")  # strict: valid UTF-8 or it raises
    assert validate_export(out) == []
    (item,) = json.loads((out / "jobs.json").read_text(encoding="utf-8"))["items"]
    assert "Engineer" in item["title"]
    if body is ASHBY_VISA:
        (quote,) = item["visa_quotes"]
        assert quote.startswith("We sponsor visas") and quote.endswith("for this role.")


def test_clean_replaces_a_lone_surrogate_and_keeps_a_pair_whole():
    assert clean("Engineer \ud83d") == "Engineer �"
    assert clean("\udc00 x") == "� x"
    assert clean("smile 😀") == "smile \U0001F600"  # a pair written as two halves is one emoji
    assert clean("plain 한국어 text") == "plain 한국어 text"


def test_text_enters_clean_through_the_shared_helpers():
    assert as_text("a\ud83d") == "a�"
    assert html_to_text("<p>a\ud83d</p>") == "a�"


def test_the_json_writer_cannot_fail_on_a_lone_surrogate(tmp_path):
    path = tmp_path / "x.json"
    _dump(path, {"title": "Engineer \ud83d"})
    assert json.loads(path.read_bytes().decode("utf-8")) == {"title": "Engineer �"}
