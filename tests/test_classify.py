import dataclasses

import pytest

from morning_board.classify import (
    classify_item,
    classify_pay,
    classify_region,
    classify_remote,
    classify_visa,
    load_rules,
)
from morning_board.models import ConfigError, Employer
from conftest import assert_quoted_from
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
    # Since 2026-11-30 the description never decides the arrangement.
    ("Boston, MA", "Hybrid, 3 days in office", "unknown"), ("Boston, MA", "This role is on-site.", "unknown"),
    ("Boston, MA", "", "unknown"),
])
def test_remote(loc, text, expected):
    assert classify_remote(loc, text) == expected


@pytest.mark.parametrize("loc,text,expected", [
    ("Boston, MA", "This is a fully remote position.", "unknown"),
    ("Boston, MA", "We study remote sensing of forests.", "unknown"),
    ("Remote", "Occasional on-site visits.", "remote"),
    ("Boston, MA", "Remote-first. In-office days are optional.", "unknown"),
])
def test_remote_more(loc, text, expected):
    assert classify_remote(loc, text) == expected


def test_the_provider_setting_counts_only_as_the_first_line():
    assert classify_remote("Boston, MA", "Workplace type: Remote.\nBody") == "remote"
    assert classify_remote("Boston, MA", "Our policy.\nWorkplace type: Remote.") == "unknown"


# ------------------------------------------------------------------ visa
# A sentence about visas is quoted as written; nothing is concluded from it.

@pytest.mark.parametrize("text,quoted,mentions", [
    ("Visa sponsorship is available for this position.", True, ()),
    ("We are unable to sponsor visas for this role.", True, ()),
    ("Must be authorized to work in the United States without sponsorship.", True, ()),
    ("This position is not eligible for H-1B sponsorship.", True, ("H-1B",)),
    ("Relocation assistance is provided.", False, ()),
    ("J-1 scholars are welcome to apply.", True, ("J-1",)),
    ("", False, ()),
    ("We do not sponsor visas.", True, ()),
    ("Sorry, we can't sponsor work visas.", True, ()),
    ("No visa sponsorship offered.", True, ()),
    ("Visa sponsorship is not available.", True, ()),
    ("Visa sponsorship: not available.", True, ()),
    ("Visa sponsorship is unavailable for this role.", True, ()),
    ("Candidates requiring visa sponsorship need not apply.", True, ()),
    # A bare "sponsorship" with no visa, work, employment or relocation word
    # beside it is not quoted, even when the reader could guess its meaning.
    ("Applicants who need sponsorship will not be considered.", False, ()),
    ("Must be authorized to work in the United States.", True, ()),
    ("We sponsor a seminar series and the annual lab retreat.", False, ()),
    ("Sponsorship available for conference attendees.", False, ()),
    ("Our lab is sponsored by the NIH.", False, ()),
    ("Corporate sponsorship of student travel is available.", False, ()),
    ("Open to international candidates; we welcome applicants worldwide.", False, ()),
    ("Visa sponsorship is not available unless you are exceptional.", True, ()),
    ("We will sponsor work visas for qualified candidates.", True, ()),
    ("Visa sponsorship is available for some roles but not this one.", True, ()),
    ("Applicants on an h1b or H-1B transfer are welcome.", True, ("H-1B",)),
    ("We accept J1 and j-1 scholars.", True, ("J-1",)),
    ("Eligible for TN status under USMCA.", True, ("TN",)),
    ("Based in Nashville, TN. Join a great team.", False, ()),
    ("F-1 OPT and STEM OPT candidates may apply.", True, ("OPT",)),
    ("You may opt to work from the lab.", False, ()),
    ("OPT-OUT of emails anytime.", False, ()),
    ("H-1B, J-1, TN visa and OPT/CPT are discussed.", True, ("H-1B", "J-1", "TN", "OPT")),
    ("Do you need visa sponsorship? Yes.", True, ()),
    ("Visa sponsorship", True, ()),
    ("We hold an E-3 and O-1 information session.", True, ()),
    ("Immigration support is provided.", True, ()),
    ("비자 지원 가능", True, ()),
])
def test_visa_quotes(rules, text, quoted, mentions):
    quotes, found, more = classify_visa(text, rules)
    assert (bool(quotes), found, more) == (quoted, mentions, 0)
    if quoted:
        assert quotes == (text,)


