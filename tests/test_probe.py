"""The probe reads a few addresses politely and writes down every answer, failures included."""
import json
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from probe import HEAD_CHARS, MAX_TARGETS, make_client, parse_target, read_targets, run_probe  # noqa: E402

from morning_board.http import USER_AGENT  # noqa: E402


def probe(tmp_path, targets, handler):
    seen = []

    def recording(request):
        seen.append(request)
        return handler(request)

    client = make_client(transport=httpx.MockTransport(recording))
    out = tmp_path / "out"
    index = run_probe(targets, out, client, sleep=lambda s: None)
    return index, out, seen


def read(out, name):
    return json.loads((out / name).read_text(encoding="utf-8"))


def text_reply(body="ok", ctype="text/plain"):
    return lambda request: httpx.Response(200, text=body, headers={"content-type": ctype})


def test_text_answer_is_recorded_with_its_head(tmp_path):
    body = "User-agent: *\nDisallow: /x\n"
    index, out, seen = probe(tmp_path, ["https://a.example/robots.txt"], text_reply(body, "text/plain; charset=utf-8"))
    rec = read(out, "01.json")
    assert rec["url"] == "https://a.example/robots.txt"
    assert rec["status"] == 200 and rec["error"] is None
    assert rec["content_type"].startswith("text/plain")
    assert rec["final_url"] == "https://a.example/robots.txt"
    assert rec["body_head"] == body
    assert rec["bytes"] == len(body)
    assert seen[0].headers["user-agent"] == USER_AGENT
    assert rec["truncated"] is False
    assert index == [{"n": 1, "url": rec["url"], "status": 200, "bytes": rec["bytes"], "truncated": False, "error": None}]
    assert read(out, "index.json") == index


def test_404_is_recorded_with_its_status(tmp_path):
    def handler(request):
        return httpx.Response(404, text="nope", headers={"content-type": "text/html"})

    _, out, seen = probe(tmp_path, ["https://a.example/missing"], handler)
    rec = read(out, "01.json")
    assert rec["status"] == 404 and rec["error"] is None
    assert len(seen) == 1  # one attempt, no retry


def test_500_is_not_retried(tmp_path):
    def handler(request):
        return httpx.Response(503, text="busy", headers={"content-type": "text/plain"})

    _, out, seen = probe(tmp_path, ["https://a.example/x"], handler)
    assert read(out, "01.json")["status"] == 503 and len(seen) == 1


def test_transport_error_is_recorded_and_the_others_go_on(tmp_path):
    def handler(request):
        if request.url.host == "down.example":
            raise httpx.ConnectError("boom")
        return httpx.Response(200, text="ok", headers={"content-type": "text/plain"})

    index, out, seen = probe(tmp_path, ["https://down.example/", "https://up.example/"], handler)
    bad = read(out, "01.json")
    assert bad["status"] is None and bad["error"] == "ConnectError"
    assert bad["bytes"] == 0 and bad["body_head"] == ""
    assert read(out, "02.json")["status"] == 200
    assert [row["status"] for row in index] == [None, 200]
    assert len(seen) == 2


def test_too_many_redirects_is_a_recorded_failure(tmp_path):
    def handler(request):
        return httpx.Response(302, headers={"location": "https://a.example/loop"})

    _, out, seen = probe(tmp_path, ["https://a.example/loop"], handler)
    rec = read(out, "01.json")
    assert rec["status"] is None and rec["error"] == "TooManyRedirects"
    assert len(seen) <= 6


def test_redirect_final_address_is_recorded(tmp_path):
    def handler(request):
        if request.url.path == "/old":
            return httpx.Response(301, headers={"location": "https://b.example/new"})
        return httpx.Response(200, text="<html>hi</html>", headers={"content-type": "text/html"})

    _, out, _ = probe(tmp_path, ["https://a.example/old"], handler)
    rec = read(out, "01.json")
    assert rec["final_url"] == "https://b.example/new" and rec["status"] == 200


def test_binary_answer_has_an_empty_head(tmp_path):
    def handler(request):
        return httpx.Response(200, content=b"\x89PNG\r\n\x1a\n\x00\x01", headers={"content-type": "image/png"})

    _, out, _ = probe(tmp_path, ["https://a.example/x.png"], handler)
    rec = read(out, "01.json")
    assert rec["body_head"] == "" and rec["bytes"] == 10 and rec["status"] == 200


@pytest.mark.parametrize("ctype", ["application/rss+xml", "application/xml", "application/json", "text/html"])
def test_xml_json_and_html_are_textual(tmp_path, ctype):
    def handler(request):
        return httpx.Response(200, content="<a>é</a>".encode(), headers={"content-type": ctype})

    _, out, _ = probe(tmp_path, ["https://a.example/f"], handler)
    assert read(out, "01.json")["body_head"] == "<a>é</a>"


def test_head_is_cut_at_120000_characters_by_default(tmp_path):
    _, out, _ = probe(tmp_path, ["https://a.example/big"], text_reply("x" * 150000))
    rec = read(out, "01.json")
    assert len(rec["body_head"]) == 120000 and rec["bytes"] == 150000


def test_a_line_can_ask_for_a_longer_head_up_to_a_million(tmp_path):
    targets = ["https://a.example/one | head=130000", "https://b.example/two | head=5000000", "https://c.example/three"]
    index, out, seen = probe(tmp_path, targets, text_reply("x" * 1_200_000))
    assert len(read(out, "01.json")["body_head"]) == 130000
    assert len(read(out, "02.json")["body_head"]) == 1_000_000
    assert len(read(out, "03.json")["body_head"]) == 120000
    assert index[0]["url"] == "https://a.example/one" and str(seen[0].url) == "https://a.example/one"


