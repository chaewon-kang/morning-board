import json
from datetime import timedelta
from pathlib import Path

import httpx
import pytest

from morning_board.http import USER_AGENT, PoliteHttp
from morning_board.models import Employer
from sources import ashby
from sources.ashby import parse
from sources.base import SourceParseError

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "ashby" / "cognito-therapeutics.json"
BODY = FIXTURE.read_bytes()
BOARD = json.loads(BODY.decode("utf-8"))
POSTINGS = BOARD["jobs"]


def make_employer() -> Employer:
    return Employer(
        name="Cognito Therapeutics",
        type="company",
        system="ashby",
        slug="cognito-therapeutics",
        careers_url="https://jobs.ashbyhq.com/cognito-therapeutics",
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
    return json.dumps({"jobs": postings}).encode("utf-8")


def posting(**extra) -> dict:
    base = {"id": "abc", "title": "T", "jobUrl": "https://jobs.ashbyhq.com/x/abc"}
    base.update(extra)
    return base


def one(**extra):
    return parse(payload([posting(**extra)]), employer)[0]


def test_constants():
    assert (ashby.SYSTEM, ashby.KIND, ashby.METHOD) == ("ashby", "job", "api")


def test_parses_every_listed_posting(items):
    assert len(items) == len(POSTINGS) == 5


def test_first_item_fields(first):
    p = POSTINGS[0]
    assert (first.title, first.url, first.org) == (p["title"].strip(), p["jobUrl"], employer.name)
    assert first.title == "Senior Biostatistician"
    assert first.url == "https://jobs.ashbyhq.com/cognito-therapeutics/55e8b134-ac78-4c9d-955e-972aec9d1e66"
    assert first.location_raw == "United States - Remote"
    assert first.kind == "job"


def test_identity(first):
    assert first.id == "ashby:cognito-therapeutics:55e8b134-ac78-4c9d-955e-972aec9d1e66"
    assert first.source_id == "ashby:cognito-therapeutics"
    assert first.origin == "direct"


def test_description_is_plain_text(items, first):
    assert first.description_text
    assert "<" not in first.description_text
    assert "&lt;" not in first.description_text
    assert first.description_text.startswith("Workplace type: Remote.\nThis is a rare opportunity")
    assert all("<" not in i.description_text for i in items)


def test_compensation_summary_line_from_the_real_posting(items, first):
    pay = items[1]
    assert pay.title.startswith("Senior Vice President, Clinical Operations")
    assert pay.description_text.endswith("\nPay (from the employer's pay field): $325K – $390K")
    assert "Pay (from" not in first.description_text


def test_posted_at_is_utc(first):
    assert first.posted_at.utcoffset() == timedelta(0)
    assert first.posted_at.isoformat() == "2026-11-20T14:14:03.338000+00:00"


def test_posted_at_none_when_missing_or_unusable():
    assert one().posted_at is None
    assert one(publishedAt="soon").posted_at is None
    assert one(publishedAt=12345).posted_at is None


def test_raw_tags_in_order(first):
    assert first.raw_tags == ("Clinical", "Clinical", "FullTime", "Remote")


def test_raw_tags_skip_empty_values():
    got = one(department="", team=None, employmentType="Contract", workplaceType="Hybrid")
    assert got.raw_tags == ("Contract", "Hybrid")


def test_secondary_locations_joined(items):
    assert items[2].location_raw == "Cambridge, MA - Hybrid; United States - Remote"


def test_country_name_from_address_appended_when_not_in_text(items):
    assert items[1].location_raw == "Cambridge, MA - Hybrid, United States"


def test_country_name_not_appended_when_already_named(first):
    assert first.location_raw == "United States - Remote"
    got = one(location="Toronto, Canada", address={"postalAddress": {"addressCountry": "canada"}})
    assert got.location_raw == "Toronto, Canada"


@pytest.mark.parametrize(
    "code,name",
    [("US", "United States"), ("CA", "Canada"), ("GB", "United Kingdom"), ("KR", "South Korea")],
)
def test_two_letter_country_code_becomes_its_name(code, name):
    got = one(location="Somewhere", address={"postalAddress": {"addressCountry": code}})
    assert got.location_raw == f"Somewhere, {name}"


def test_other_country_code_appends_nothing_and_never_a_bare_code():
    assert one(location="Paris", address={"postalAddress": {"addressCountry": "FR"}}).location_raw == "Paris"
    assert ", CA" not in one(location="Toronto", address={"postalAddress": {"addressCountry": "CA"}}).location_raw


def test_other_country_name_is_appended_as_is():
    got = one(location="Paris", address={"postalAddress": {"addressCountry": "France"}})
    assert got.location_raw == "Paris, France"


def test_unusable_address_is_ignored():
    assert one(location="Paris", address="x").location_raw == "Paris"
    assert one(location="Paris", address={"postalAddress": None}).location_raw == "Paris"


def test_missing_location_is_empty_string():
    got = one()
    assert got.location_raw == "" and got.description_text == "" and got.raw_tags == ()


def test_description_assembly_order():
    got = one(
        workplaceType="Hybrid",
        descriptionPlain="Plain body",
        compensation={"compensationTierSummary": "$100K"},
    )
    assert got.description_text == "Workplace type: Hybrid.\nPlain body\nPay (from the employer's pay field): $100K"


def test_html_used_when_plain_form_missing():
    got = one(descriptionHtml="<p>Hello <b>there</b></p><ul><li>One</li></ul>")
    assert "Hello there" in got.description_text and "One" in got.description_text
    assert "<" not in got.description_text


def test_empty_compensation_is_no_line():
    got = one(descriptionPlain="Body", compensation={"compensationTierSummary": None})
    assert got.description_text == "Body"


def test_unlisted_posting_is_skipped_and_not_bad():
    got = parse(payload([posting(isListed=False), posting(id="2")]), employer)
    assert [i.id for i in got] == ["ashby:cognito-therapeutics:2"]
    assert len(parse(payload([posting(isListed=False), POSTINGS[0]]), employer)) == 1


def test_only_unlisted_postings_is_empty_success():
    assert parse(payload([posting(isListed=False)]), employer) == []


def test_parse_does_not_classify(first):
    assert (first.region, first.remote, first.visa_quotes, first.paid, first.pay_quote) == (
        "UNKNOWN", "unknown", (), "unknown", "")


def test_not_json_raises():
    with pytest.raises(SourceParseError):
        parse(b"<html>blocked</html>", employer)


def test_reshaped_payload_raises():
    with pytest.raises(SourceParseError):
        parse(b'{"unexpected": true}', employer)


@pytest.mark.parametrize("body", [b"[]", b'{"jobs": null}', b'{"jobs": {}}', b'"text"'])
def test_payload_without_jobs_list_raises(body):
    with pytest.raises(SourceParseError):
        parse(body, employer)


def test_empty_board_is_empty_success():
    assert parse(b'{"apiVersion": "1", "jobs": []}', employer) == []


def test_one_bad_posting_does_not_sink_the_rest():
    bad = {"id": "2", "title": "No link"}
    assert len(parse(payload([bad, POSTINGS[0]]), employer)) == 1


@pytest.mark.parametrize("missing", ["id", "title", "jobUrl"])
def test_posting_missing_required_field_is_skipped(missing):
    bad = posting()
    del bad[missing]
    assert len(parse(payload([bad, POSTINGS[0]]), employer)) == 1


def test_all_listed_postings_unusable_raises():
    with pytest.raises(SourceParseError):
        parse(payload([{"id": "2", "title": "No link"}, {"name": "reshaped"}, "junk"]), employer)


def test_unusable_postings_beside_unlisted_ones_still_raise():
    with pytest.raises(SourceParseError):
        parse(payload([posting(isListed=False), {"id": "2", "title": "No link"}]), employer)


def test_id_survives_title_edit(first):
    retitled = dict(POSTINGS[0], title="Principal Biostatistician")
    got = parse(payload([retitled]), employer)[0]
    assert got.id == first.id and got.title != first.title


def test_fetch_requests_the_board_url(tmp_path, items):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=BODY)

    http = PoliteHttp(tmp_path, user_agent=USER_AGENT, transport=httpx.MockTransport(handler))
    got = ashby.fetch(employer, http)
    assert [str(r.url) for r in seen] == [
        "https://api.ashbyhq.com/posting-api/job-board/cognito-therapeutics?includeCompensation=true"
    ]
    assert got == items


def test_empty_location_with_address_country_is_the_country_alone():
    got = one(address={"postalAddress": {"addressCountry": "United States"}})
    assert got.location_raw == "United States"
