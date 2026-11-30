import os
import sys
import time
import types
from datetime import datetime, timezone

import httpx
import pytest

from morning_board.http import USER_AGENT, HttpError, PoliteHttp, redact
from morning_board.models import Employer


class Bench:
    """A fake clock whose sleep moves time forward, plus a request log."""

    def __init__(self, handler, tmp_path, **kwargs):
        self.now = 1000.0
        self.sleeps: list[float] = []
        self.requests: list[httpx.Request] = []
        self.handler = handler
        self.cache_dir = tmp_path / "cache"

        def serve(request):
            self.requests.append(request)
            return self.handler(request, len(self.requests))

        self.http = PoliteHttp(
            self.cache_dir,
            user_agent=kwargs.pop("user_agent", USER_AGENT),
            transport=httpx.MockTransport(serve),
            clock=lambda: self.now,
            sleep=self._sleep,
            **kwargs,
        )

    def _sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


def ok(_request, _n):
    return httpx.Response(200, content=b"ok")


def test_second_get_inside_ttl_uses_cache(tmp_path):
    b = Bench(ok, tmp_path)
    assert b.http.get("https://a.test/x") == b"ok"
    assert b.http.get("https://a.test/x") == b"ok"
    assert len(b.requests) == 1
    assert b.sleeps == []


def test_expired_cache_entry_is_fetched_again(tmp_path):
    b = Bench(ok, tmp_path, ttl_seconds=100)
    b.http.get("https://a.test/x")
    old = time.time() - 1000
    for p in b.cache_dir.iterdir():
        os.utime(p, (old, old))
    b.http.get("https://a.test/x")
    assert len(b.requests) == 2


def test_cache_dir_is_created_and_failures_are_not_cached(tmp_path):
    b = Bench(lambda r, n: httpx.Response(404), tmp_path)
    with pytest.raises(HttpError):
        b.http.get("https://a.test/x")
    assert b.cache_dir.is_dir()
    assert list(b.cache_dir.iterdir()) == []


def test_failed_cache_write_still_returns_the_body_and_the_next_call_fetches_again(tmp_path, monkeypatch):
    def refuse(src, dst):
        raise OSError("disk full")

    b = Bench(ok, tmp_path)
    monkeypatch.setattr("morning_board.http.os.replace", refuse)
    assert b.http.get("https://a.test/x") == b"ok"
    assert b.http.get("https://a.test/x") == b"ok"
    assert len(b.requests) == 2
    assert list(b.cache_dir.iterdir()) == []


def test_cache_filename_has_no_query(tmp_path):
    b = Bench(ok, tmp_path)
    b.http.get("https://a.test/x?access-key=SECRET")
    names = [p.name for p in b.cache_dir.iterdir()]
    assert len(names) == 1
    assert "SECRET" not in "".join(names)
    assert not any(n.endswith(".tmp") for n in names)


def test_403_is_not_retried(tmp_path):
    b = Bench(lambda r, n: httpx.Response(403), tmp_path)
    with pytest.raises(HttpError) as ei:
        b.http.get("https://a.test/x")
    assert len(b.requests) == 1 and ei.value.status == 403


@pytest.mark.parametrize("status", [401, 404, 410, 418])
def test_other_4xx_are_not_retried(tmp_path, status):
    b = Bench(lambda r, n: httpx.Response(status), tmp_path)
    with pytest.raises(HttpError) as ei:
        b.http.get("https://a.test/x")
    assert len(b.requests) == 1 and ei.value.status == status


def test_500_then_success(tmp_path):
    def handler(r, n):
        return httpx.Response(500) if n < 3 else httpx.Response(200, content=b"ok")

    b = Bench(handler, tmp_path)
    assert b.http.get("https://a.test/x") == b"ok"
    assert len(b.requests) == 3


def test_three_500s_raise(tmp_path):
    b = Bench(lambda r, n: httpx.Response(500), tmp_path)
    with pytest.raises(HttpError) as ei:
        b.http.get("https://a.test/x")
    assert ei.value.status == 500
    assert len(b.requests) == 3


def test_retries_wait_at_least_min_interval(tmp_path):
    b = Bench(lambda r, n: httpx.Response(503), tmp_path, min_interval=2.0)
    with pytest.raises(HttpError):
        b.http.get("https://a.test/x")
    assert len(b.sleeps) == 2 and min(b.sleeps) >= 2.0


def test_transport_error_is_retried(tmp_path):
    def handler(r, n):
        if n < 3:
            raise httpx.ConnectTimeout("slow")
        return httpx.Response(200, content=b"ok")

    b = Bench(handler, tmp_path)
    assert b.http.get("https://a.test/x") == b"ok"
    assert len(b.requests) == 3