def test_a_quote_is_one_sentence_and_nothing_is_joined(rules):
    assert classify_visa("We sponsor H-1B visas. Contract roles are not eligible for sponsorship.", rules)[0] == (
        "We sponsor H-1B visas. …",)  # marked: the line goes on
    assert classify_visa("Visa sponsorship is available\nonly for senior roles", rules)[0] == (
        "Visa sponsorship is available",)


def test_e_g_and_i_e_do_not_end_a_sentence(rules):
    # Found in the live run of 2026-11-30: a quote was cut at "(e.g.".
    text = ("Please note that all applicants must be authorized to work in the United States for any employer "
            "as we are unable to sponsor work visas or permits (e.g. F-1 OPT, H1-B) at this time.")
    assert classify_visa(text, rules)[0] == (text,)
    assert classify_visa("We sponsor visas, i.e. H-1B ones. Next.", rules)[0] == ("We sponsor visas, i.e. H-1B ones. …",)


# The splitter may only err toward a longer quote: a boundary needs ". " or "! "
# before an uppercase letter, after an ordinary lowercase word, with every
# bracket closed. A capitalised word, an initialism, a number or one letter
# never ends a sentence.
@pytest.mark.parametrize("text", [
    "Must be authorized to work in the U.S. without sponsorship.",
    "We will sponsor visas for candidates in the U.S. Only senior roles.",
    "We sponsor visas for Ph.D. Students only.",
    "Visa sponsorship is available approx. Two months after start.",
    "Candidates with St. Louis work authorization only.",
    "Visa sponsorship is available from Dr. Smith's lab and Acme Inc. Teams.",
    "We sponsor H-1B visas for Section A. Other sections are not covered.",
    "Visa sponsorship is offered from 2027. New hires qualify.",
    "Visa sponsorship is available! except for contractors.",
    "비자 지원이 가능합니다. 단, 정규직만 해당됩니다.",
    "We sponsor visas for staff at our Mt. Sinai site only.",
    "We sponsor visas for the Univ. Hospital campus only.",
    "Visa sponsorship is offered (see the handbook. Section 4 applies) to staff.",
    "Visa sponsorship for staff, incl. Postdocs, is available.",
    "We sponsor visas for researchers (cf. Appendix B) only.",
])
def test_a_doubtful_boundary_stays_joined(rules, text):
    assert classify_visa(text, rules)[0] == (text,)


@pytest.mark.parametrize("text,first", [
    ("Visa sponsorship is available. Contract roles are excluded.", "Visa sponsorship is available."),
    ("Visa sponsorship is available! Except for contract roles.", "Visa sponsorship is available!"),
    ('We sponsor visas. "Others" may apply.', "We sponsor visas."),
    ("We sponsor visas. (Contractors excluded.)", "We sponsor visas."),
    ("Visa sponsorship is not available for this role (incl. H-1B transfers). We hire globally.",
     "Visa sponsorship is not available for this role (incl. H-1B transfers)."),
    ('We sponsor visas for "senior roles." Others apply too.', 'We sponsor visas for "senior roles."'),
])
def test_a_certain_boundary_ends_a_quote(rules, text, first):
    assert classify_visa(text, rules)[0][0] == first + " …"  # the line goes on, so the quote is marked


@pytest.mark.parametrize("text,quotes", [
    ("We sponsor visas, esp. H-1B for postdocs in our lab.", ("We sponsor visas, esp. …", "… H-1B for postdocs in our lab.")),
    ("Contractors are excluded. We sponsor visas.", ("… We sponsor visas.",)),
    ("Contractors are excluded. We sponsor visas. Apply now.", ("… We sponsor visas. …",)),
    ("Benefits\n- We sponsor visas.\n- Relocation help", ("We sponsor visas.",)),  # a whole bullet: no mark
])
def test_a_quote_is_marked_wherever_its_line_goes_on(rules, text, quotes):
    # Fix round 3: no list of abbreviations is ever complete, so a wrong guess about a
    # sentence's end may only give a shorter quote that says so.
    assert classify_visa(text, rules)[0] == quotes


