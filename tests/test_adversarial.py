"""The standing corpus: every sentence a reviewer used to break a label rule,
run through the real extraction with the real rules.

See tests/fixtures/classifiers/adversarial.yaml. Since 2026-11-30 the board
quotes what a posting says about visas and pay; this table pins what is
quoted, and that a quote is the posting's own words.
"""

import re
from pathlib import Path

import pytest
import yaml

from morning_board.classify import classify_pay, classify_region, classify_remote, classify_visa

CORPUS = yaml.safe_load((Path(__file__).parent / "fixtures" / "classifiers" / "adversarial.yaml")
                        .read_text(encoding="utf-8"))
LISTS = ("visa", "pay", "remote", "region")


def entries(name):
    return [pytest.param(e, id=f"{name}-{n}") for n, e in enumerate(CORPUS[name])]


def collapsed(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def assert_quotes_are_the_posting_s_words(quotes, text):
    for q in quotes:
        assert isinstance(q, str) and q, quotes
        body = q.removeprefix("…").removesuffix("…")
        assert body in collapsed(text), f"{q!r} is not in {text!r}"


def test_the_corpus_has_its_four_lists():
    assert set(CORPUS) == set(LISTS)
    assert all(CORPUS[name] for name in LISTS)


@pytest.mark.parametrize("entry", entries("visa"))
def test_visa(entry, rules):
    result = classify_visa(entry["text"], rules)
    # No verdict of any kind: the quotes, the visa types named, and how many sentences were left out.
    assert isinstance(result, tuple) and len(result) == 3
    quotes, mentions, more = result
    assert isinstance(quotes, tuple) and isinstance(mentions, tuple) and isinstance(more, int) and more >= 0
    assert not {"yes", "no", "unknown"} & set(quotes + mentions)
    assert len(quotes) <= 2
    assert_quotes_are_the_posting_s_words(quotes, entry["text"])
    assert bool(quotes) == entry["quoted"], f"text {entry['text']!r}: quotes {quotes}"
    if "quotes" in entry:
        assert list(quotes) == entry["quotes"]
    if "contains" in entry:
        assert any(entry["contains"] in q for q in quotes), quotes
    if "mentions" in entry:
        assert list(mentions) == entry["mentions"]
    assert more == entry.get("more", 0), f"text {entry['text']!r}: more {more}"


@pytest.mark.parametrize("entry", entries("pay"))
def test_pay(entry):
    paid, quote = classify_pay(entry.get("title", ""), entry["text"])
    assert paid == entry["paid"] == "unknown", f"text {entry['text']!r}"  # nothing hides a job
    if "pay_starts" in entry:
        assert quote.startswith(entry["pay_starts"]) and quote.endswith("…") and len(quote) <= 241, quote
    else:
        assert quote == entry["pay_quote"], f"text {entry['text']!r}"
    assert_quotes_are_the_posting_s_words([quote] if quote else [], entry["text"])


@pytest.mark.parametrize("entry", entries("remote"))
def test_remote(entry):
    actual = classify_remote(entry["location"], entry["text"])
    assert actual == entry["expect"], (
        f"location {entry['location']!r}, text {entry['text']!r}: expected {entry['expect']}, got {actual}")


@pytest.mark.parametrize("entry", entries("region"))
def test_region(entry, rules):
    region, eligible = entry["expect"]
    expected = (region, tuple(eligible))
    actual = classify_region(entry["location"], entry.get("prior"), rules)
    assert actual == expected, f"location {entry['location']!r}: expected {expected}, got {actual}"


def test_a_cut_pay_quote_passes_through_the_substring_helper():
    text = "Salary: $90,000 - $110,000 " + "depending on the scope of the role and the team " * 8
    quote = classify_pay("", text)[1]
    assert quote.endswith("…") and len(quote) <= 241
    assert_quotes_are_the_posting_s_words([quote], text)