def test_persistent_transport_error_raises_http_error_without_status(tmp_path):
    def handler(r, n):
        raise httpx.ConnectError("no route")

    b = Bench(handler, tmp_path)
    with pytest.raises(HttpError) as ei:
        b.http.get("https://a.test/x")
    assert ei.value.status is None
    assert len(b.requests) == 3


def test_429_honors_retry_after(tmp_path):
    def handler(r, n):
        if n == 1:
            return httpx.Response(429, headers={"Retry-After": "3"})
        return httpx.Response(200, content=b"ok")

    b = Bench(handler, tmp_path)
    assert b.http.get("https://a.test/x") == b"ok"
    assert max(b.sleeps) >= 3


def test_429_asking_for_more_than_a_minute_raises_without_sleeping(tmp_path):
    b = Bench(lambda r, n: httpx.Response(429, headers={"Retry-After": "61"}), tmp_path)
    with pytest.raises(HttpError) as ei:
        b.http.get("https://a.test/x")
    assert ei.value.status == 429
    assert b.sleeps == [] and len(b.requests) == 1


def test_first_request_to_a_host_does_not_wait(tmp_path):
    b = Bench(ok, tmp_path)
    b.http.get("https://a.test/x")
    assert b.sleeps == []


def test_same_host_requests_wait(tmp_path):
    b = Bench(ok, tmp_path, min_interval=2.0)
    b.http.get("https://a.test/1")
    b.http.get("https://a.test/2")
    assert b.sleeps[0] >= 2.0


def test_wait_is_only_the_remainder_of_the_interval(tmp_path):
    b = Bench(ok, tmp_path, min_interval=2.0)
    b.http.get("https://a.test/1")
    b.now += 1.5
    b.http.get("https://a.test/2")
    assert b.sleeps == [pytest.approx(0.5)]


def test_different_hosts_do_not_wait_for_each_other(tmp_path):
    b = Bench(ok, tmp_path, min_interval=2.0)
    b.http.get("https://a.test/1")
    b.http.get("https://b.test/1")
    assert b.sleeps == []


def test_cache_hit_does_not_wait(tmp_path):
    b = Bench(ok, tmp_path, min_interval=2.0)
    b.http.get("https://a.test/1")
    b.http.get("https://a.test/1")
    assert b.sleeps == []


def test_user_agent_is_sent(tmp_path):
    b = Bench(ok, tmp_path)
    b.http.get("https://a.test/x")
    assert b.requests[0].headers["user-agent"].startswith("morning-board/")
    assert b.requests[0].method == "GET"


def test_user_agent_carries_no_identity():
    assert USER_AGENT == "morning-board/0.1 (personal job board; polite)"


@pytest.mark.parametrize("url", ["ftp://a.test/x", "file:///etc/passwd", "javascript:1", "a.test/x", ""])
def test_only_http_and_https_are_fetched(tmp_path, url):
    b = Bench(ok, tmp_path)
    with pytest.raises(HttpError):
        b.http.get(url)
    assert b.requests == []


def test_redirects_are_followed(tmp_path):
    def handler(r, n):
        if r.url.path == "/old":
            return httpx.Response(302, headers={"Location": "https://a.test/new"})
        return httpx.Response(200, content=b"moved")

    b = Bench(handler, tmp_path)
    assert b.http.get("https://a.test/old") == b"moved"


def test_redirect_loop_stops_at_five(tmp_path):
    def handler(r, n):
        return httpx.Response(302, headers={"Location": f"https://a.test/{n}"})

    b = Bench(handler, tmp_path)
    with pytest.raises(HttpError):
        b.http.get("https://a.test/0")
    assert len(b.requests) <= 6


def test_redact_hides_keys():
    out = redact("https://x.test/?access-key=SECRET&q=ai")
    assert "SECRET" not in out and "q=ai" in out


@pytest.mark.parametrize("key", ["token", "API_TOKEN", "client-secret", "Key", "apikey"])
def test_redact_matches_key_names_loosely(key):
    assert "SECRET" not in redact(f"https://x.test/p?{key}=SECRET")


def test_redact_leaves_plain_urls_alone():
    url = "https://x.test/v1/boards/acme/jobs?content=true#top"
    assert redact(url) == url


def test_redact_hides_credentials_in_the_authority():
    assert "hunter2" not in redact("https://" + ":".join(["user", "hunter2"]) + "@x.test/p")


