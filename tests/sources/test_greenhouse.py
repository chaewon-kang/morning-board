import json
from datetime import timedelta
from pathlib import Path

import httpx
import pytest

from morning_board.http import USER_AGENT, PoliteHttp
from morning_board.models import Employer
from sources import greenhouse
from sources.base import SourceParseError
from sources.greenhouse import parse

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "greenhouse" / "arcinstitute.json"
BODY = FIXTURE.read_bytes()
POSTINGS = json.loads(BODY.decode("utf-8"))["jobs"]


def make_employer() -> Employer:
    return Employer(
        name="Arc Institute",
        type="research_institute",
        system="greenhouse",
        slug="arcinstitute",
        careers_url="https://job-boards.greenhouse.io/arcinstitute",
        region="US",
        fields=(),
        h1b_lottery_exempt=False,
        why="test",
        verified="2026-11-27",
        verified_result="ok",
    )


employer = make_employer()
@pytest.fixture(scope="module")
def items():
    return parse(BODY, employer)


@pytest.fixture(scope="module")
def first(items):
    return items[0]


def payload(jobs) -> bytes:
    return json.dumps({"jobs": jobs}).encode("utf-8")


def test_constants():
    assert (greenhouse.SYSTEM, greenhouse.KIND, greenhouse.METHOD) == ("greenhouse", "job", "api")


def test_parses_every_listed_posting(items):
    assert len(items) == len(POSTINGS) == 5


def test_first_item_fields(first):
    p = POSTINGS[0]
    assert (first.title, first.url, first.org) == (p["title"], p["absolute_url"], employer.name)
    assert first.title == "Building Engineer"
    assert first.url == "https://job-boards.greenhouse.io/arcinstitute/jobs/6240070004"
    assert first.location_raw == "Palo Alto, CA"
    assert first.kind == "job"


def test_identity(first):
    assert first.id == f"greenhouse:arcinstitute:{POSTINGS[0]['id']}" == "greenhouse:arcinstitute:6240070004"
    assert first.source_id == "greenhouse:arcinstitute"
    assert first.origin == "direct"


def test_description_is_plain_text(first):
    assert first.description_text
    assert "<" not in first.description_text
    assert "&lt;" not in first.description_text
    assert "About Arc Institute" in first.description_text


def test_posted_at_is_utc_from_first_published(first):
    assert first.posted_at.utcoffset() == timedelta(0)
    assert first.posted_at.isoformat() == "2026-10-31T00:00:41+00:00"


def test_posted_at_falls_back_to_updated_at():
    job = {"id": 1, "title": "T", "absolute_url": "https://x.org/1", "updated_at": "2026-11-02T15:56:04-05:00"}
    got = parse(payload([job]), employer)[0]
    assert got.posted_at.isoformat() == "2026-11-02T20:56:04+00:00"


def test_posted_at_none_when_unparseable():
    job = {"id": 1, "title": "T", "absolute_url": "https://x.org/1", "first_published": "soon"}
    assert parse(payload([job]), employer)[0].posted_at is None


def test_raw_tags_are_departments_then_offices(first):
    assert first.raw_tags == ("Core Facilities", "Headquarters - 3181 Porter Drive, Palo Alto, CA")


def test_missing_location_is_empty_string():
    job = {"id": 1, "title": "T", "absolute_url": "https://x.org/1"}
    got = parse(payload([job]), employer)[0]
    assert got.location_raw == "" and got.description_text == "" and got.raw_tags == ()


def test_parse_does_not_classify(first):
    assert (first.region, first.remote, first.visa_quotes, first.paid, first.pay_quote) == (
        "UNKNOWN", "unknown", (), "unknown", "")


def test_not_json_raises():
    with pytest.raises(SourceParseError):
        parse(b"<html>blocked</html>", employer)


def test_reshaped_payload_raises():
    with pytest.raises(SourceParseError):
        parse(b'{"unexpected": true}', employer)


def test_jobs_not_a_list_raises():
    with pytest.raises(SourceParseError):
        parse(b'{"jobs": {"a": 1}}', employer)


def test_empty_board_is_empty_success():
    assert parse(b'{"jobs": []}', employer) == []


def test_one_bad_posting_does_not_sink_the_rest():
    bad = {"id": 2, "title": "No link"}
    assert len(parse(payload([bad, POSTINGS[0]]), employer)) == 1


def test_all_postings_unusable_raises():
    with pytest.raises(SourceParseError):
        parse(payload([{"id": 2, "title": "No link"}, {"name": "reshaped"}]), employer)


def test_id_survives_title_edit(first):
    retitled = dict(POSTINGS[0], title="Senior Building Engineer")
    got = parse(payload([retitled]), employer)[0]
    assert got.id == first.id and got.title != first.title


def test_fetch_requests_the_board_url(tmp_path, items):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=BODY)

    http = PoliteHttp(tmp_path, user_agent=USER_AGENT, transport=httpx.MockTransport(handler))
    got = greenhouse.fetch(employer, http)
    assert [str(r.url) for r in seen] == ["https://boards-api.greenhouse.io/v1/boards/arcinstitute/jobs?content=true"]
    assert got == items
