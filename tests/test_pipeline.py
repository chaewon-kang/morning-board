import json

from conftest import Clock, HostAdapter, MixedLinks, previous_item, with_employers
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
    assert report.carried == (dict(old, stale=True, stale_since="2026-11-27"),)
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


# ------------------------------------------- a slow or failing host, a run budget

def reasons(report):
    return {h.source_id: (h.status, h.reason) for h in report.health}


def test_breaker_trips_after_three_host_failures(board_root, make_item, now):
    with_employers(board_root, "down-1", "broken-2", "busy-3", "down-4", "good-5")
    adapter = HostAdapter(make_item)
    report = run_daily(board_root, now, http=None, systems={"greenhouse": adapter})
    assert adapter.requested == ["down-1", "broken-2", "busy-3"]
    assert reasons(report)["fake:down-4"] == ("failed", "host unavailable")
    assert reasons(report)["fake:good-5"] == ("failed", "host unavailable")


def test_a_success_resets_the_breaker(board_root, make_item, now):
    with_employers(board_root, "down-1", "down-2", "good-3", "down-4", "down-5")
    adapter = HostAdapter(make_item)
    run_daily(board_root, now, http=None, systems={"greenhouse": adapter})
    assert adapter.requested == ["down-1", "down-2", "good-3", "down-4", "down-5"]


def test_a_404_is_not_a_host_failure(board_root, make_item, now):
    with_employers(board_root, "gone-1", "gone-2", "gone-3", "gone-4")
    adapter = HostAdapter(make_item)
    run_daily(board_root, now, http=None, systems={"greenhouse": adapter})
    assert adapter.requested == ["gone-1", "gone-2", "gone-3", "gone-4"]


def test_the_breaker_is_per_system(board_root, make_item, now):
    with_employers(board_root, "down-1", "down-2", "down-3", "down-4", ("good-5", "lever"))
    adapter = HostAdapter(make_item)
    run_daily(board_root, now, http=None, systems={"greenhouse": adapter, "lever": adapter})
    assert adapter.requested == ["down-1", "down-2", "down-3", "good-5"]


def test_an_employer_skipped_by_the_breaker_keeps_yesterday(board_root, make_item, now, make_previous):
    with_employers(board_root, "down-1", "down-2", "down-3", "down-4")
    old = previous_item("fake:down-4:1", "fake:down-4")
    report = run_daily(board_root, now, http=None, previous=make_previous(old),
                       systems={"greenhouse": HostAdapter(make_item)})
    assert reasons(report)["fake:down-4"] == ("stale", "host unavailable")
    assert report.stale_ids == {"fake:down-4:1"}


def test_the_run_budget_stops_requests_and_keeps_yesterday(board_root, make_item, now, make_previous):
    with_employers(board_root, "good-1", "good-2", "good-3", "good-4")
    clock = Clock()
    adapter = HostAdapter(make_item, clock=clock, cost=100.0)
    old = previous_item("fake:good-4:1", "fake:good-4")
    report = run_daily(board_root, now, http=None, previous=make_previous(old),
                       systems={"greenhouse": adapter}, budget_seconds=250, clock=clock)
    assert adapter.requested == ["good-1", "good-2", "good-3"]
    assert reasons(report)["fake:good-4"] == ("stale", "run budget used up")
    assert report.stale_ids == {"fake:good-4:1"}


def test_a_healthy_run_is_untouched_by_breaker_and_budget(board_root, make_item, now):
    with_employers(board_root, "good-1", "good-2", "good-3", "good-4")
    clock = Clock()
    adapter = HostAdapter(make_item, clock=clock, cost=10.0)
    report = run_daily(board_root, now, http=None, systems={"greenhouse": adapter}, clock=clock)
    assert adapter.requested == ["good-1", "good-2", "good-3", "good-4"]
    assert {s for s, _ in reasons(report).values()} == {"ok"}


# --------------------------------------------------------------- bad links

