"""The real adapter fixtures, run through the real classifier.

Each expected label was decided by reading the posting's own text in the
fixture, the way the reader of the board would; the comment says why. The
three employers are US employers in config/employers.yaml, so "US" is their
region prior.
"""

from pathlib import Path

import pytest

import sources.ashby as ashby
import sources.greenhouse as greenhouse
import sources.lever as lever
from morning_board.classify import classify_item
from morning_board.models import Employer

FIXTURES = Path(__file__).parent / "fixtures"


def labelled(module, fixture: str, slug: str, rules) -> dict:
    employer = Employer(name="Example", type="company", system=module.SYSTEM, slug=slug,
                        careers_url="https://example.org/careers", region="US")
    items = module.parse((FIXTURES / module.SYSTEM / fixture).read_bytes(), employer)
    return {i.id: classify_item(i, employer, rules) for i in items}


def labels(item):
    return item.region, item.remote, item.paid, item.sponsorship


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
    # "Palo Alto, CA". Greenhouse gives no workplace type, and the text says
    # only "the primary engineer onsite", which is about the duties, not the
    # arrangement: remote unknown. "The base salary range for this position is
    # $107,000 to $132,000": paid. Nothing about visas: unknown.
    ("6240070004", ("US", "unknown", "yes", "unknown")),
    # Same shape; "The base salary range for this position is $380,000-$420,000".
    ("5982590004", ("US", "unknown", "yes", "unknown")),
    # "onsite personnel are adequately protected" is incidental; salary $127,000 to $157,000.
    ("6252141004", ("US", "unknown", "yes", "unknown")),
    # Salary $330,000 to $400,000; no arrangement stated.
    ("6148999004", ("US", "unknown", "yes", "unknown")),
])
def test_greenhouse_arc_institute(arc, native_id, expected):
    assert labels(arc[f"greenhouse:arcinstitute:{native_id}"]) == expected


@pytest.mark.parametrize("native_id,expected", [
    # Lever's workplace type is "hybrid", and the text agrees ("This is a Hybrid
    # role (In-Office days are Tuesday, Wednesday and Thursday)"). "Emeryville,
    # CA, United States". The pay paragraph says pay is given only for active
    # postings, with no amount: unknown. Nothing about visas.
    ("555c041d-4849-4565-9fde-77b2de4601b7", ("US", "hybrid", "unknown", "unknown")),
    ("b4862914-0e22-477a-a34c-05f479c2899c", ("US", "hybrid", "unknown", "unknown")),
    ("6c4d178a-94d7-4c9b-befc-96b901b2d649", ("US", "hybrid", "unknown", "unknown")),
])
def test_lever_eko_health(eko, native_id, expected):
    assert labels(eko[f"lever:ekohealth:{native_id}"]) == expected


@pytest.mark.parametrize("native_id,expected", [
    # "United States - Remote", and Ashby's workplace type is Remote. "Must be
    # legally authorized to work in the United States" alone does not deny
    # sponsorship. No amount.
    ("55e8b134-ac78-4c9d-955e-972aec9d1e66", ("US", "remote", "unknown", "unknown")),
    # The location names both "Cambridge, MA - Hybrid" and "United States -
    # Remote" while Ashby says Hybrid: the location does not agree with the
    # provider, so the board does not pick one.
    ("21385d10-6fa9-4c78-b17f-6c4c8a86bad5", ("US", "unknown", "unknown", "unknown")),
    # The same two places the other way round, Ashby says Remote: unknown too.
    ("e5075ed1-de18-4d72-98f1-4f22722eee9a", ("US", "unknown", "unknown", "unknown")),
    # Ashby says Hybrid; "The expected base salary range for this position is
    # $325,000 – $390,000 per year": paid. "hybrid trial models" is incidental.
    ("f77cec0e-7ed9-4e05-aca4-d276917f9ad9", ("US", "hybrid", "yes", "unknown")),
])
def test_ashby_cognito_therapeutics(cognito, native_id, expected):
    assert labels(cognito[f"ashby:cognito-therapeutics:{native_id}"]) == expected


def test_every_fixture_posting_classifies(arc, eko, cognito):
    assert len(arc) == len(eko) == len(cognito) == 5
