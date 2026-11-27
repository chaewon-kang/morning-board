import json

from conftest import previous_item
from morning_board.pipeline import load_previous, run_daily


def status_of(report, source_id):
    return {h.source_id: h.status for h in report.health}[source_id]


def run(board_root, systems, now, previous=None):
    return run_daily(board_root, now, http=None, previous=previous, systems=systems)


def test_one_failure_does_not_sink_the_run(board_root, systems, now):
    report = run(board_root, systems, now)
    statuses = {h.source_id: h.status for h in report.health}
    assert statuses == {"fake:good": "ok", "fake:bad": "failed", "fake:quiet": "empty"}
    assert len(report.items) == 2
    assert report.carried == ()


def test_link_only_and_adapterless_employers_are_never_fetched(board_root, systems, now):
    report = run(board_root, systems, now)
    assert not any("pending" in h.source_id for h in report.health)


def test_fresh_items_are_classified_and_matched(board_root, systems, now):
    report = run(board_root, systems, now)
    assert all(i.region == "KR" for i in report.items)
    assert set(report.matches) == {"fake:good:1", "fake:good:2"}


def test_failed_source_keeps_yesterday_marked_stale(board_root, systems, now, make_previous):
    old = previous_item("fake:bad:1", "fake:bad")
    report = run(board_root, systems, now, make_previous(old))
    assert report.stale_ids == {"fake:bad:1"}
    assert status_of(report, "fake:bad") == "stale"
    assert report.carried == (dict(old, stale=True),)
    assert "fake:bad:1" not in {i.id for i in report.items}


def test_empty_source_drops_yesterday(board_root, systems, now, make_previous):
    old = previous_item("fake:quiet:1", "fake:quiet")
    report = run(board_root, systems, now, make_previous(old))
    assert status_of(report, "fake:quiet") == "empty"
    assert report.stale_ids == frozenset()
    assert report.carried == ()


def test_first_seen_survives(board_root, systems, now, make_previous):
    old = previous_item("fake:good:1", "fake:good", first_seen="2026-11-20")
    report = run(board_root, systems, now, make_previous(old))
    assert report.first_seen["fake:good:1"] == "2026-11-20"
    assert report.first_seen["fake:good:2"] == "2026-11-27"


def test_only_limits_the_run(board_root, systems, now):
    report = run_daily(board_root, now, http=None, systems=systems, only="fake:good")
    assert [h.source_id for h in report.health] == ["fake:good"]


def test_classification_failure_fails_only_that_employer(board_root, systems, now, make_previous, monkeypatch):
    import morning_board.pipeline as pipeline

    real = pipeline.classify_item

    def flaky(item, employer, rules):
        if employer.slug == "good":
            raise KeyError("boom")
        return real(item, employer, rules)

    monkeypatch.setattr(pipeline, "classify_item", flaky)
    old = previous_item("fake:good:9", "fake:good")
    report = run(board_root, systems, now, make_previous(old))
    assert status_of(report, "fake:good") == "stale"
    reason = {h.source_id: h.reason for h in report.health}["fake:good"]
    assert reason == "unexpected KeyError in classification"
    assert report.stale_ids == {"fake:good:9"} and report.items == []
    assert status_of(report, "fake:quiet") == "empty"


def test_classification_failure_without_yesterday_is_failed(board_root, systems, now, monkeypatch):
    import morning_board.pipeline as pipeline

    monkeypatch.setattr(pipeline, "classify_item", lambda *a: 1 / 0)
    report = run(board_root, systems, now)
    assert status_of(report, "fake:good") == "failed"


def test_carried_items_drop_matches_to_fields_that_no_longer_exist(board_root, systems, now, make_previous):
    both = previous_item("fake:bad:1", "fake:bad", matches=[
        {"field": "gone", "score": 9.0, "why": ["x"]},
        {"field": "design", "score": 1.5, "why": ["designer"]},
    ])
    orphan = previous_item("fake:bad:2", "fake:bad", matches=[{"field": "gone", "score": 9.0, "why": []}])
    report = run(board_root, systems, now, make_previous(both, orphan))
    assert report.stale_ids == {"fake:bad:1"}
    assert [m["field"] for m in report.carried[0]["matches"]] == ["design"]
    assert status_of(report, "fake:bad") == "stale"


def test_only_orphaned_yesterday_leaves_the_employer_failed(board_root, systems, now, make_previous):
    orphan = previous_item("fake:bad:2", "fake:bad", matches=[{"field": "gone", "score": 9.0, "why": []}])
    report = run(board_root, systems, now, make_previous(orphan))
    assert status_of(report, "fake:bad") == "failed" and report.carried == ()


def write_pair(directory, jobs, meta):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "jobs.json").write_text(jobs, encoding="utf-8")
    (directory / "meta.json").write_text(meta, encoding="utf-8")


def test_load_previous_reads_a_valid_pair(tmp_path, make_previous):
    prev = make_previous(previous_item("a:b:1", "a:b"))
    write_pair(tmp_path, json.dumps(prev["jobs"]), json.dumps(prev["meta"]))
    assert load_previous(tmp_path) == prev


def test_load_previous_never_raises(tmp_path, make_previous):
    good = make_previous(previous_item("a:b:1", "a:b"))
    jobs, meta = json.dumps(good["jobs"]), json.dumps(good["meta"])
    assert load_previous(tmp_path / "missing") is None
    cases = {
        "garbage": ("{nope", meta),
        "no-meta": (jobs, "[1]"),
        "wrong-schema": (json.dumps({**good["jobs"], "schema": 2}), meta),
        "items-not-a-list": (json.dumps({"schema": 1, "items": {}}), meta),
        "item-not-a-dict": (json.dumps({"schema": 1, "items": [3]}), meta),
        "item-without-id": (json.dumps({"schema": 1, "items": [{"source_id": "x"}]}), meta),
    }
    for name, (j, m) in cases.items():
        write_pair(tmp_path / name, j, m)
        assert load_previous(tmp_path / name) is None, name
    only_jobs = tmp_path / "only-jobs"
    only_jobs.mkdir()
    (only_jobs / "jobs.json").write_text(jobs, encoding="utf-8")
    assert load_previous(only_jobs) is None
    binary = tmp_path / "binary"
    write_pair(binary, "x", "y")
    (binary / "jobs.json").write_bytes(b"\xff\xfe\x00")
    assert load_previous(binary) is None