def test_a_posting_with_a_bad_link_is_dropped_and_counted(board_root, make_item, now):
    with_employers(board_root, "good-1")
    report = run_daily(board_root, now, http=None, systems={"greenhouse": MixedLinks(make_item)})
    assert [i.id for i in report.items] == ["fake:good-1:1"]
    assert report.dropped_bad_link == 3


# ------------------------------------------------------ stale postings age out

def test_a_carried_item_records_when_it_went_stale(board_root, systems, now, make_previous):
    report = run(board_root, systems, now, make_previous(previous_item("fake:bad:1", "fake:bad")))
    (item,) = report.carried
    assert item["stale"] is True and item["stale_since"] == "2026-11-27"


def test_stale_since_is_kept_on_later_days(board_root, systems, now, make_previous):
    old = previous_item("fake:bad:1", "fake:bad", stale=True, stale_since="2026-11-22")
    (item,) = run(board_root, systems, now, make_previous(old)).carried
    assert item["stale_since"] == "2026-11-22"


def test_a_carried_item_older_than_seven_days_is_dropped(board_root, systems, now, make_previous):
    week = previous_item("fake:bad:1", "fake:bad", stale=True, stale_since="2026-11-20")
    older = previous_item("fake:bad:2", "fake:bad", stale=True, stale_since="2026-11-19")
    report = run(board_root, systems, now, make_previous(week, older))
    assert report.stale_ids == {"fake:bad:1"}


def test_only_expired_items_leave_the_employer_failed(board_root, systems, now, make_previous):
    older = previous_item("fake:bad:2", "fake:bad", stale=True, stale_since="2026-11-01")
    report = run(board_root, systems, now, make_previous(older))
    assert status_of(report, "fake:bad") == "failed" and report.carried == ()


def test_a_dated_carried_item_decays_like_a_fresh_one(board_root, systems, now, make_previous):
    # The previous board is three days old: dated scores fall by 2 ** (-3 / 14).
    dated = previous_item("fake:bad:1", "fake:bad", posted_at="2026-11-01T00:00:00+00:00")
    undated = previous_item("fake:bad:2", "fake:bad")
    prev = make_previous(dated, undated)
    prev["jobs"]["generated_at"] = "2026-11-24T06:00:00+00:00"
    report = run(board_root, systems, now, prev)
    scores = {c["id"]: c["matches"][0]["score"] for c in report.carried}
    assert scores == {"fake:bad:1": round(1.5 * 2 ** (-3 / 14), 3), "fake:bad:2": 1.5}


def test_a_match_from_an_older_board_counts_as_a_title_hit(board_root, systems, now, make_previous):
    # Boards exported before title_hit existed must not lose their cards.
    old = previous_item("fake:bad:1", "fake:bad", matches=[{"field": "design", "score": 1.5, "why": []}])
    kept = previous_item("fake:bad:2", "fake:bad", matches=[
        {"field": "design", "score": 1.5, "why": [], "title_hit": False}])
    report = run(board_root, systems, now, make_previous(old, kept))
    hits = {c["id"]: c["matches"][0]["title_hit"] for c in report.carried}
    assert hits == {"fake:bad:1": True, "fake:bad:2": False}


# ------------------------------------------------------------------ boards

BOARD_YAML = (
    "- {{id: {id}, name: Test Board, kind: {kind}, url: 'https://board.example.org/{id}.rss', "
    "origin: board, why: test}}\n"
)


def with_boards(board_root, *entries):
    """entries: id, or (id, kind)."""
    text = ""
    for entry in entries:
        board_id, kind = entry if isinstance(entry, tuple) else (entry, "feed")
        text += BOARD_YAML.format(id=board_id, kind=kind)
    (board_root / "config" / "boards.yaml").write_text(text or "[]\n", encoding="utf-8")


