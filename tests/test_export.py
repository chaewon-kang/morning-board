import json
import os
from dataclasses import replace

import fetch
from conftest import FakeAdapter, MixedLinks, previous_item, with_employers
from morning_board.config import load_employers, load_fields
from morning_board.export import export_site
from morning_board.pipeline import run_daily
from morning_board.validate import validate_export


def exported(board_root, systems, now, out_dir, previous=None):
    report = run_daily(board_root, now, http=None, previous=previous, systems=systems)
    fields = load_fields(board_root)
    export_site(report, load_employers(board_root, fields), fields, out_dir, systems=systems)
    return report


def read(out_dir, name):
    return json.loads((out_dir / name).read_text(encoding="utf-8"))


def only_bad_employer(board_root):
    (board_root / "config" / "employers.yaml").write_text(
        "- {name: B, type: company, system: greenhouse, slug: bad, "
        "careers_url: 'https://example.org/b', region: US}\n",
        encoding="utf-8",
    )


def test_export_is_deterministic(board_root, systems, now, tmp_path, make_previous):
    prev = make_previous(previous_item("fake:bad:1", "fake:bad"))
    exported(board_root, systems, now, tmp_path / "a", prev)
    exported(board_root, systems, now, tmp_path / "b", prev)
    for name in ("jobs.json", "meta.json"):
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()
    raw = (tmp_path / "a" / "jobs.json").read_bytes()
    assert raw.endswith(b"}\n") and b"\r" not in raw


def test_description_never_exported(board_root, systems, now, tmp_path):
    exported(board_root, systems, now, tmp_path)
    for name in ("jobs.json", "meta.json"):
        text = (tmp_path / name).read_text(encoding="utf-8")
        assert "description_text" not in text and "Secret description" not in text


def test_jobs_file_shape(board_root, systems, now, tmp_path, make_previous):
    prev = make_previous(previous_item("fake:bad:1", "fake:bad"))
    exported(board_root, systems, now, tmp_path, prev)
    jobs = read(tmp_path, "jobs.json")
    assert jobs["schema"] == 1 and jobs["generated_at"] == now.isoformat()
    ids = [i["id"] for i in jobs["items"]]
    assert ids == sorted(ids) == ["fake:bad:1", "fake:good:1", "fake:good:2"]
    by_id = {i["id"]: i for i in jobs["items"]}
    assert by_id["fake:bad:1"]["stale"] is True
    fresh = by_id["fake:good:1"]
    assert fresh["stale"] is False and fresh["first_seen"] == "2026-11-27"
    assert fresh["posted_at"] == "2026-11-01T00:00:00+00:00"
    match = fresh["matches"][0]
    assert match["field"] == "design" and match["score"] == round(match["score"], 3)
    assert match["title_hit"] is True  # "Product Designer 1" has the keyword in its title
    assert validate_export(tmp_path) == []


def test_a_description_only_match_is_exported_as_such(board_root, systems, now, tmp_path):
    path = board_root / "fields" / "design.yaml"
    path.write_text(path.read_text().replace("designer", "secret"), encoding="utf-8")
    exported(board_root, systems, now, tmp_path)
    hits = {m["title_hit"] for i in read(tmp_path, "jobs.json")["items"] for m in i["matches"]}
    assert hits == {False}  # "secret" is only in the description
    assert validate_export(tmp_path) == []


def test_items_without_a_match_are_not_exported(board_root, systems, now, tmp_path):
    path = board_root / "fields" / "design.yaml"
    path.write_text(path.read_text().replace("designer", "zoologist"), encoding="utf-8")
    exported(board_root, systems, now, tmp_path)
    assert read(tmp_path, "jobs.json")["items"] == []