def test_a_slot_the_window_cannot_fill_goes_to_the_next_sentence_and_is_counted(rules):
    text = "Visa-" + "x" * 300 + ". Visa help. Visa also. Visa three."
    assert classify_visa(text, rules) == (("… Visa also. …", "… Visa three."), (), 1)


def test_quotes_order_and_what_is_left_out_is_counted(rules):
    text = ("Applicants must be authorized to work in this country. Visa questions are welcome. "
            "We sponsor H-1B visas. We sponsor H-1B visas. Our visa team is small.")
    # sponsor with a visa term, then visa, then other terms; the duplicate is dropped before counting.
    # (The text says "this country.": after "US." or "States." no sentence ends, since the word is not lowercase.)
    assert classify_visa(text, rules)[0::2] == (("… We sponsor H-1B visas. …", "… Visa questions are welcome. …"), 2)
    assert classify_visa("Applicants must be authorized to work. A work permit is needed.", rules)[0::2] == (
        ("Applicants must be authorized to work. …", "… A work permit is needed."), 0)


def test_sponsor_with_only_a_context_word_comes_last(rules):
    text = "We sponsor relocation for office work. A work permit is needed. We sponsor the work retreat."
    assert classify_visa(text, rules)[0::2] == (
        ("… A work permit is needed. …", "We sponsor relocation for office work. …"), 0)  # rank 4 is never counted


def test_boilerplate_shaped_visa_sentences_wait_behind_real_ones(rules):
    text = ("We are an equal opportunity employer and do not discriminate based on visa status. "
            "All applicants are considered regardless of visa status. "
            "Applicants must be authorized to work in the United States.")
    assert classify_visa(text, rules)[0::2] == ((
        "… Applicants must be authorized to work in the United States.",
        "We are an equal opportunity employer and do not discriminate based on visa status. …"), 1)


def test_a_quote_is_collapsed_unbulleted_and_cut_at_whitespace(rules):
    assert classify_visa("Benefits\n  •   Visa   sponsorship\tavailable  \n", rules)[0] == (
        "Visa sponsorship available",)
    long = "Visa sponsorship is available " + "and so on " * 40
    (quote,) = classify_visa(long, rules)[0]
    assert len(quote) <= 242 and quote.endswith(" on …") and long.startswith(quote[:-2])
    digits = "Visa sponsorship applies to codes " + "1234567890" * 30
    (quote,) = classify_visa(digits, rules)[0]
    assert quote == "Visa sponsorship applies to codes …"  # never inside a number


def test_a_long_unit_is_a_window_around_the_wording_that_matched(rules):
    padding = " ".join(f"word{n}" for n in range(60))
    end = f"{padding} We are unable to sponsor visas for this role."
    (quote,) = classify_visa(end, rules)[0]
    assert quote.startswith("… ") and quote.endswith("We are unable to sponsor visas for this role.")
    assert len(quote) <= 242 and quote[2:] in end and end[end.index(quote[2:]) - 1] == " "
    middle = f"{padding} we cannot sponsor visas here {padding}"
    (quote,) = classify_visa(middle, rules)[0]
    assert quote.startswith("… ") and quote.endswith(" …") and "we cannot sponsor visas here" in quote
    assert len(quote) <= 244 and quote[2:-2] in middle


def test_a_unit_that_cannot_be_cut_on_whitespace_gives_no_quote(rules):
    assert classify_visa("Visa-" + "x" * 300, rules)[0] == ()  # matches, but no space to cut on


@pytest.mark.parametrize("text", [
    "We are an equal opportunity employer and consider applicants regardless of immigration status.",
    "We use E-Verify to confirm work authorization.",
    "We do not discriminate on the basis of citizenship or immigration status.",
    "Immigration status is a protected characteristic under local law.",
])
def test_boilerplate_is_not_quoted(rules, text):
    assert classify_visa(text, rules)[0] == ()


