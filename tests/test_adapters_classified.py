"""The real adapter fixtures, run through the real classifier.

Each expected value was decided by reading the posting's own text in the
fixture, the way the reader of the board would; the comment says why. The
three employers are US employers in config/employers.yaml, so "US" is their
region prior. Since 2026-11-30 the board quotes what a posting says about
visas and pay, and takes the remote arrangement only from the provider's
setting or the location line.
"""

import re
from pathlib import Path

import pytest

import sources.ashby as ashby
import sources.greenhouse as greenhouse
import sources.lever as lever
from morning_board.classify import classify_item
from morning_board.models import Employer

FIXTURES = Path(__file__).parent / "fixtures"
AUTHORIZED = ("All applicants must be legally authorized to work in the United States.",)


def labelled(module, fixture: str, slug: str, rules) -> dict:
    employer = Employer(name="Example", type="company", system=module.SYSTEM, slug=slug,
                        careers_url="https://example.org/careers", region="US")
    items = module.parse((FIXTURES / module.SYSTEM / fixture).read_bytes(), employer)
    return {i.id: classify_item(i, employer, rules) for i in items}


def labels(item):
    return item.region, item.remote, item.paid, item.pay_quote, item.visa_quotes


@pytest.fixture(scope="module")
def arc(rules):
    return labelled(greenhouse, "arcinstitute.json", "arcinstitute", rules)


@pytest.fixture(scope="module")
def eko(rules):
    return labelled(lever, "ekohealth.json", "ekohealth", rules)


@pytest.fixture(scope="module")
def cognito(rules):
    return labelled(ashby, "cognito-therapeutics.json", "cognito-therapeutics", rules)


@pytest.mark.parametrize("native_id,expected", [
    # "Palo Alto, CA". Greenhouse gives no workplace setting and the location
    # names no arrangement: remote unknown. The pay is stated only in prose
    # ("The base salary range for this position is $107,000 to $132,000"),
    # not on a line under a pay heading, and Greenhouse has no pay field: no
    # quote. Nothing about visas.
    ("6240070004", ("US", "unknown", "unknown", "", ())),
    # Same shape; "The base salary range for this position is $380,000-$420,000".
    ("5982590004", ("US", "unknown", "unknown", "", ())),
    ("6252141004", ("US", "unknown", "unknown", "", ())),
    ("6148999004", ("US", "unknown", "unknown", "", ())),
])
def test_greenhouse_arc_institute(arc, native_id, expected):
    assert labels(arc[f"greenhouse:arcinstitute:{native_id}"]) == expected


@pytest.mark.parametrize("native_id,expected", [
    # Lever's workplace setting is "hybrid" and the location ("Emeryville, CA,
    # United States") names no arrangement: hybrid. No salary description, so
    # no pay line. The equal-opportunity sentence names no visa wording.
    ("555c041d-4849-4565-9fde-77b2de4601b7", ("US", "hybrid", "unknown", "", ())),
    ("b4862914-0e22-477a-a34c-05f479c2899c", ("US", "hybrid", "unknown", "", ())),
    ("6c4d178a-94d7-4c9b-befc-96b901b2d649", ("US", "hybrid", "unknown", "", ())),
])
def test_lever_eko_health(eko, native_id, expected):
    assert labels(eko[f"lever:ekohealth:{native_id}"]) == expected


@pytest.mark.parametrize("native_id,expected", [
    # "United States - Remote", and Ashby's setting is Remote. The work
    # authorization sentence is quoted as written; the equal-opportunity
    # sentence is not. No pay field.
    ("55e8b134-ac78-4c9d-955e-972aec9d1e66", ("US", "remote", "unknown", "", AUTHORIZED)),
    # The location names both "Cambridge, MA - Hybrid" and "United States -
    # Remote" while Ashby says Hybrid: they do not agree, so the board does not pick.
    ("21385d10-6fa9-4c78-b17f-6c4c8a86bad5", ("US", "unknown", "unknown", "", AUTHORIZED)),
    # The same two places the other way round, Ashby says Remote: unknown too.
    ("e5075ed1-de18-4d72-98f1-4f22722eee9a", ("US", "unknown", "unknown", "", AUTHORIZED)),
    # Ashby says Hybrid and the location agrees. Ashby's own pay field gives
    # "$325K – $390K", quoted verbatim.
    ("f77cec0e-7ed9-4e05-aca4-d276917f9ad9", ("US", "hybrid", "unknown", "$325K – $390K", AUTHORIZED)),
])
def test_ashby_cognito_therapeutics(cognito, native_id, expected):
    assert labels(cognito[f"ashby:cognito-therapeutics:{native_id}"]) == expected


def test_every_fixture_posting_classifies(arc, eko, cognito):
    assert len(arc) == len(eko) == len(cognito) == 5


def test_every_quote_is_the_posting_s_own_words(arc, eko, cognito):
    for postings in (arc, eko, cognito):
        for item in postings.values():
            body = re.sub(r"\s+", " ", item.description_text).strip()
            for q in (*item.visa_quotes, *([item.pay_quote] if item.pay_quote else [])):
                assert (q[:-1] if q.endswith("…") and len(q) == 241 else q) in body, (item.id, q)
