import json
from datetime import timedelta
from pathlib import Path

import httpx
import pytest

from morning_board.http import USER_AGENT, PoliteHttp
from morning_board.models import Employer
from sources import lever
from sources.base import SourceParseError
from sources.lever import parse

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "lever" / "ekohealth.json"
BODY = FIXTURE.read_bytes()
POSTINGS = json.loads(BODY.decode("utf-8"))


def make_employer() -> Employer:
    return Employer(
        name="Eko Health",
        type="company",
        system="lever",
        slug="ekohealth",
        careers_url="https://jobs.lever.co/ekohealth",
        region="US",
        fields=(),
        h1b_lottery_exempt=False,
        why="test",
        verified="2026-11-30",
        verified_result="ok",
    )


employer = make_employer()
@pytest.fixture(scope="module")
def items():
    return parse(BODY, employer)


@pytest.fixture(scope="module")
def first(items):
    return items[0]


def payload(postings) -> bytes:
    return json.dumps(postings).encode("utf-8")


def posting(**extra) -> dict:
    base = {"id": "abc", "text": "T", "hostedUrl": "https://jobs.lever.co/x/abc"}
    base.update(extra)
    return base


def one(**extra):
    return parse(payload([posting(**extra)]), employer)[0]


def test_constants():
    assert (lever.SYSTEM, lever.KIND, lever.METHOD) == ("lever", "job", "api")


def test_parses_every_listed_posting(items):
    assert len(items) == len(POSTINGS) == 5


def test_first_item_fields(first):
    p = POSTINGS[0]
    assert (first.title, first.url, first.org) == (p["text"], p["hostedUrl"], employer.name)
    assert first.title == "General Interest Application - Marketing"
    assert first.url == "https://jobs.lever.co/ekohealth/555c041d-4849-4565-9fde-77b2de4601b7"
    assert first.location_raw == "Emeryville, CA, United States"
    assert first.kind == "job"


def test_identity(first):
    assert first.id == "lever:ekohealth:555c041d-4849-4565-9fde-77b2de4601b7"
    assert first.source_id == "lever:ekohealth"
    assert first.origin == "direct"


def test_description_is_plain_text(first):
    assert first.description_text
    assert "<" not in first.description_text
    assert "&lt;" not in first.description_text
    assert first.description_text.startswith("Workplace type: hybrid.\nAbout Eko Health")
    assert "Why join Eko Health?" in first.description_text
    assert "Benefits and Perks We Offer:" in first.description_text


def test_posted_at_is_utc_from_milliseconds(first):
    assert first.posted_at.utcoffset() == timedelta(0)
    assert first.posted_at.isoformat() == "2026-10-09T08:35:41.440000+00:00"


def test_posted_at_none_when_missing_or_unusable():
    assert one().posted_at is None
    assert one(createdAt="soon").posted_at is None
    assert one(createdAt=True).posted_at is None
    assert one(createdAt=10**30).posted_at is None


def test_raw_tags_in_order(first):
    assert first.raw_tags == ("General Interest", "General Interest Applications", "Full Time", "hybrid")


def test_raw_tags_skip_empty_values():
    got = one(categories={"team": "", "department": "Eng", "commitment": None}, workplaceType="remote")
    assert got.raw_tags == ("Eng", "remote")


def test_all_locations_joined():
    got = one(categories={"location": "Berlin", "allLocations": ["Berlin", "Paris"]})
    assert got.location_raw == "Berlin; Paris"


def test_single_all_locations_uses_location():
    got = one(categories={"location": "Berlin", "allLocations": ["Berlin"]})
    assert got.location_raw == "Berlin"


@pytest.mark.parametrize(
    "code,name",
    [("US", "United States"), ("CA", "Canada"), ("GB", "United Kingdom"), ("KR", "South Korea")],
)
def test_country_name_appended(code, name):
    got = one(categories={"location": "Somewhere"}, country=code)
    assert got.location_raw == f"Somewhere, {name}"