def test_meta_file_shape(board_root, systems, now, tmp_path, make_previous):
    prev = make_previous(previous_item("fake:bad:1", "fake:bad"))
    exported(board_root, systems, now, tmp_path, prev)
    meta = read(tmp_path, "meta.json")
    assert meta["schema"] == 1 and meta["regions"] == ["KR", "US", "CA", "UK", "GLOBAL"]
    assert meta["fields"] == [{"slug": "design", "name": "Design"}]
    assert meta["counts"] == {"fetched": 2, "matched": 3, "dropped_bad_link": 0}
    employers = {e["name"]: e for e in meta["employers"]}
    assert {n: e["status"] for n, e in employers.items()} == {
        "Example Good Lab": "ok",
        "Example Bad Lab": "stale",
        "Example Quiet Lab": "empty",
        "Example Pending Lab": "link-only",
    }
    pending = employers["Example Pending Lab"]
    assert pending["count"] == 0 and pending["reason"] == "ok: test pending"
    assert employers["Example Good Lab"]["count"] == 2
    sources = {s["id"]: s for s in meta["sources"]}
    assert sources["greenhouse"]["status"] == "partial"
    assert (sources["greenhouse"]["ok"], sources["greenhouse"]["failed"]) == (2, 1)
    assert sources["greenhouse"]["count"] == 3
    assert sources["saramin"]["status"] == "disabled" and sources["saramin"]["reason"] == "no key"


def test_source_status_failed_when_every_employer_failed(board_root, systems, now, tmp_path):
    only_bad_employer(board_root)
    exported(board_root, systems, now, tmp_path)
    sources = {s["id"]: s for s in read(tmp_path, "meta.json")["sources"]}
    assert sources["greenhouse"]["status"] == "failed"


def test_source_status_empty_when_every_employer_listed_nothing(board_root, systems, now, tmp_path):
    (board_root / "config" / "employers.yaml").write_text(
        "- {name: Q, type: company, system: greenhouse, slug: quiet, "
        "careers_url: 'https://example.org/q', region: US}\n",
        encoding="utf-8",
    )
    exported(board_root, systems, now, tmp_path)
    sources = {s["id"]: s for s in read(tmp_path, "meta.json")["sources"]}
    assert sources["greenhouse"]["status"] == "empty"


# ------------------------------------------------------------ validation

