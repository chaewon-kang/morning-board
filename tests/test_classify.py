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
from morning_board.text import html_to_text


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


# ------------------------------------------- lists: one item is one sentence
# Real postings are mostly lists. Each list item is its own sentence, so a
# "same sentence" rule never joins two neighbouring bullets.

def bullets(*items):
    return html_to_text("<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>")


def test_two_bullets_never_make_a_sponsorship_yes(rules):
    text = bullets("We sponsor team offsites and conference travel",
                   "Visa and relocation questions are handled case by case")
    assert classify_sponsorship(text, rules)[0] == "unknown"


def test_one_bullet_alone_can_state_sponsorship(rules):
    text = bullets("Visa sponsorship is available for this role", "Health insurance")
    assert classify_sponsorship(text, rules)[0] == "yes"


def test_a_limit_on_the_next_line_cancels_an_offer(rules):
    # A limiter on the next line hedges the offer, even one that is not about
    # visas ("Travel is not required"): losing a true yes is the safe side.
    text = bullets("Visa sponsorship is available for this role", "Travel is not required")
    assert classify_sponsorship(text, rules)[0] == "unknown"


def test_a_line_that_runs_on_keeps_its_hedge(rules):
    # A sentence broken across a line, or ending in a colon over a list, is still one statement.
    assert classify_sponsorship("Visa sponsorship is available\nonly for senior roles", rules)[0] == "unknown"
    assert classify_sponsorship("Visa sponsorship is available:\n- Senior roles only", rules)[0] == "unknown"
    text = html_to_text("<p>We are able to sponsor work visas</p><p>(not available for interns)</p>")
    assert classify_sponsorship(text, rules)[0] == "unknown"


# The Dotmatics wording that was labelled paid (Greenhouse sends its HTML escaped).
DOTMATICS = (
    "&lt;ul&gt;\n&lt;li&gt;Own the full sales cycle for small to mid-sized expansion opportunities within "
    "named accounts (typically &amp;lt;$50K ARR)&lt;/li&gt;\n&lt;li&gt;Conduct needs assessments, build "
    "business cases, and deliver compelling proposals for both renewal and expansion motions&lt;/li&gt;\n"
    "&lt;li&gt;Achieve or exceed quarterly and annual retention and expansion quotas&lt;/li&gt;\n&lt;/ul&gt;"
)


@pytest.mark.parametrize("text", [
    html_to_text(DOTMATICS),
    bullets("$1,500 learning budget", "Annual company retreat"),
    bullets("Registration fee of $50 applies to the seminar", "Hourly schedule is flexible"),
])
def test_two_bullets_never_make_paid(text):
    assert classify_paid("Account Manager", text) == "unknown"


def test_one_bullet_alone_can_state_pay():
    assert classify_paid("Analyst", bullets("Health cover", "Salary: $60,000 - $70,000", "Annual retreat")) == "yes"


@pytest.mark.parametrize("html,expected", [
    ("<p><strong>Base salary range</strong></p><p>$120,000 - $150,000 USD</p>", "yes"),
    ("<h3>Pay range</h3><p>$24 - $30</p>", "yes"),
    # Only a line that is nothing but a pay heading is read with the line under it.
    ("<p>The salary range for Redwood City, CA:</p><ul><li>Director: $265,400 - $340,200</li></ul>", "unknown"),
    ("<p>Senior analyst: $125,000 – $145,000 a year</p>", "yes"),
    ("<p>Tuition is $9,000 a year</p>", "unknown"),
    ("<p>Annual company retreat</p><p>$1,500 learning budget</p>", "unknown"),
])
def test_a_pay_heading_counts_with_the_line_under_it(html, expected):
    assert classify_paid("Analyst", html_to_text(html)) == expected


# ------------------------------------------------- questions are not offers

@pytest.mark.parametrize("text,expected", [
    ("Is visa sponsorship available? No, not at this time.", "no"),
    ("Is visa sponsorship available for this role?", "unknown"),
    ("Do you want visa sponsorship? Yes", "unknown"),
    ("Do you seek visa support? Yes", "unknown"),
    ("Is visa sponsorship important to you? Yes", "unknown"),
    ("Is visa sponsorship a must for you? Yes", "unknown"),
    ("Do you plan to apply for visa sponsorship? Yes", "unknown"),
    ("Visa sponsorship?\nYes\nNo", "unknown"),
    ("Visa sponsorship?\n- Yes\n- No", "unknown"),
    ("Does Astera offer relocation and/or visa support? Yes.", "yes"),
    ("Do you offer visa support? Yes.", "yes"),
])
def test_only_an_employer_side_question_answered_counts(rules, text, expected):
    assert classify_sponsorship(text, rules)[0] == expected


@pytest.mark.parametrize("text", [
    "Do you offer visa sponsorship? Not currently.",
    "Is visa sponsorship available? No, except for senior roles.",
    "Can we sponsor your visa? Yes",
    "Will you sponsor my visa? Yes",
])
def test_more_questions_that_are_not_an_offer(rules, text):
    assert classify_sponsorship(text, rules)[0] == "unknown"


# ------------------------------------------------------- prices are not pay