@pytest.mark.parametrize("suffix", [" | head=abc", " | head=", " | head=0", " | head=-5", " | head=1.5"])
def test_a_malformed_head_override_is_ignored(tmp_path, suffix):
    _, out, seen = probe(tmp_path, ["https://a.example/x" + suffix], text_reply("x" * 150000))
    assert len(read(out, "01.json")["body_head"]) == 120000
    assert str(seen[0].url) == "https://a.example/x"


def test_a_body_over_the_cap_is_cut_and_marked(tmp_path):
    client = make_client(transport=httpx.MockTransport(text_reply("y" * 100)))
    index = run_probe(["https://a.example/big"], tmp_path / "out", client, sleep=lambda s: None, max_body=60)
    assert index[0]["truncated"] is True and index[0]["bytes"] == 60
    rec = read(tmp_path / "out", "01.json")
    assert rec["truncated"] is True and len(rec["body_head"]) == 60
    exact = make_client(transport=httpx.MockTransport(text_reply("z" * 60)))
    row = run_probe(["https://a.example/exact"], tmp_path / "out2", exact, sleep=lambda s: None, max_body=60)[0]
    assert row["truncated"] is False and row["bytes"] == 60


def test_a_malformed_address_is_refused_and_the_others_go_on(tmp_path):
    index, out, seen = probe(tmp_path, ["https://a.example/1", "https://[x", "https://b.example/2"], text_reply())
    assert len(seen) == 2 and len(index) == 3
    bad = read(out, "02.json")
    assert bad["status"] is None and bad["error"] == "refused: invalid address"
    assert read(out, "03.json")["status"] == 200 and (out / "index.json").exists()


def test_stale_results_are_removed_but_nothing_else(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "07.json").write_text("{}", encoding="utf-8")
    (out / "index.json").write_text("[]", encoding="utf-8")
    (out / "notes.txt").write_text("keep", encoding="utf-8")
    (out / "1.json").write_text("keep", encoding="utf-8")
    probe(tmp_path, ["https://a.example/1", "https://b.example/2"], text_reply())
    assert not (out / "07.json").exists()
    assert (out / "notes.txt").read_text(encoding="utf-8") == "keep" and (out / "1.json").exists()
    assert len(read(out, "index.json")) == 2


def test_targets_file_skips_comments_and_blanks(tmp_path):
    path = tmp_path / "targets.txt"
    path.write_text(
        "# first\n\n  https://a.example/one  \n   \n# https://no.example/\nhttps://a.example/two\n",
        encoding="utf-8",
    )
    assert read_targets(path) == ["https://a.example/one", "https://a.example/two"]


def test_address_that_is_not_http_is_refused_without_a_request(tmp_path):
    def handler(request):
        raise AssertionError("no request may be made")

    index, out, seen = probe(tmp_path, ["file:///etc/passwd", "ftp://a.example/x", "javascript:alert(1)"], handler)
    for name in ("01.json", "02.json", "03.json"):
        rec = read(out, name)
        assert rec["status"] is None and rec["error"] == "refused: not http(s)"
    assert seen == [] and len(index) == 3


def test_more_than_sixty_addresses_are_not_all_requested(tmp_path):
    targets = [f"https://h{i}.example/" for i in range(MAX_TARGETS + 2)]
    index, out, seen = probe(tmp_path, targets, text_reply())
    assert len(seen) == MAX_TARGETS == 60
    assert len(index) == 62
    assert index[60] == {"n": 61, "url": targets[60], "status": None, "bytes": 0, "truncated": False, "error": "skipped: over the limit of 60"}
    assert not (out / "61.json").exists()
    assert read(out, "index.json") == index


def test_same_host_is_paced_two_seconds_apart(tmp_path):
    now = [100.0]
    sleeps = []

    def sleep(seconds):
        sleeps.append(seconds)
        now[0] += seconds

    client = make_client(transport=httpx.MockTransport(text_reply()))
    run_probe(
        ["https://a.example/1", "https://a.example/2", "https://b.example/1"],
        tmp_path / "out",
        client,
        clock=lambda: now[0],
        sleep=sleep,
    )
    assert sleeps == [2.0]  # the second request to a.example waits; b.example does not


def test_client_manners():
    client = make_client()
    assert client.headers["user-agent"] == USER_AGENT
    assert client.timeout.read == 20.0 and client.follow_redirects is True
    assert client.max_redirects == 5


def test_json_is_utf8_lf_and_unescaped(tmp_path):
    _, out, _ = probe(tmp_path, ["https://a.example/"], text_reply("café", "text/plain; charset=utf-8"))
    raw = (out / "01.json").read_bytes()
    assert b"\r" not in raw and "café".encode() in raw


def test_a_head_value_of_thousands_of_digits_is_ignored_and_never_raises():
    assert parse_target("https://a.example/x | head=" + "9" * 5000) == ("https://a.example/x", HEAD_CHARS)
    assert parse_target("https://a.example/x | head=12345678") == ("https://a.example/x", HEAD_CHARS)


def test_a_run_with_a_huge_head_value_completes_and_records_the_address(tmp_path):
    index, out, seen = probe(tmp_path, ["https://a.example/x | head=" + "9" * 5000, "https://b.example/y"], text_reply())
    assert [row["status"] for row in index] == [200, 200]
    assert index[0]["url"] == "https://a.example/x" and str(seen[0].url) == "https://a.example/x"


def test_a_file_named_with_non_ascii_digits_survives_the_cleanup(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    odd = out / "\u0660\u0667.json"
    odd.write_text("keep", encoding="utf-8")
    probe(tmp_path, ["https://a.example/1"], text_reply())
    assert odd.read_text(encoding="utf-8") == "keep"
