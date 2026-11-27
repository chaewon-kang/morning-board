import shutil

import pytest

from morning_board.config import load_employers, load_fields
from morning_board.models import ConfigError

GOOD = """name: Sixth
include: [alpha]
exclude: []
require_any: [[beta]]
weight: {job: 3, opp: 2, news: 1}
sources: all
"""


def test_five_seed_fields_load(repo_root):
    assert [f.slug for f in load_fields(repo_root)] == [
        "academic-neuroscience",
        "health-product-planning",
        "medical-ai",
        "neurotech",
        "ux-design",
    ]


def test_seed_fields_have_expected_shape(repo_root):
    for f in load_fields(repo_root):
        assert f.weight == {"job": 3, "opp": 2, "news": 1}
        assert f.sources == "all"
        assert f.include and f.exclude and f.require_any


def test_adding_a_field_needs_no_code(repo_root, tmp_path):
    shutil.copytree(repo_root / "fields", tmp_path / "fields")
    (tmp_path / "fields" / "sixth.yaml").write_text(GOOD, encoding="utf-8")
    assert len(load_fields(tmp_path)) == 6


@pytest.mark.parametrize(
    "text",
    [
        GOOD.replace("{job: 3, opp: 2, news: 1}", "heavy"),
        GOOD.replace("{job: 3, opp: 2, news: 1}", "{job: 3}"),
        GOOD + "colour: red\n",
        GOOD.replace("name: Sixth\n", ""),
        GOOD.replace("include: [alpha]", "include: alpha"),
    ],
)
def test_bad_field_file_names_itself(tmp_path, text):
    (tmp_path / "fields").mkdir()
    (tmp_path / "fields" / "broken.yaml").write_text(text, encoding="utf-8")
    with pytest.raises(ConfigError, match="broken.yaml"):
        load_fields(tmp_path)


CARRIED = GOOD + """employers:
  - name: Carried Lab
    type: university
    system: greenhouse
    slug: carried
    careers_url: https://example.org/careers
    region: US
"""


def test_field_can_carry_its_own_employer(tmp_path):
    (tmp_path / "fields").mkdir()
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "employers.yaml").write_text("[]\n", encoding="utf-8")
    (tmp_path / "fields" / "carrier.yaml").write_text(CARRIED, encoding="utf-8")
    employers = load_employers(tmp_path, load_fields(tmp_path))
    assert [e.slug for e in employers] == ["carried"]
    assert employers[0].h1b_lottery_exempt is False


def test_duplicate_employer_kept_once(tmp_path):
    (tmp_path / "fields").mkdir()
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "employers.yaml").write_text(
        "- {name: A, type: company, system: greenhouse, slug: carried, careers_url: u, region: US}\n",
        encoding="utf-8",
    )
    (tmp_path / "fields" / "carrier.yaml").write_text(CARRIED, encoding="utf-8")
    assert len(load_employers(tmp_path, load_fields(tmp_path))) == 1


def test_bad_employer_entry_names_file(tmp_path):
    (tmp_path / "fields").mkdir()
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "employers.yaml").write_text("- {name: A, bogus: 1}\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="employers.yaml"):
        load_employers(tmp_path, [])


def test_repo_employers_file_loads(repo_root):
    assert load_employers(repo_root, load_fields(repo_root))  # the seeded directory loads and is not empty