@pytest.mark.parametrize("text,expected", [
    ("The product costs $99/year.", "unknown"),
    ("Subscription is $10/year.", "unknown"),
    ("Tuition is $20,000/year.", "unknown"),
    ("Our customers pay $20/month.", "unknown"),
    ("Our budget is $2,000 per year for books.", "unknown"),
    ("$65,000/year", "yes"),
    ("Pays $20/hr.", "yes"),
    ("The salary is funded by a grant: $60,000 per year.", "yes"),
])
def test_price_context_cancels_weak_pay_wording(text, expected):
    assert classify_paid("Coordinator", text) == expected


# ------------------------------------------- remote, hybrid, on-site badge
# Order: the provider's workplace type, then the location, then a clear
# statement about the role in the description. Incidental words decide nothing.

@pytest.mark.parametrize("loc,text,expected", [
    # The reviewer's real cards: the location says Remote, an incidental word said hybrid.
    ("United States - Remote", "We are building hybrid care delivery for patients.", "remote"),
    ("Remote US", "Experience with hybrid tables and lakehouse formats.", "remote"),
    ("Remote USA", "This is a hybrid seller-operator role for our growth team.", "remote"),
    ("Remote (USA)", "This is a hybrid role — deeper SQL than a typical analyst.", "remote"),
    ("Boston, MA - Remote; New York, NY - Remote",
     "A team in Tel Aviv operating in a flexible hybrid model.", "remote"),
    ("United States - Remote", "The company offers a hybrid work model for most positions.", "remote"),
    # The provider's line wins over every other word.
    ("Boston, MA", "Workplace type: Remote.\nOur hybrid team meets in person quarterly.", "remote"),
    ("Remote - US", "Workplace type: Hybrid.\nWork from our Boston office.", "unknown"),  # they disagree
    ("", "Workplace type: OnSite.\nThis is a fully remote position.", "onsite"),
    ("", "Workplace type: onsite.", "onsite"),
    ("", "Workplace type: On-site.", "onsite"),
    ("Remote - Worldwide", "Workplace type: Remote.", "remote_global"),
    # The location decides when the provider is silent.
    ("Remote, USA", "Experience with hybrid cloud infrastructure.", "remote"),
    ("Boston, MA - Hybrid", "This is a fully remote position.", "hybrid"),
    ("Boston, MA - Hybrid; United States - Remote", "", "unknown"),
    # The description decides only through a clear statement about the role.
    ("Boston, MA", "This is a hybrid role, three days in the office.", "hybrid"),
    ("Boston, MA", "Experience with remote sensing.", "unknown"),
    ("Boston, MA", "Experience with remote monitoring devices.", "unknown"),
    ("Boston, MA", "Hybrid cloud experience is a plus.", "unknown"),
    ("Boston, MA", "Occasional on-site visits to customers.", "unknown"),
    ("Boston, MA", "We also have in-person office hubs available.", "unknown"),
    ("Boston, MA", "You will spend real time onsite in clinics.", "unknown"),
    ("Boston, MA", "We value progress in office productivity.", "unknown"),
    ("Boston, MA", "We hold in-person events and onsites twice a year.", "unknown"),
    ("Boston, MA", "This role is on-site five days a week.", "onsite"),
    ("Boston, MA", "This position is fully remote; work from anywhere.", "remote_global"),
    ("Boston, MA", "This position is fully remote; work from anywhere in the US.", "remote"),
    ("Remote - US", "Work from anywhere.", "remote"),
    ("Boston, MA", "This is not a fully remote role.", "unknown"),
    ("Philadelphia, PA", "We operate on a hybrid model with in-office work required three days a week.", "hybrid"),
    ("Boston, MA", "This position will require at least 1 day per week in office in Boston.", "hybrid"),
    ("Palo Alto, CA", "Work onsite in our Palo Alto office 5 days per week.", "onsite"),
    ("Hyderabad, India", "This job requires daily onsite work at our headquarters.", "onsite"),
    ("Boston, MA", "We hold a 3 day onsite twice a year.", "unknown"),
    ("NYC", "This is a full-time, hybrid position within our NYC office.", "hybrid"),
    ("NY office", "In this hybrid role, you'll have a defined work location.", "hybrid"),
])
def test_remote_precedence(loc, text, expected):
    assert classify_remote(loc, text) == expected


# ------------------------------------- a foreign city with a two-letter code

@pytest.mark.parametrize("loc,expected", [
    ("Toronto, CA", ("CA", ("CA",))),
    ("Vancouver, CA", ("CA", ("CA",))),
    ("Tel Aviv, IL", ("OTHER", ("OTHER",))),
    ("Amsterdam, NL", ("OTHER", ("OTHER",))),
    ("Bangalore, IN", ("OTHER", ("OTHER",))),
    ("Berlin, DE", ("OTHER", ("OTHER",))),
    ("Lima, PE", ("OTHER", ("OTHER",))),
    ("San Francisco, CA", ("US", ("US",))),
    ("Chicago, IL", ("US", ("US",))),
    ("Indianapolis, IN", ("US", ("US",))),
    ("Cambridge, MA", ("US", ("US",))),
    ("Birmingham, AL", ("US", ("US",))),
    ("Paris, TX", ("US", ("US",))),
    ("St. John's, NL", ("CA", ("CA",))),
])
def test_city_with_a_colliding_country_code(rules, loc, expected):
    assert classify_region(loc, None, rules) == expected


def test_vancouver_ca_is_canada_even_for_a_us_employer(rules):
    assert classify_region("Vancouver, CA", "US", rules) == ("CA", ("CA",))
