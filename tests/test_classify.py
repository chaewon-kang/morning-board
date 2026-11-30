import dataclasses

import pytest

from morning_board.classify import (
    classify_item,
    classify_paid,
    classify_region,
    classify_remote,
    classify_sponsorship,
    load_rules,
)
from morning_board.models import ConfigError, Employer


@pytest.mark.parametrize("loc,prior,expected", [
    ("Boston, MA", None, ("US", ("US",))),
    ("Toronto, ON", None, ("CA", ("CA",))),
    ("London, ON", None, ("CA", ("CA",))),
    ("London, UK", None, ("UK", ("UK",))),
    ("서울 강남구", None, ("KR", ("KR",))),
    ("Seoul, South Korea", None, ("KR", ("KR",))),
    ("Remote - US", None, ("US", ("US",))),
    ("Remote - Worldwide", None, ("GLOBAL", ("GLOBAL",))),
    ("Remote (Americas)", None, ("UNKNOWN", ())),
    ("Milan, Italy", None, ("OTHER", ("OTHER",))),
    ("New York, NY or Toronto, ON", None, ("UNKNOWN", ("CA", "US"))),
    ("", "US", ("US", ("US",))),
    ("", None, ("UNKNOWN", ())),
    ("Cambridge", "UK", ("UK", ("UK",))),
    ("Cambridge", None, ("UNKNOWN", ())),
    ("Georgia", None, ("UNKNOWN", ())),
])
def test_region(rules, loc, prior, expected):
    assert classify_region(loc, prior, rules) == expected


@pytest.mark.parametrize("loc,prior,expected", [
    ("San Francisco, CA", None, ("US", ("US",))),
    ("Vancouver, British Columbia, Canada", None, ("CA", ("CA",))),
    ("Cambridge, MA", None, ("US", ("US",))),
    ("Cambridge, United Kingdom", None, ("UK", ("UK",))),
    ("Paris, Texas", None, ("US", ("US",))),
    ("Atlanta, Georgia", None, ("US", ("US",))),
    ("New Mexico", None, ("US", ("US",))),
    ("Mexico City", None, ("OTHER", ("OTHER",))),
    ("Portland, OR or Seattle, WA", None, ("US", ("US",))),
    ("Remote, Canada or US", None, ("UNKNOWN", ("CA", "US"))),
    ("Edinburgh, Scotland", None, ("UK", ("UK",))),
    ("REMOTE ON SITE", None, ("UNKNOWN", ())),
    ("Somewhere unlisted", "CA", ("UNKNOWN", ())),
    ("Berlin", "US", ("OTHER", ("OTHER",))),
    ("Remote anywhere in the US", None, ("US", ("US",))),
    ("Remote - anywhere", None, ("GLOBAL", ("GLOBAL",))),
    ("", "UNKNOWN", ("UNKNOWN", ())),
    ("Hybrid - Oulu, North Ostrobothnia", "US", ("UNKNOWN", ())),
    ("Oulu, Finland", "US", ("OTHER", ("OTHER",))),
    ("Remote", "US", ("US", ("US",))),
    ("Hybrid", "UK", ("UK", ("UK",))),
    ("Multiple Locations", "CA", ("CA", ("CA",))),
    ("TBD", "US", ("US", ("US",))),
    ("Springfield Campus", "US", ("UNKNOWN", ())),
    ("Georgia", "US", ("US", ("US",))),
    ("Georgia", "UK", ("UNKNOWN", ())),
    ("London", "CA", ("CA", ("CA",))),
    ("London", "US", ("UNKNOWN", ())),
    ("Tallinn, Estonia", None, ("OTHER", ("OTHER",))),
    ("Zurich, Switzerland", None, ("OTHER", ("OTHER",))),
    ("Remote (Americas)", "US", ("UNKNOWN", ())),
    ("1325 Boylston Street, Suite 10000, Boston, MA 02215", None, ("US", ("US",))),
    ("NY office", None, ("US", ("US",))),
    ("NYC", None, ("US", ("US",))),
    ("Sacramento ", None, ("US", ("US",))),
    ("SF Bay Area", None, ("US", ("US",))),
    ("London office", "US", ("UNKNOWN", ())),
    ("NY office", "US", ("US", ("US",))),
    ("ON office", None, ("CA", ("CA",))),
    ("on site", None, ("UNKNOWN", ())),
    ("ON SITE", None, ("UNKNOWN", ())),
    ("in office", None, ("UNKNOWN", ())),
    ("IN OFFICE", None, ("UNKNOWN", ())),
])
def test_region_more(rules, loc, prior, expected):
    assert classify_region(loc, prior, rules) == expected


@pytest.mark.parametrize("loc,text,expected", [
    ("Remote - US", "", "remote"), ("Remote - Worldwide", "", "remote_global"),
    ("Boston, MA", "Hybrid, 3 days in office", "hybrid"), ("Boston, MA", "This role is on-site.", "onsite"),
    ("Boston, MA", "", "unknown"),
])
def test_remote(loc, text, expected):
    assert classify_remote(loc, text) == expected