def write_export(directory, items=None, jobs_extra=None):
    directory.mkdir(parents=True, exist_ok=True)
    jobs = {
        "schema": 1,
        "generated_at": "2026-11-27T06:00:00+00:00",
        "items": [previous_item("x:y:1", "x:y")] if items is None else items,
    }
    jobs.update(jobs_extra or {})
    meta = {
        "schema": 1,
        "generated_at": "2026-11-27T06:00:00+00:00",
        "fields": [{"slug": "design", "name": "Design"}],
        "regions": ["KR", "US", "CA", "UK", "GLOBAL"],
    }
    (directory / "jobs.json").write_text(json.dumps(jobs), encoding="utf-8")
    (directory / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    return directory


def test_validate_accepts_a_good_export(tmp_path):
    assert validate_export(write_export(tmp_path)) == []


def test_validate_rejects_empty_board(tmp_path):
    assert "no items" in validate_export(write_export(tmp_path, items=[]))[0]


def problems_for(tmp_path, name, items):
    return " | ".join(validate_export(write_export(tmp_path / name, items=items)))


def test_validate_rejects_unsafe_url(tmp_path):
    bad = previous_item("x:y:1", "x:y", url="javascript:alert(1)")
    assert "url must start with http" in problems_for(tmp_path, "url", [bad])


def test_validate_rejects_other_problems(tmp_path):
    good = previous_item("x:y:1", "x:y")
    cases = {
        "dup": ([good, dict(good)], "duplicate id"),
        "missing-key": ([{k: v for k, v in good.items() if k != "first_seen"}], "missing 'first_seen'"),
        "description": (
            [dict(good, matches=[dict(good["matches"][0], description_text="x")])],
            "contains description_text",
        ),
        "unknown-field": ([dict(good, matches=[{"field": "nope", "score": 1, "why": []}])], "not in meta.fields"),
        "no-title-hit": ([dict(good, matches=[{"field": "design", "score": 1, "why": []}])], "title_hit"),
        "odd-title-hit": ([dict(good, matches=[{"field": "design", "score": 1, "why": [], "title_hit": "yes"}])],
                          "title_hit"),
        "bad-region": ([dict(good, region="MARS")], "unknown region"),
        "bad-eligible": ([dict(good, eligible_regions=["US", "MARS"])], "unknown eligible_regions"),
        "not-a-dict": (["text"], "not an object"),
    }
    for name, (items, text) in cases.items():
        assert text in problems_for(tmp_path, name, items), name


def test_validate_never_raises_on_odd_types(tmp_path):
    good = previous_item("x:y:1", "x:y")
    cases = {
        "id-number": ([dict(good, id=7)], "id must be a string"),
        "id-list": ([dict(good, id=["a"])], "id must be a string"),
        "field-number": ([dict(good, matches=[{"field": 3}])], "not in meta.fields"),
        "field-list": ([dict(good, matches=[{"field": ["design"]}])], "not in meta.fields"),
        "match-text": ([dict(good, matches=["design"])], "not in meta.fields"),
        "matches-dict": ([dict(good, matches={})], "matches must be a list"),
        "eligible-text": ([dict(good, eligible_regions="US")], "unknown eligible_regions"),
        "eligible-nested": ([dict(good, eligible_regions=[["US"]])], "unknown eligible_regions"),
        "region-list": ([dict(good, region=["US"])], "unknown region"),
        "url-number": ([dict(good, url=5)], "url must start with http"),
        "items-number": (5, "no items"),
    }
    for name, (items, text) in cases.items():
        assert text in problems_for(tmp_path, name, items), name


def test_validate_never_raises_on_odd_files(tmp_path):
    d = write_export(tmp_path / "odd")
    (d / "meta.json").write_text(json.dumps({"schema": 1, "fields": [3, {"slug": []}]}), encoding="utf-8")
    assert "not in meta.fields" in " ".join(validate_export(d))
    (d / "jobs.json").write_text("[" * 100000, encoding="utf-8")
    assert validate_export(d)
    (d / "jobs.json").write_bytes(b"\xff\xfe")
    assert validate_export(d)


def test_validate_checks_stale_since(tmp_path):
    fresh = previous_item("x:y:1", "x:y")
    stale = previous_item("x:y:2", "x:y", stale=True, stale_since="2026-11-25")
    assert validate_export(write_export(tmp_path / "ok", items=[fresh, stale])) == []
    cases = {
        "missing": ([dict(stale, stale_since=None)], "stale_since"),
        "absent": ([{k: v for k, v in stale.items() if k != "stale_since"}], "stale_since"),
        "not-a-date": ([dict(stale, stale_since="last week")], "stale_since"),
        "on-a-fresh-item": ([dict(fresh, stale_since="2026-11-25")], "stale_since"),
    }
    for name, (items, text) in cases.items():
        assert text in problems_for(tmp_path, name, items), name


def test_validate_accepts_every_known_region_code(tmp_path):
    items = [
        previous_item(f"x:y:{n}", "x:y", region=r)
        for n, r in enumerate(("KR", "US", "CA", "UK", "GLOBAL", "OTHER", "UNKNOWN"))
    ]
    assert validate_export(write_export(tmp_path, items=items)) == []


def test_validate_rejects_missing_unparseable_and_wrong_schema(tmp_path):
    assert "jobs.json: cannot read" in " ".join(validate_export(tmp_path / "nothing"))
    d = write_export(tmp_path / "broken")
    (d / "meta.json").write_text("{", encoding="utf-8")
    assert "meta.json: cannot read" in " ".join(validate_export(d))
    wrong = validate_export(write_export(tmp_path / "schema", jobs_extra={"schema": 2}))
    assert wrong == ["jobs.json: schema must be 1"]


def test_page_sample_fixtures_match_the_real_schema(repo_root):
    assert validate_export(repo_root / "tests" / "js" / "fixtures" / "sample") == []


# --------------------------------------------------------- command line

def run_cli(board_root, systems, now, out, *extra):
    argv = ["--out", str(out), *extra]
    return fetch.main(argv, root=board_root, http=None, now=now, systems=systems)


def test_cli_writes_a_valid_export(board_root, systems, now, tmp_path, capsys):
    out = tmp_path / "site" / "data"
    assert run_cli(board_root, systems, now, out) == 0
    assert validate_export(out) == []
    assert [p.name for p in out.parent.iterdir()] == ["data"]
    printed = capsys.readouterr().out
    assert "fetched" in printed and "matched" in printed


def test_cli_keeps_old_export_when_invalid(board_root, systems, now, tmp_path, capsys):
    out = tmp_path / "data"
    write_export(out)
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    path = board_root / "fields" / "design.yaml"
    path.write_text(path.read_text().replace("designer", "zoologist"), encoding="utf-8")
    assert run_cli(board_root, systems, now, out, "--previous", str(tmp_path / "none")) == 1
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["data", "root"]
    assert "no items" in capsys.readouterr().err


def test_all_sources_failing_with_no_previous_is_invalid(board_root, systems, now, tmp_path):
    only_bad_employer(board_root)
    out = tmp_path / "data"
    assert run_cli(board_root, systems, now, out) == 1
    assert not out.exists()


def test_all_sources_failing_with_a_previous_export_is_an_all_stale_board(
    board_root, systems, now, tmp_path
):
    only_bad_employer(board_root)
    out = tmp_path / "data"
    write_export(out, items=[previous_item("fake:bad:1", "fake:bad")])
    assert run_cli(board_root, systems, now, out) == 0
    assert [i["stale"] for i in read(out, "jobs.json")["items"]] == [True]
    assert read(out, "meta.json")["sources"][0]["status"] == "failed"


def test_one_bad_link_does_not_block_the_board(board_root, make_item, now, tmp_path, capsys):
    with_employers(board_root, "good-1")
    out = tmp_path / "data"
    assert fetch.main(["--out", str(out)], root=board_root, http=None, now=now,
                      systems={"greenhouse": MixedLinks(make_item)}) == 0
    assert validate_export(out) == []
    assert [i["id"] for i in read(out, "jobs.json")["items"]] == ["fake:good-1:1"]
    assert read(out, "meta.json")["counts"]["dropped_bad_link"] == 3
    assert "dropped for a bad link: 3" in capsys.readouterr().out


def test_a_carried_item_is_exported_with_its_stale_date(board_root, systems, now, tmp_path, make_previous):
    exported(board_root, systems, now, tmp_path, make_previous(previous_item("fake:bad:1", "fake:bad")))
    by_id = {i["id"]: i for i in read(tmp_path, "jobs.json")["items"]}
    assert by_id["fake:bad:1"]["stale_since"] == "2026-11-27"
    assert "stale_since" not in by_id["fake:good:1"]
    assert validate_export(tmp_path) == []


# ------------------------------------------------------- quotes, not verdicts

class QuotingAdapter(FakeAdapter):
    """The fake adapter, with a posting that says something about visas and pay."""

    def fetch(self, employer, http):
        text = ("We sponsor H-1B visas for this role. We sponsor J-1 visas too. We sponsor O-1 visas.\n"
                "Salary: $90,000 - $100,000")
        return [replace(i, location_raw="Boston, MA", description_text=text) for i in super().fetch(employer, http)]


def test_an_item_carries_its_quotes_and_the_old_keys_for_old_readers(board_root, make_item, now, tmp_path):
    exported(board_root, {"greenhouse": QuotingAdapter(make_item)}, now, tmp_path)
    item = read(tmp_path, "jobs.json")["items"][0]
    assert item["visa_quotes"] == ["We sponsor H-1B visas for this role. …", "… We sponsor J-1 visas too. …"]
    assert item["visa_more"] == 1
    assert item["pay_quote"] == "$90,000 - $100,000"
    # A cached copy of the old page script still finds both keys; the new page ignores sponsorship.
    assert (item["sponsorship"], item["paid"]) == ("unknown", "unknown")
    assert validate_export(tmp_path) == []


def test_yesterday_s_verdicts_are_not_carried_forward(board_root, systems, now, tmp_path, make_previous):
    # A board published before 2026-11-30: verdicts, and neither quote key.
    old = previous_item("fake:bad:1", "fake:bad", sponsorship="no", paid="yes")
    unpaid = previous_item("fake:bad:2", "fake:bad", paid="no")
    exported(board_root, systems, now, tmp_path, make_previous(old, unpaid))
    by_id = {i["id"]: i for i in read(tmp_path, "jobs.json")["items"]}
    carried = by_id["fake:bad:1"]
    assert carried["stale"] is True
    assert (carried["sponsorship"], carried["paid"], carried["visa_quotes"], carried["visa_more"],
            carried["pay_quote"]) == ("unknown", "unknown", [], 0, "")
    # Yesterday's "no" was read from prose, and prose never hides a job (fix round 1).
    assert by_id["fake:bad:2"]["paid"] == "unknown"
    assert validate_export(tmp_path) == []


def test_validate_accepts_a_board_from_before_quotes(tmp_path):
    old = previous_item("x:y:1", "x:y", sponsorship="yes", paid="yes")
    assert not {"visa_quotes", "visa_more", "pay_quote"} & set(old)
    assert validate_export(write_export(tmp_path, items=[old])) == []


def test_validate_checks_quotes_when_they_are_there(tmp_path):
    good = previous_item("x:y:1", "x:y", visa_quotes=["We sponsor visas.", "… " + "x" * 240 + " …"], pay_quote="$1",
                         visa_more=2)
    assert validate_export(write_export(tmp_path / "ok", items=[good])) == []
    cases = {
        "not-a-list": ([dict(good, visa_quotes="We sponsor visas.")], "visa_quotes"),
        "not-text": ([dict(good, visa_quotes=[3])], "visa_quotes"),
        "too-long": ([dict(good, visa_quotes=["x" * 245])], "visa_quotes"),
        "pay-not-text": ([dict(good, pay_quote=None)], "pay_quote"),
        "pay-too-long": ([dict(good, pay_quote="x" * 245)], "pay_quote"),
        "more-negative": ([dict(good, visa_more=-1)], "visa_more"),
        "more-text": ([dict(good, visa_more="2")], "visa_more"),
        "more-bool": ([dict(good, visa_more=True)], "visa_more"),
    }
    for name, (items, text) in cases.items():
        assert text in problems_for(tmp_path, name, items), name


# ---------------------------------------------------------------- probe

def test_only_never_writes_and_leaves_out_untouched(board_root, systems, now, tmp_path, capsys):
    out = tmp_path / "data"
    write_export(out)
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    assert run_cli(board_root, systems, now, out, "--only", "fake:good") == 0
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["data", "root"]
    printed = capsys.readouterr().out
    assert "fake:good: ok" in printed and "items fetched: 2" in printed and "items matched: 2" in printed


def test_only_creates_nothing_when_out_is_missing(board_root, systems, now, tmp_path):
    out = tmp_path / "data"
    assert run_cli(board_root, systems, now, out, "--only", "fake:good") == 0
    assert not out.exists()


def test_only_exit_codes(board_root, systems, now, tmp_path, capsys):
    out = tmp_path / "data"
    assert run_cli(board_root, systems, now, out, "--only", "fake:good") == 0
    assert run_cli(board_root, systems, now, out, "--only", "fake:quiet") == 0
    assert "fake:quiet: empty" in capsys.readouterr().out
    assert run_cli(board_root, systems, now, out, "--only", "fake:bad") == 1
    assert "fake:bad: failed" in capsys.readouterr().out
    assert run_cli(board_root, systems, now, out, "--only", "greenhouse:nobody") == 1
    assert "no fetchable employer" in capsys.readouterr().err
    assert run_cli(board_root, systems, now, out, "--only", "lever:pending") == 1
    assert not out.exists()


def test_publish_replaces_jobs_before_meta(board_root, systems, now, tmp_path, monkeypatch):
    replaced = []
    real = os.replace
    monkeypatch.setattr(os, "replace", lambda src, dst: (replaced.append(os.path.basename(dst)), real(src, dst)))
    assert run_cli(board_root, systems, now, tmp_path / "data") == 0
    assert replaced == ["jobs.json", "meta.json"]


def test_hide_flags_use_full_posting_and_survive_a_failed_fetch(board_root, make_item, now, tmp_path, make_previous):
    class RestrictedAdapter(FakeAdapter):
        def fetch(self, employer, http):
            return [replace(item, title="Product Designer (US citizens only)",
                            description_text="Visa details. More visa information. We cannot provide visa sponsorship.")
                    for item in super().fetch(employer, http)]

    previous = previous_item("fake:bad:1", "fake:bad", citizenship_required=False, no_visa_sponsorship=True)
    exported(board_root, {"greenhouse": RestrictedAdapter(make_item)}, now, tmp_path, make_previous(previous))
    carried, *fresh = read(tmp_path, "jobs.json")["items"]
    assert carried["stale"] and not carried["citizenship_required"] and carried["no_visa_sponsorship"]
    assert len(fresh) == 2
    for item in fresh:
        assert item["citizenship_required"] and item["no_visa_sponsorship"]
        assert "description_text" not in item
    assert validate_export(tmp_path) == []
