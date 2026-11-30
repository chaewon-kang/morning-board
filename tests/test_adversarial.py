"""The standing adversarial corpus: every sentence a reviewer used to break a
label rule, run through the real classifiers with the real rules.

See tests/fixtures/classifiers/adversarial.yaml. A false "yes", "paid" or
remote value is the mistake this table exists to prevent.
"""

from pathlib import Path

import pytest
import yaml

from morning_board.classify import classify_paid, classify_region, classify_remote, classify_sponsorship

CORPUS = yaml.safe_load((Path(__file__).parent / "fixtures" / "classifiers" / "adversarial.yaml")
                        .read_text(encoding="utf-8"))
LISTS = ("sponsorship", "paid", "remote", "region")


def entries(name):
    return [pytest.param(e, id=f"{name}-{n}") for n, e in enumerate(CORPUS[name])]


def test_the_corpus_has_its_four_lists():
    assert set(CORPUS) == set(LISTS)
    assert all(CORPUS[name] for name in LISTS)


@pytest.mark.parametrize("entry", entries("sponsorship"))
def test_sponsorship(entry, rules):
    actual = classify_sponsorship(entry["text"], rules)[0]
    assert actual == entry["expect"], f"text {entry['text']!r}: expected {entry['expect']}, got {actual}"


@pytest.mark.parametrize("entry", entries("paid"))
def test_paid(entry):
    actual = classify_paid("", entry["text"])
    assert actual == entry["expect"], f"text {entry['text']!r}: expected {entry['expect']}, got {actual}"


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