class FeedFake:
    """Stands in for sources.feed: behaviour by the first word of the board id."""

    SYSTEM = "feed"
    KIND = "job"
    METHOD = "rss"

    def __init__(self, make_item):
        self.make_item = make_item
        self.requested = []

    def fetch(self, board, http):
        from morning_board.http import HttpError

        self.requested.append(board.id)
        if board.id.startswith("down"):
            raise HttpError(board.url, None, "transport error ConnectTimeout")
        if board.id.startswith("html"):
            from sources.base import SourceParseError

            raise SourceParseError("feed answer is not RSS or Atom")
        return [self.make_item(id=f"feed:{board.id}:1", title="Product Designer", org="", origin="board",
                               source_name=board.name, location_raw="", url=f"https://board.example.org/{board.id}/1",
                               source_id=f"feed:{board.id}", description_text="Secret body.")]


def board_run(board_root, make_item, now, previous=None, **kw):
    adapter = FeedFake(make_item)
    systems = {"greenhouse": HostAdapter(make_item), "feed": adapter}
    return adapter, run_daily(board_root, now, http=None, previous=previous, systems=systems, **kw)


def test_a_healthy_board_item_appears_with_its_source_name_and_no_employer(board_root, make_item, now):
    with_employers(board_root)
    with_boards(board_root, "good-board")
    _, report = board_run(board_root, make_item, now)
    assert reasons(report) == {"feed:good-board": ("ok", "")}
    item = report.items[0]
    assert (item.origin, item.source_name, item.org, item.region) == ("board", "Test Board", "", "UNKNOWN")
    assert item.id in report.matches


def test_boards_are_fetched_after_the_employers(board_root, make_item, now):
    with_employers(board_root, "good-1")
    with_boards(board_root, "good-board")
    _, report = board_run(board_root, make_item, now)
    assert [h.source_id for h in report.health] == ["fake:good-1", "feed:good-board"]


def test_a_failing_board_keeps_yesterday_marked_stale(board_root, make_item, now, make_previous):
    with_employers(board_root)
    with_boards(board_root, "down-board")
    old = previous_item("feed:down-board:1", "feed:down-board", origin="board", org="", source_name="Test Board")
    _, report = board_run(board_root, make_item, now, make_previous(old))
    assert reasons(report)["feed:down-board"][0] == "stale"
    assert report.stale_ids == {"feed:down-board:1"}
    assert report.carried[0]["stale"] is True and report.carried[0]["source_name"] == "Test Board"


def test_a_carried_board_item_loses_its_quotes_unless_the_board_allows_excerpts(
        board_root, make_item, now, make_previous, tmp_path):
    from morning_board.config import load_boards, load_employers, load_fields
    from morning_board.export import export_site

    quote, pay = "We are glad to sponsor TN and O-1 petitions for this post.", "€2,750 monthly"
    old = previous_item("feed:down-board:1", "feed:down-board", origin="board", org="", source_name="Test Board",
                        visa_quotes=[quote], visa_more=1, pay_quote=pay)
    with_employers(board_root)
    for excerpts, expected in ((False, ([], "", 2)), (True, ([quote], pay, 1))):
        entry = BOARD_YAML.format(id="down-board", kind="feed")
        entry = entry.replace("why: test}", f"why: test, excerpts: {str(excerpts).lower()}}}")
        (board_root / "config" / "boards.yaml").write_text(entry, encoding="utf-8")
        adapter, report = board_run(board_root, make_item, now, make_previous(old))
        assert adapter.requested == ["down-board"] and reasons(report)["feed:down-board"][0] == "stale"
        (carried,) = report.carried
        assert (carried["visa_quotes"], carried["pay_quote"], carried["visa_more"]) == expected
        out = tmp_path / f"out-{excerpts}"
        fields = load_fields(board_root)
        export_site(report, load_employers(board_root, fields), fields, out, systems={}, boards=load_boards(board_root))
        text = (out / "jobs.json").read_text(encoding="utf-8")
        assert (quote in text, pay in text) == (excerpts, excerpts)