@pytest.mark.parametrize("loc,text,expected", [
    ("Boston, MA", "This is a fully remote position.", "remote"),
    ("Boston, MA", "We study remote sensing of forests.", "unknown"),
    ("Remote", "Occasional on-site visits.", "remote"),
    ("Boston, MA", "Remote-first. In-office days are optional.", "unknown"),
])
def test_remote_more(loc, text, expected):
    assert classify_remote(loc, text) == expected


@pytest.mark.parametrize("text,expected", [
    ("Visa sponsorship is available for this position.", ("yes", ())),
    ("We are unable to sponsor visas for this role.", ("no", ())),
    ("Must be authorized to work in the United States without sponsorship.", ("no", ())),
    ("This position is not eligible for H-1B sponsorship.", ("no", ("H-1B",))),
    ("Relocation assistance is provided.", ("unknown", ())),
    ("We sponsor H-1B visas. Contract roles are not eligible for sponsorship.", ("unknown", ("H-1B",))),
    ("J-1 scholars are welcome to apply.", ("unknown", ("J-1",))),
    ("", ("unknown", ())),
])
def test_sponsorship(rules, text, expected):
    assert classify_sponsorship(text, rules) == expected


@pytest.mark.parametrize("text,expected", [
    ("We do not sponsor visas.", ("no", ())),
    ("Sorry, we can't sponsor work visas.", ("no", ())),
    ("No visa sponsorship offered.", ("no", ())),
    ("Visa sponsorship is not available.", ("no", ())),
    ("Visa sponsorship: not available.", ("no", ())),
    ("Visa sponsorship is unavailable for this role.", ("no", ())),
    ("Candidates requiring visa sponsorship need not apply.", ("no", ())),
    ("Applicants who need sponsorship will not be considered.", ("no", ())),
    ("Must be authorized to work in the United States.", ("unknown", ())),
    ("We sponsor a seminar series and the annual lab retreat.", ("unknown", ())),
    ("Sponsorship available for conference attendees.", ("unknown", ())),
    ("Our lab is sponsored by the NIH.", ("unknown", ())),
    ("Corporate sponsorship of student travel is available.", ("unknown", ())),
    ("Open to international candidates; we welcome applicants worldwide.", ("unknown", ())),
    ("Visa sponsorship is not available unless you are exceptional.", ("no", ())),
    ("We will sponsor work visas for qualified candidates.", ("yes", ())),
    ("Visa sponsorship is available for some roles but not this one.", ("unknown", ())),
    ("Applicants on an h1b or H-1B transfer are welcome.", ("unknown", ("H-1B",))),
    ("We accept J1 and j-1 scholars.", ("unknown", ("J-1",))),
    ("Eligible for TN status under USMCA.", ("unknown", ("TN",))),
    ("Based in Nashville, TN. Join a great team.", ("unknown", ())),
    ("F-1 OPT and STEM OPT candidates may apply.", ("unknown", ("OPT",))),
    ("You may opt to work from the lab.", ("unknown", ())),
    ("OPT-OUT of emails anytime.", ("unknown", ())),
    ("H-1B, J-1, TN visa and OPT/CPT are discussed.", ("unknown", ("H-1B", "J-1", "TN", "OPT"))),
])
def test_sponsorship_more(rules, text, expected):
    assert classify_sponsorship(text, rules) == expected


@pytest.mark.parametrize("title,text,expected", [
    ("Research Intern", "This is an unpaid internship.", "no"),
    ("Lab Volunteer", "Volunteer position in our lab.", "no"),
    ("Research Technician", "Pay range: $24.50 - $31.00 per hour", "yes"),
    ("Research Technician", "Benefits include unpaid leave of absence.", "unknown"),
    ("Research Technician", "", "unknown"),
])
def test_paid(title, text, expected):
    assert classify_paid(title, text) == expected


@pytest.mark.parametrize("title,text,expected", [
    ("Assistant", "Work without compensation for the first month.", "no"),
    ("Analyst", "Salary 60,000 USD per year.", "yes"),
    ("Analyst", "The company raised $50 million in funding.", "unknown"),
    ("Intern", "Unpaid internship, with a $500 stipend.", "unknown"),
    ("연구원", "월급 300만원", "yes"),
    ("Coordinator", "연봉 4,000만원", "yes"),
    ("Coordinator", "A $50 registration fee applies.", "unknown"),
    ("Coordinator", "Relocation bonus of $5,000.", "unknown"),
    ("Coordinator", "The annual salary is $62,000.", "yes"),
    ("Coordinator", "Stipend: $2,500 per month.", "yes"),
])
def test_paid_more(title, text, expected):
    assert classify_paid(title, text) == expected


@pytest.mark.parametrize("title,text,expected", [
    ("Barista", "Pays $20/hr.", "yes"),
    ("Analyst", "$65,000/year", "yes"),
    ("Cook", "$30/hour", "yes"),
    ("Coordinator", "Relocation bonus of $5,000.", "unknown"),
    ("Coordinator", "A $50 registration fee applies.", "unknown"),
])
def test_paid_pays_and_slash_forms(title, text, expected):
    assert classify_paid(title, text) == expected


