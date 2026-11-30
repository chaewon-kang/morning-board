"""The sponsorship classifier against real excerpts from public job postings.

The hard rule is that nothing labelled "no" or "unknown" may ever be predicted
"yes". The fixture holds only 2 genuine "yes" excerpts: of about 1,280 postings
from 47 employers, only one employer states plainly that it sponsors visas, and
none were invented or paraphrased to make up the number, so the minimum for
"yes" here is 2, not 8.
"""

from collections import Counter
from pathlib import Path

import pytest
import yaml

from morning_board.classify import classify_sponsorship

FIXTURE = Path(__file__).parent / "fixtures" / "classifiers" / "sponsorship.yaml"
KEYS = {"text", "label", "source_url", "captured", "employer"}
LABELS = {"yes", "no", "unknown"}
MINIMUM = {"yes": 2, "no": 8, "unknown": 8}


@pytest.fixture(scope="module")
def entries():
    return yaml.safe_load(FIXTURE.read_text(encoding="utf-8"))


def predicted(entry, rules):
    return classify_sponsorship(entry["text"], rules)[0]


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


def test_never_a_false_yes(entries, rules):
    false_yes = [
        f"{e['label']!r}: {e['text']!r}" for e in entries
        if e["label"] != "yes" and predicted(e, rules) == "yes"
    ]
    assert false_yes == [], "predicted yes for an excerpt that does not say so:\n" + "\n".join(false_yes)


def test_agreement(entries, rules):
    wrong = [(e, predicted(e, rules)) for e in entries if predicted(e, rules) != e["label"]]
    rate = 1 - len(wrong) / len(entries)
    detail = "\n".join(f"  labelled {e['label']}, predicted {p}: {e['text']!r}" for e, p in wrong)
    assert rate >= 0.9, f"agreement {rate:.2f} ({len(wrong)} of {len(entries)} disagree):\n{detail}"