def test_a_board_that_answered_with_a_non_feed_is_failed_not_empty(board_root, make_item, now):
    with_employers(board_root)
    with_boards(board_root, "html-board")
    _, report = board_run(board_root, make_item, now)
    assert reasons(report)["feed:html-board"] == ("failed", "feed answer is not RSS or Atom")
    assert report.items == []


def test_a_board_with_no_adapter_is_failed_never_skipped(board_root, make_item, now, make_previous):
    with_employers(board_root)
    with_boards(board_root, "good-board")
    systems = {"greenhouse": HostAdapter(make_item)}  # no feed adapter registered
    report = run_daily(board_root, now, http=None, systems=systems)
    assert reasons(report) == {"feed:good-board": ("failed", "no adapter for kind feed")}
    old = previous_item("feed:good-board:1", "feed:good-board")
    report = run_daily(board_root, now, http=None, previous=make_previous(old), systems=systems)
    assert reasons(report)["feed:good-board"] == ("stale", "no adapter for kind feed")


class NeverAsk:
    """An adapter and a client that fail the test if anything is asked of them."""

    SYSTEM, KIND, METHOD = "link", "job", "none"

    def fetch(self, board, http):
        raise AssertionError(f"a link board was fetched: {board.id}")

    def get(self, url):
        raise AssertionError(f"a request was made: {url}")


def test_a_link_board_is_never_fetched_and_has_no_health_row(board_root, make_item, now):
    with_employers(board_root)
    (board_root / "config" / "boards.yaml").write_text(
        "- {id: hn-hiring, name: Hacker News, kind: link, url: 'https://news.ycombinator.com/', origin: board, "
        "reason: its terms forbid automated reading}\n", encoding="utf-8")
    systems = {"greenhouse": HostAdapter(make_item), "feed": NeverAsk(), "link": NeverAsk()}
    report = run_daily(board_root, now, http=NeverAsk(), systems=systems)
    assert report.health == [] and report.items == []


def test_the_breaker_counts_boards_per_kind(board_root, make_item, now):
    with_employers(board_root, "down-1", "down-2", "down-3")
    with_boards(board_root, "down-a", "down-b", "down-c", "down-d", "good-e")
    adapter, report = board_run(board_root, make_item, now)
    assert adapter.requested == ["down-a", "down-b", "down-c"]  # employers' failures do not count against feeds
    assert reasons(report)["feed:down-d"] == ("failed", "host unavailable")
    assert reasons(report)["feed:good-e"] == ("failed", "host unavailable")


def test_the_run_budget_covers_boards(board_root, make_item, now, make_previous):
    with_employers(board_root, "good-1", "good-2")
    with_boards(board_root, "good-board")
    clock = Clock()
    adapter = HostAdapter(make_item, clock=clock, cost=100.0)
    feed_adapter = FeedFake(make_item)
    old = previous_item("feed:good-board:1", "feed:good-board", origin="board", org="")
    report = run_daily(board_root, now, http=None, previous=make_previous(old),
                       systems={"greenhouse": adapter, "feed": feed_adapter},
                       budget_seconds=150, clock=clock)
    assert feed_adapter.requested == []
    assert reasons(report)["feed:good-board"] == ("stale", "run budget used up")


def test_a_board_item_with_a_bad_link_is_dropped(board_root, make_item, now):
    with_employers(board_root)
    with_boards(board_root, "good-board")

    class Bad(FeedFake):
        def fetch(self, board, http):
            good = super().fetch(board, http)[0]
            return [good, self.make_item(id="feed:x:2", url="javascript:alert(1)", source_id="feed:good-board")]

    report = run_daily(board_root, now, http=None, systems={"greenhouse": HostAdapter(make_item), "feed": Bad(make_item)})
    assert [i.id for i in report.items] == ["feed:good-board:1"] and report.dropped_bad_link == 1


def test_a_board_run_can_be_limited_with_only(board_root, make_item, now):
    with_employers(board_root, "good-1")
    with_boards(board_root, "good-board")
    _, report = board_run(board_root, make_item, now, only="feed:good-board")
    assert [h.source_id for h in report.health] == ["feed:good-board"]