@pytest.mark.parametrize("text,expected", [
    ("Do you offer visa support? Yes.", "yes"),
    ("Visa sponsorship? Yes", "yes"),
    ("Do you sponsor visas? No.", "no"),
    ("Is the role remote? Yes.", "unknown"),
    ("Do you sponsor the annual conference? Yes.", "unknown"),
    ("Visa sponsorship", "unknown"),
    ("Benefits:\n- Health cover\n- Visa sponsorship\n- Paid leave", "unknown"),
    ("Do you need visa sponsorship? Yes.", "unknown"),
    ("Will you require visa sponsorship? No.", "unknown"),
    ("Visa sponsorship? Yes, for senior roles only.", "unknown"),
    ("Visa sponsorship? Yes/No", "unknown"),
    ("Visa sponsorship? Maybe. Yes, we like tea.", "unknown"),
    ("Do you not sponsor visas? Yes.", "unknown"),
    ("Visa support?\nYes", "yes"),
    ("Do you offer visa support? Yes. We are unable to sponsor visas.", "unknown"),
])
def test_sponsorship_question_and_answer(rules, text, expected):
    assert classify_sponsorship(text, rules)[0] == expected


DENIAL = "We are unable to sponsor visas for this role."


def _employer(**kw):
    values = dict(name="Acme", type="company", system="greenhouse", slug="acme",
                  careers_url="https://example.org/careers", region="US")
    values.update(kw)
    return Employer(**values)


def test_item_us_job_with_denial(rules, make_item):
    item = make_item(location_raw="Boston, MA", description_text=DENIAL)
    out = classify_item(item, _employer(), rules)
    assert (out.region, out.eligible_regions) == ("US", ("US",))
    assert (out.sponsorship, out.visa_mentions) == ("no", ())
    assert item.sponsorship == "unknown"  # the original is untouched


def test_item_kr_job_sponsorship_stays_unknown(rules, make_item):
    item = make_item(location_raw="Seoul, South Korea", description_text=DENIAL)
    out = classify_item(item, _employer(region="KR"), rules)
    assert out.region == "KR"
    assert out.sponsorship == "unknown"


def test_item_non_job_gets_no_sponsorship(rules, make_item):
    item = make_item(kind="opportunity", location_raw="Boston, MA", description_text=DENIAL)
    out = classify_item(item, None, rules)
    assert (out.sponsorship, out.visa_mentions) == ("unknown", ())


def test_item_copies_lottery_exempt_flag(rules, make_item):
    item = make_item(location_raw="Boston, MA")
    assert classify_item(item, _employer(h1b_lottery_exempt=True), rules).h1b_lottery_exempt is True
    assert classify_item(item, _employer(), rules).h1b_lottery_exempt is False
    assert classify_item(item, None, rules).h1b_lottery_exempt is False


def test_item_empty_location_uses_employer_region(rules, make_item):
    item = make_item(location_raw="")
    out = classify_item(item, _employer(region="CA"), rules)
    assert (out.region, out.eligible_regions) == ("CA", ("CA",))
    assert classify_item(item, None, rules).region == "UNKNOWN"


def test_item_sets_remote_and_paid(rules, make_item):
    item = make_item(location_raw="Remote - Worldwide", description_text="Pay: $30 per hour.")
    out = classify_item(item, None, rules)
    assert (out.region, out.remote, out.paid) == ("GLOBAL", "remote_global", "yes")


def test_item_returns_a_copy(rules, make_item):
    item = make_item(location_raw="Boston, MA")
    out = classify_item(item, None, rules)
    assert out is not item and dataclasses.is_dataclass(out)


def _copy_config(src, dst):
    (dst / "config").mkdir()
    for f in ("regions.yaml", "visa.yaml"):
        (dst / "config" / f).write_text((src / "config" / f).read_text(encoding="utf-8"), encoding="utf-8")


@pytest.mark.parametrize("name", ["regions.yaml", "visa.yaml"])
@pytest.mark.parametrize("body", ["just: [a, mapping", "- not\n- a mapping\n", "{}\n"])
def test_malformed_config_names_the_file(tmp_path, repo_root, name, body):
    _copy_config(repo_root, tmp_path)
    (tmp_path / "config" / name).write_text(body, encoding="utf-8")
    with pytest.raises(ConfigError, match=name):
        load_rules(tmp_path)


def test_missing_config_names_the_file(tmp_path):
    (tmp_path / "config").mkdir()
    with pytest.raises(ConfigError, match="regions.yaml"):
        load_rules(tmp_path)


def test_bad_pattern_names_the_file(tmp_path, repo_root):
    _copy_config(repo_root, tmp_path)
    path = tmp_path / "config" / "visa.yaml"
    path.write_text(path.read_text(encoding="utf-8").replace("positive:", "positive:\n  - '(unclosed'", 1), encoding="utf-8")
    with pytest.raises(ConfigError, match="visa.yaml"):
        load_rules(tmp_path)