def test_country_not_appended_when_name_present():
    got = one(categories={"location": "Toronto, Canada"}, country="CA")
    assert got.location_raw == "Toronto, Canada"


def test_other_country_appends_nothing_and_never_a_bare_code():
    assert one(categories={"location": "Paris"}, country="FR").location_raw == "Paris"
    assert ", CA" not in one(categories={"location": "Toronto"}, country="CA").location_raw


def test_missing_location_is_empty_string():
    got = one()
    assert got.location_raw == "" and got.description_text == "" and got.raw_tags == ()


def test_workplace_type_unspecified_is_not_a_line():
    got = one(workplaceType="unspecified", descriptionPlain="Body")
    assert got.description_text == "Body"


def test_description_assembly_order():
    got = one(
        workplaceType="remote",
        descriptionPlain="Plain intro",
        lists=[{"text": "Duties", "content": "<li>One</li><li>Two</li>"}],
        additionalPlain="Closing",
        salaryDescription="<p>$100k</p>",
    )
    lines = got.description_text.split("\n")
    assert lines[0] == "Workplace type: remote."
    assert lines[1] == "Plain intro"
    assert lines.index("Duties") < lines.index("Closing") < len(lines)
    assert "One" in got.description_text and "Two" in got.description_text
    assert lines[-1] == "Pay (from the employer's pay field): $100k"
    assert "<" not in got.description_text


def test_a_salary_description_is_one_last_line():
    got = one(descriptionPlain="Body", salaryDescription="<p>Base pay:</p><ul><li>$90k - $110k</li></ul>")
    assert got.description_text == "Body\nPay (from the employer's pay field): Base pay: $90k - $110k"


def test_no_salary_description_is_no_line():
    assert one(descriptionPlain="Body").description_text == "Body"


def test_html_used_when_plain_form_missing():
    got = one(description="<p>Hello <b>there</b></p>", additional="<p>Bye</p>")
    assert "Hello there" in got.description_text and "Bye" in got.description_text
    assert "<" not in got.description_text


def test_parse_does_not_classify(first):
    assert (first.region, first.remote, first.visa_quotes, first.paid, first.pay_quote) == (
        "UNKNOWN", "unknown", (), "unknown", "")


def test_not_json_raises():
    with pytest.raises(SourceParseError):
        parse(b"<html>blocked</html>", employer)


def test_reshaped_payload_raises():
    with pytest.raises(SourceParseError):
        parse(b'{"unexpected": true}', employer)


def test_error_object_is_a_failure_not_an_empty_board():
    with pytest.raises(SourceParseError):
        parse(b'{"ok": false, "error": "Document not found"}', employer)


def test_empty_board_is_empty_success():
    assert parse(b"[]", employer) == []


def test_one_bad_posting_does_not_sink_the_rest():
    bad = {"id": "2", "text": "No link"}
    assert len(parse(payload([bad, POSTINGS[0]]), employer)) == 1


@pytest.mark.parametrize("missing", ["id", "text", "hostedUrl"])
def test_posting_missing_required_field_is_skipped(missing):
    bad = posting()
    del bad[missing]
    assert len(parse(payload([bad, POSTINGS[0]]), employer)) == 1


def test_all_postings_unusable_raises():
    with pytest.raises(SourceParseError):
        parse(payload([{"id": "2", "text": "No link"}, {"name": "reshaped"}, "junk"]), employer)


def test_id_survives_title_edit(first):
    retitled = dict(POSTINGS[0], text="Senior Marketing Application")
    got = parse(payload([retitled]), employer)[0]
    assert got.id == first.id and got.title != first.title


def test_fetch_requests_the_board_url(tmp_path, items):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=BODY)

    http = PoliteHttp(tmp_path, user_agent=USER_AGENT, transport=httpx.MockTransport(handler))
    got = lever.fetch(employer, http)
    assert [str(r.url) for r in seen] == ["https://api.lever.co/v0/postings/ekohealth?mode=json"]
    assert got == items


def test_no_location_with_country_is_the_country_alone():
    assert one(country="US").location_raw == "United States"