def test_errors_do_not_leak_secrets(tmp_path):
    url = "https://a.test/x?access-key=SECRET"
    for handler in (
        lambda r, n: httpx.Response(403),
        lambda r, n: httpx.Response(500),
        lambda r, n: httpx.Response(429, headers={"Retry-After": "999"}),
    ):
        b = Bench(handler, tmp_path)
        with pytest.raises(HttpError) as ei:
            b.http.get(url)
        assert "SECRET" not in str(ei.value) and "SECRET" not in ei.value.reason

    def boom(r, n):
        raise httpx.ConnectError(f"cannot reach {r.url}")

    b = Bench(boom, tmp_path)
    with pytest.raises(HttpError) as ei:
        b.http.get(url)
    assert "SECRET" not in str(ei.value) and "SECRET" not in ei.value.reason

    with pytest.raises(HttpError) as ei:
        Bench(ok, tmp_path).http.get("ftp://a.test/x?token=SECRET")
    assert "SECRET" not in str(ei.value) and "SECRET" not in ei.value.reason


# ---- source protocol: check() ------------------------------------------------

NOW = datetime(2026, 11, 27, 9, 0, tzinfo=timezone.utc)


def make_employer(**overrides):
    values = dict(
        name="Acme", type="company", system="greenhouse", slug="acme",
        careers_url="https://example.org/careers", region="US",
    )
    values.update(overrides)
    return Employer(**values)


def fake_module(fetch):
    return types.SimpleNamespace(SYSTEM="greenhouse", fetch=fetch)


def test_check_reports_ok_with_count(make_item):
    from sources.base import check

    items, health = check(fake_module(lambda e, h: [make_item(), make_item(id="x")]), make_employer(), None, NOW)
    assert len(items) == 2
    assert (health.status, health.count) == ("ok", 2)
    assert health.source_id == "greenhouse:acme" and health.checked_at == NOW


def test_check_reports_empty():
    from sources.base import check

    items, health = check(fake_module(lambda e, h: []), make_employer(), None, NOW)
    assert items == [] and health.status == "empty" and health.count == 0


def test_check_reports_failed_with_reason():
    from sources.base import check

    def fetch(e, h):
        raise HttpError("https://a.test/x?access-key=SECRET", 403, "forbidden")

    items, health = check(fake_module(fetch), make_employer(), None, NOW)
    assert items == []
    assert health.status == "failed" and health.count == 0
    assert health.reason and "SECRET" not in health.reason


def test_check_reports_parse_error_as_failed():
    from sources.base import SourceParseError, check

    def fetch(e, h):
        raise SourceParseError("not json")

    _, health = check(fake_module(fetch), make_employer(), None, NOW)
    assert health.status == "failed" and "not json" in health.reason


def test_check_hides_secrets_in_parse_error_text():
    from sources.base import SourceParseError, check

    def fetch(e, h):
        raise SourceParseError("bad body from https://a.test/x?token=SECRET")

    _, health = check(fake_module(fetch), make_employer(), None, NOW)
    assert "SECRET" not in health.reason


def test_check_survives_an_unexpected_exception():
    from sources.base import check

    def fetch(e, h):
        raise KeyError("boom SECRET")

    items, health = check(fake_module(fetch), make_employer(), None, NOW)
    assert items == []
    assert (health.status, health.count, health.reason) == ("failed", 0, "unexpected KeyError")


# ---- source registry ----------------------------------------------------------


@pytest.fixture
def scratch_sources(tmp_path, monkeypatch):
    import importlib

    import sources

    monkeypatch.setattr(sources, "__path__", [*sources.__path__, str(tmp_path)])
    importlib.invalidate_caches()
    yield tmp_path
    for name in list(sys.modules):
        if name.startswith("sources.scratch"):
            del sys.modules[name]


def test_registry_keys_match_each_modules_system_and_hold_the_three_ats():
    from sources import SYSTEMS

    assert all(key == module.SYSTEM for key, module in SYSTEMS.items())
    assert {"greenhouse", "lever", "ashby"} <= set(SYSTEMS)


def test_loader_keys_found_modules_by_system_and_skips_missing(scratch_sources):
    from sources import load_systems

    (scratch_sources / "scratch_ok.py").write_text('SYSTEM = "scratchsys"\n')
    systems = load_systems(["scratch_ok", "scratch_absent"])
    assert list(systems) == ["scratchsys"]
    assert systems["scratchsys"].SYSTEM == "scratchsys"


def test_loader_propagates_a_broken_adapter(scratch_sources):
    from sources import load_systems

    (scratch_sources / "scratch_dep.py").write_text("import a_dependency_that_is_not_installed_xyz\n")
    with pytest.raises(ModuleNotFoundError) as ei:
        load_systems(["scratch_dep"])
    assert ei.value.name == "a_dependency_that_is_not_installed_xyz"


def test_loader_propagates_a_syntax_error(scratch_sources):
    from sources import load_systems

    (scratch_sources / "scratch_bad.py").write_text("def (:\n")
    with pytest.raises(SyntaxError):
        load_systems(["scratch_bad"])