@pytest.mark.parametrize("text", [
    "Employment decisions are made without regard to visa status.",
    "We sponsor work visas regardless of nationality.",
    "We participate in E-Verify and cannot sponsor visas.",
    "Visa sponsorship is not available, regardless of circumstances.",
])
def test_boilerplate_words_never_hide_a_visa_sentence(rules, text):
    assert classify_visa(text, rules)[0] == (text,)


@pytest.mark.parametrize("hyphen", ["-", "\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "\u2015", "\u2212"])
def test_every_term_and_visa_type_reads_through_any_hyphen(rules, hyphen):
    text = f"We offer H{hyphen}1B and J{hyphen}1 sponsorship."
    assert classify_visa(text, rules)[:2] == ((text,), ("H-1B", "J-1"))
    for other, mentions in ((f"Canadians may work here on TN{hyphen}1 status.", ("TN",)),
                            (f"We support E{hyphen}3 and O{hyphen}1 petitions.", ())):
        assert classify_visa(other, rules)[:2] == ((other,), mentions)  # the quote keeps the posting's own hyphen


# ------------------------------------------------------------------- pay
# Pay is quoted from the employer's pay field or a pay line, never inferred.
# Nothing hides a job as unpaid, not even its title (fix round 2); a sentence
# where "unpaid" stands with a role word is quoted for the reader instead.

@pytest.mark.parametrize("title,text,quote", [
    ("Research Intern", "This is an unpaid internship.", "This is an unpaid internship."),
    ("Unpaid Research Intern", "", ""),
    ("Research Intern (unpaid)", "Join the lab.", ""),
    ("무급 인턴", "", ""),
    ("Unpaid Claims Specialist", "Salary: $55,000 - $65,000 per year", "$55,000 - $65,000 per year"),
    ("Lab Volunteer", "Volunteer position in our lab.", ""),
    ("Research Technician", "Pay range: $24.50 - $31.00 per hour", "$24.50 - $31.00 per hour"),
    ("Research Technician", "Benefits include unpaid leave of absence.", ""),
    ("Research Technician", "", ""),
    ("Assistant", "Work without compensation for the first month.", ""),
    ("Analyst", "The company raised $50 million in funding.", ""),
    ("Intern", "Unpaid internship, with a $500 stipend.", "Unpaid internship, with a $500 stipend."),
    ("Intern", "Join us.\nThis is unpaid. Really unpaid.", ""),
    ("Intern", "We offer unpaid fellowships to students.", "We offer unpaid fellowships to students."),
    ("Intern", "The volunteer program is unpaid.", "The volunteer program is unpaid."),
    ("Intern", "무급 근무입니다.", "무급 근무입니다."),
])
def test_nothing_hides_a_job_and_the_unpaid_sentence_needs_a_role_word(title, text, quote):
    assert classify_pay(text) == ("unknown", quote)


@pytest.mark.parametrize("text,quote", [
    ("Pay range: $24.50 - $31.00 per hour", "$24.50 - $31.00 per hour"),
    ("Salary 60,000 USD per year.", "60,000 USD per year."),
    ("Salary range: $150,000 - 185,000 per year, depending on experience",
     "$150,000 - 185,000 per year, depending on experience"),
    ("Base pay range:\n\n£40,000 to £48,000 annually", "£40,000 to £48,000 annually"),
    ("Hourly range: $22/hr - $26/hr", "$22/hr - $26/hr"),
    ("COMPENSATION: $120,000-$150,000 USD", "$120,000-$150,000 USD"),
    ("Pay: $20 per hour", "$20 per hour"),
    ("Salary: competitive", ""),
    ("Pay transparency: the range for this role is $90,000 - $110,000.", ""),
    ("Pay $40 for the background check.", ""),
    ("월급 300만원", ""),
    ("Coordinator wanted. A $50 registration fee applies.", ""),
    ("Relocation bonus of $5,000.", ""),
    ("The annual salary is $62,000.", ""),
    ("Stipend: $2,500 per month.", ""),
    ("Pays $20/hr.", ""),
])
def test_pay_quote(text, quote):
    assert classify_pay(text) == ("unknown", quote)


def cut_at_a_space(quote: str, source: str) -> bool:
    """A cut quote: at most 242 characters, ending in " …", its head a prefix of
    the source that stops just before a space."""
    head = quote[:-2]
    return (quote.endswith(" …") and len(quote) <= 242 and source.startswith(head)
            and source[len(head)] == " " and not head.endswith(" "))


def test_the_employer_s_pay_field_comes_first_and_is_quoted_verbatim():
    text = "Body\nSalary: $1 - $2 per hour\nPay (from the employer's pay field): $100K – $120K • Offers Equity"
    assert classify_pay(text) == ("unknown", "$100K – $120K • Offers Equity")
    long = "Pay (from the employer's pay field): " + "The range is wide. " * 20
    quote = classify_pay(long)[1]
    assert cut_at_a_space(quote, long[len("Pay (from the employer's pay field): "):])


def test_a_long_pay_line_is_cut_only_at_its_end_and_at_a_space():
    # The amount opens the unit, so the window starts there (fix round 2: no first-sentence step).
    first = "Salary: $90,000 - $110,000 per year. " + "The range depends on the level and the location. " * 6
    quote = classify_pay(first)[1]
    assert quote.startswith("$90,000 - $110,000 per year. The range") and cut_at_a_space(quote, first[8:])
    assert classify_pay("Pay: $" + "1" * 300)[1] == ""  # the amount alone is too long to quote
    long = "Salary: $90,000 - $110,000 " + "depending on the scope of the role " * 10
    quote = classify_pay(long)[1]
    assert cut_at_a_space(quote, long[len("Salary: "):])


DENIAL = "We are unable to sponsor visas for this role."


def _employer(**kw):
    values = dict(name="Acme", type="company", system="greenhouse", slug="acme",
                  careers_url="https://example.org/careers", region="US")
    values.update(kw)
    return Employer(**values)


def test_item_us_job_quotes_the_denial(rules, make_item):
    item = make_item(location_raw="Boston, MA", description_text=DENIAL)
    out = classify_item(item, _employer(), rules)
    assert (out.region, out.eligible_regions) == ("US", ("US",))
    assert (out.visa_quotes, out.visa_mentions, out.visa_more) == ((DENIAL,), (), 0)
    assert item.visa_quotes == ()  # the original is untouched
    more = classify_item(make_item(location_raw="Boston, MA", description_text=f"{DENIAL} {DENIAL[:-1]} now. "
                                   "We sponsor no visas."), _employer(), rules)
    assert more.visa_more == 1


def test_item_kr_job_gets_no_visa_quote(rules, make_item):
    item = make_item(location_raw="Seoul, South Korea", description_text=DENIAL)
    out = classify_item(item, _employer(region="KR"), rules)
    assert out.region == "KR"
    assert (out.visa_quotes, out.visa_more) == ((), 0)


def test_item_non_job_gets_no_visa_quote(rules, make_item):
    item = make_item(kind="opportunity", location_raw="Boston, MA", description_text=DENIAL)
    out = classify_item(item, None, rules)
    assert (out.visa_quotes, out.visa_mentions) == ((), ())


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


def test_item_sets_remote_and_pay(rules, make_item):
    item = make_item(location_raw="Remote - Worldwide", description_text="Pay: $30 per hour.")
    out = classify_item(item, None, rules)
    assert (out.region, out.remote, out.paid, out.pay_quote) == ("GLOBAL", "remote_global", "unknown", "$30 per hour.")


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
    path.write_text(path.read_text(encoding="utf-8").replace("\nquote_terms:", "\nquote_terms:\n  - '(unclosed'", 1), encoding="utf-8")
    with pytest.raises(ConfigError, match="visa.yaml"):
        load_rules(tmp_path)


# ------------------------------------------- lists: one item is one sentence
# Real postings are mostly lists. Each list item is its own sentence, so a
# "same sentence" rule never joins two neighbouring bullets.

def bullets(*items):
    return html_to_text("<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>")


def test_two_bullets_are_two_sentences(rules):
    text = bullets("We sponsor team offsites and conference travel",
                   "Visa and relocation questions are handled case by case")
    assert classify_visa(text, rules)[0] == ("Visa and relocation questions are handled case by case",)


def test_one_bullet_alone_is_quoted(rules):
    text = bullets("Visa sponsorship is available for this role", "Health insurance")
    assert classify_visa(text, rules)[0] == ("Visa sponsorship is available for this role",)


def test_a_line_that_runs_on_is_quoted_as_far_as_its_line(rules):
    # Nothing is joined: the reader sees the line as written and opens the posting for the rest.
    assert classify_visa("Visa sponsorship is available:\n- Senior roles only", rules)[0] == (
        "Visa sponsorship is available:",)
    text = html_to_text("<p>We are able to sponsor work visas</p><p>(not available for interns)</p>")
    assert classify_visa(text, rules)[0] == ("We are able to sponsor work visas",)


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
def test_two_bullets_never_make_a_pay_quote(text):
    assert classify_pay(text) == ("unknown", "")


def test_one_bullet_alone_can_state_pay():
    text = bullets("Health cover", "Salary: $60,000 - $70,000", "Annual retreat")
    assert classify_pay(text) == ("unknown", "$60,000 - $70,000")


@pytest.mark.parametrize("html,expected", [
    ("<p><strong>Base salary range</strong></p><p>$120,000 - $150,000 USD</p>", "$120,000 - $150,000 USD"),
    ("<h3>Pay range</h3><p>$24 - $30</p>", "$24 - $30"),
    # Only a line that starts with a pay heading counts.
    ("<p>The salary range for Redwood City, CA:</p><ul><li>Director: $265,400 - $340,200</li></ul>", ""),
    ("<p>Senior analyst: $125,000 – $145,000 a year</p>", ""),
    ("<p>Tuition is $9,000 a year</p>", ""),
    ("<p>Annual company retreat</p><p>$1,500 learning budget</p>", ""),
])
def test_a_pay_heading_counts_with_the_line_under_it(html, expected):
    assert classify_pay(html_to_text(html)) == ("unknown", expected)


# ------------------------------------------- remote, hybrid, on-site badge
# The provider's workplace setting and the location line decide; since
# 2026-11-30 the description never does, so every case that a statement in
# the prose once decided is now unknown.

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
    # The description never decides.
    ("Boston, MA", "This is a hybrid role, three days in the office.", "unknown"),
    ("Boston, MA", "Experience with remote sensing.", "unknown"),
    ("Boston, MA", "Experience with remote monitoring devices.", "unknown"),
    ("Boston, MA", "Hybrid cloud experience is a plus.", "unknown"),
    ("Boston, MA", "Occasional on-site visits to customers.", "unknown"),
    ("Boston, MA", "We also have in-person office hubs available.", "unknown"),
    ("Boston, MA", "You will spend real time onsite in clinics.", "unknown"),
    ("Boston, MA", "We value progress in office productivity.", "unknown"),
    ("Boston, MA", "We hold in-person events and onsites twice a year.", "unknown"),
    ("Boston, MA", "This role is on-site five days a week.", "unknown"),
    ("Boston, MA", "This position is fully remote; work from anywhere.", "unknown"),
    ("Boston, MA", "This position is fully remote; work from anywhere in the US.", "unknown"),
    ("Remote - US", "Work from anywhere.", "remote"),
    ("Boston, MA", "This is not a fully remote role.", "unknown"),
    ("Philadelphia, PA", "We operate on a hybrid model with in-office work required three days a week.", "unknown"),
    ("Boston, MA", "This position will require at least 1 day per week in office in Boston.", "unknown"),
    ("Palo Alto, CA", "Work onsite in our Palo Alto office 5 days per week.", "unknown"),
    ("Hyderabad, India", "This job requires daily onsite work at our headquarters.", "unknown"),
    ("Boston, MA", "We hold a 3 day onsite twice a year.", "unknown"),
    ("NYC", "This is a full-time, hybrid position within our NYC office.", "unknown"),
    ("NY office", "In this hybrid role, you'll have a defined work location.", "unknown"),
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


# ------------------------------------- a bullet inside a line is ordinary text

def test_an_inline_bullet_does_not_end_a_quote(rules):
    text = "We sponsor visas • not for contractors"
    quotes, _, _ = classify_visa(text, rules)
    assert quotes == (text,)
    assert_quoted_from(quotes[0], text)


def test_a_pay_line_runs_past_an_inline_bullet(rules):
    text = "Compensation: $150K – $200K • Offers Equity"
    assert classify_pay(text) == ("unknown", "$150K – $200K • Offers Equity")
    assert_quoted_from(classify_pay(text)[1], text, after_heading=True)
    # A benefit word in the amount's own item still cancels the line.
    assert classify_pay("Compensation: $80,000 - $95,000 plus equity • Offers Equity") == ("unknown", "")


def test_a_bullet_that_opens_a_line_is_still_a_list_mark(rules):
    quotes, _, _ = classify_visa("Benefits\n• We sponsor visas.\n• Free lunch", rules)
    assert quotes == ("We sponsor visas.",)


def test_the_quote_helper_catches_a_quote_cut_at_an_inline_bullet():
    with pytest.raises(AssertionError, match="unmarked"):
        assert_quoted_from("We sponsor visas", "We sponsor visas • not for contractors")
    with pytest.raises(AssertionError, match="unmarked"):  # a run of letters is not a pay heading
        assert_quoted_from("$150K", "The base is $150K", after_heading=True)
    assert_quoted_from("$150K", "Base salary: $150K", after_heading=True)


# ------------------------------------- the splitter is linear

def test_one_long_line_of_false_sentence_ends_is_fast(rules):
    import time

    text = "Dr. Smith. " * (200_000 // len("Dr. Smith. "))
    assert len(text) >= 199_990
    started = time.perf_counter()
    classify_visa(text, rules)
    classify_pay(text)
    assert time.perf_counter() - started < 5.0


# ------------------------------------- "global" only when it is the place itself

@pytest.mark.parametrize("loc,text,expected", [
    ("Remote - Global", "", "remote_global"),
    ("Remote - Worldwide", "", "remote_global"),
    ("Remote (Anywhere)", "", "remote_global"),
    ("Worldwide", "Workplace type: Remote.", "remote_global"),
    ("Anywhere", "Workplace type: Remote.", "remote_global"),
    ("Global", "Workplace type: Remote.", "remote_global"),
    ("Global Health Center, Boston", "Workplace type: Remote.", "remote"),
    ("Remote - Global Health Center, Boston", "", "remote"),
    ("Remote - Anywhere in the US", "", "remote"),
    ("Global Health Center, Boston", "", "unknown"),
])
def test_remote_global_only_when_the_place_is_worldwide(loc, text, expected):
    assert classify_remote(loc, text) == expected


# ------------------------------------- more Canadian places with ", CA"

@pytest.mark.parametrize("loc,expected", [
    ("Victoria, CA", ("UNKNOWN", ("CA", "US"))),  # Victoria, BC or Victoria, California
    ("London, CA", ("UNKNOWN", ("CA", "US"))),
    ("Guelph, CA", ("CA", ("CA",))),
])
def test_more_canadian_cities_with_a_bare_ca(rules, loc, expected):
    assert classify_region(loc, None, rules) == expected


def test_a_code_city_entry_needs_its_code_listed_as_an_abbreviation(tmp_path, repo_root):
    _copy_config(repo_root, tmp_path)
    path = tmp_path / "config" / "regions.yaml"
    path.write_text(path.read_text(encoding="utf-8").replace(
        "\ncode_cities:\n", "\ncode_cities:\n  ZQ:\n    region: OTHER\n    cities: [zqtown]\n    either: [zqville]\n", 1),
        encoding="utf-8")
    with pytest.raises(ConfigError, match="regions.yaml.*ZQ"):
        load_rules(tmp_path)
