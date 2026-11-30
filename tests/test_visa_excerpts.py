"""The visa quotation against real excerpts from public job postings.

The labels (yes, no, unknown) were written by hand when the board still gave
sponsorship verdicts; they stay in the fixture as a record. Since 2026-11-30
the board quotes instead of judging, so the test asks only what is quoted:
an excerpt labelled yes or no is about visas by definition and must be
quoted; equal-opportunity and E-Verify boilerplate must not be. How many
"unknown" excerpts are quoted is printed, not asserted: those are the reader's
to judge.
"""

import re
from collections import Counter
from pathlib import Path

import pytest
import yaml

from morning_board.classify import classify_visa

FIXTURE = Path(__file__).parent / "fixtures" / "classifiers" / "sponsorship.yaml"
KEYS = {"text", "label", "source_url", "captured", "employer"}
LABELS = {"yes", "no", "unknown"}
MINIMUM = {"yes": 2, "no": 8, "unknown": 8}
# Wording that marks an excerpt as equal-opportunity or E-Verify boilerplate,
# chosen by reading the fixture, independent of config/visa.yaml.
BOILERPLATE = ("equal opportunity", "equal employment opportunity", "e-verify", "nondiscrimination",
               "without discrimination", "regardless of race")


@pytest.fixture(scope="module")
def entries():
    return yaml.safe_load(FIXTURE.read_text(encoding="utf-8"))


def quotes(entry, rules):
    return classify_visa(entry["text"], rules)[0]


def test_fixture_set_is_big_enough(entries):
    counts = Counter(e["label"] for e in entries)
    assert len(entries) >= 40
    short = {label: counts[label] for label, n in MINIMUM.items() if counts[label] < n}
    assert not short, f"too few of some label: {short}"
    assert len({e["employer"] for e in entries}) >= 15
    assert max(Counter(e["employer"] for e in entries).values()) <= 4


def test_every_entry_is_well_formed(entries):
    for e in entries:
        assert set(e) == KEYS, e
        assert all(isinstance(e[k], str) and e[k].strip() for k in KEYS), e
        assert e["label"] in LABELS, e
        assert e["source_url"].startswith("https://"), e
    texts = [e["text"] for e in entries]
    assert len(set(texts)) == len(texts), "duplicate excerpt texts"


def test_every_yes_and_no_excerpt_is_quoted(entries, rules):
    missed = [e["text"] for e in entries if e["label"] in ("yes", "no") and not quotes(e, rules)]
    assert missed == [], "not quoted although about visas:\n" + "\n".join(missed)


def test_boilerplate_is_never_quoted(entries, rules):
    boilerplate = [e for e in entries if any(b in e["text"].casefold() for b in BOILERPLATE)]
    assert len(boilerplate) >= 5  # the fixture holds this many; a smaller count means the markers broke
    quoted = [e["text"] for e in boilerplate if quotes(e, rules)]
    assert quoted == [], "boilerplate quoted:\n" + "\n".join(quoted)


def test_every_quote_is_the_excerpt_s_own_words(entries, rules):
    for e in entries:
        body = re.sub(r"\s+", " ", e["text"]).strip()
        for q in quotes(e, rules):
            assert (q[:-1] if q.endswith("…") and len(q) == 241 else q) in body, (q, e["text"])


def test_report_how_many_unknown_excerpts_are_quoted(entries, rules, capsys):
    unknown = [e for e in entries if e["label"] == "unknown"]
    quoted = [e for e in unknown if quotes(e, rules)]
    with capsys.disabled():
        print(f"\n{len(quoted)} of {len(unknown)} excerpts labelled unknown are quoted")
