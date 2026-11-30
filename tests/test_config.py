import json
import shutil

import pytest
import yaml

from morning_board.config import load_employers, load_fields
from morning_board.models import ConfigError

GOOD = """name: Sixth
include: [alpha]
exclude: []
require_any: [[beta]]
weight: {job: 3, opp: 2, news: 1}
sources: all
"""


def test_five_seed_fields_load(seed_root):
    assert [f.slug for f in load_fields(seed_root)] == [
        "academic-neuroscience",
        "health-product-planning",
        "medical-ai",
        "neurotech",
        "ux-design",
    ]


def test_seed_fields_have_expected_shape(seed_root):
    for f in load_fields(seed_root):
        assert f.weight == {"job": 3, "opp": 2, "news": 1}
        assert f.sources == "all"
        assert f.include and f.exclude and f.require_any


def test_adding_a_field_needs_no_code(seed_root, tmp_path):
    shutil.copytree(seed_root / "fields", tmp_path / "fields")
    before = len(load_fields(tmp_path))
    (tmp_path / "fields" / "sixth.yaml").write_text(GOOD, encoding="utf-8")
    assert len(load_fields(tmp_path)) == before + 1


def test_live_field_files_are_well_formed(repo_root, make_item):
    """The live fields/ folder is the user's to change, and this is the only
    test that reads it. It checks only that whatever is there loads and runs,
    with any employers a field carries; it names no field and pins no content."""
    from datetime import datetime, timezone

    from morning_board.matching import _compile, score_item

    sample = make_item(title="Research Technician, Sleep Laboratory", description_text="EEG and design")
    now = datetime(2026, 11, 27, tzinfo=timezone.utc)
    fields = load_fields(repo_root)  # a ConfigError here names the file
    for field in fields:
        every = [*field.include, *field.exclude, *(p for group in field.require_any for p in group)]
        for pattern in every:
            _compile(pattern)  # a bad "re:" pattern raises ConfigError here, not in the morning run
        score_item(sample, field, now)  # and the whole matcher runs on it
    load_employers(repo_root, fields)  # an employer carried by a field is well-formed too


# Words no real field could match, so the proof does not depend on what the
# live fields hold.
PROBE = """name: Sixth
include: [qzxwv]
exclude: []
require_any: [[vwxzq]]
weight: {job: 3, opp: 2, news: 1}
sources: all
"""


def test_the_fields_can_change_without_breaking_the_board(seed_root, repo_root, tmp_path, make_item):
    """Add, delete and reword a field on a copy of the frozen fields: everything still works."""
    from datetime import datetime, timezone

    from morning_board.classify import classify_item, load_rules
    from morning_board.export import export_site
    from morning_board.matching import match_all
    from morning_board.pipeline import RunReport
    from morning_board.validate import validate_export

    root = tmp_path / "root"
    shutil.copytree(seed_root / "fields", root / "fields")
    shutil.copytree(repo_root / "config", root / "config")
    live = load_fields(root)
    assert len(live) >= 2, "the proof needs one field to delete and one to reword"
    deleted, reworded = live[0], live[1]

    # An employer that names the field about to vanish, and one that never existed.
    with (root / "config" / "employers.yaml").open("a", encoding="utf-8") as out:
        out.write(
            "\n- name: Proof Lab\n  type: company\n  system: link_only\n  slug: proof-lab\n"
            "  careers_url: https://example.org/proof\n  region: US\n"
            f"  fields: [{deleted.slug}, never-existed]\n"
        )

    (root / "fields" / "sixth.yaml").write_text(PROBE, encoding="utf-8")  # add
    (root / "fields" / f"{deleted.slug}.yaml").unlink()  # delete
    path = root / "fields" / f"{reworded.slug}.yaml"  # reword: new include list, nothing else in the way
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data.update(include=["zqproofword"], exclude=[], require_any=[])
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")

    fields = load_fields(root)
    employers = load_employers(root, fields)  # the dangling slugs are harmless here
    assert {f.slug for f in fields} == ({f.slug for f in live} - {deleted.slug}) | {"sixth"}
    proof = next(e for e in employers if e.slug == "proof-lab")
    assert proof.fields == (deleted.slug, "never-existed")

    now = datetime(2026, 11, 27, tzinfo=timezone.utc)
    rules = load_rules(root)
    old_word = next((p for p in reworded.include if not p.startswith("re:")), "unmatched words")
    titles = ["Qzxwv Vwxzq", "Zqproofword Specialist", old_word]
    items = [
        classify_item(make_item(id=f"test:x:{n}", title=t, source_id="test:x"), None, rules)
        for n, t in enumerate(titles)
    ]
    matches = match_all(items, fields, now)
    by_title = {i.title: {m.field for m in matches.get(i.id, [])} for i in items}
    assert by_title["Qzxwv Vwxzq"] == {"sixth"}
    assert by_title["Zqproofword Specialist"] == {reworded.slug}
    assert reworded.slug not in by_title[old_word]
    assert all(deleted.slug not in found for found in by_title.values())

    report = RunReport(now, items, matches, [], {i.id: "2026-11-27" for i in items}, frozenset(), ())
    out = tmp_path / "public"
    export_site(report, employers, fields, out, systems={})  # no adapters, so no network
    assert validate_export(out) == []
    exported = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    assert [f["slug"] for f in exported["fields"]] == [f.slug for f in fields]


@pytest.mark.parametrize(
    "text",
    [
        GOOD.replace("{job: 3, opp: 2, news: 1}", "heavy"),
        GOOD.replace("{job: 3, opp: 2, news: 1}", "{job: 3}"),
        GOOD + "colour: red\n",
        GOOD.replace("name: Sixth\n", ""),
        GOOD.replace("include: [alpha]", "include: alpha"),
        GOOD.replace("include: [alpha]", "include: ['re:(unclosed']"),
        GOOD.replace("require_any: [[beta]]", "require_any: [['re:[a-']]"),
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
    assert load_employers(repo_root, [])  # the directory loads and is not empty (fields: the well-formed test)
