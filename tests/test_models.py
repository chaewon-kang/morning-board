from datetime import datetime

import pytest

from morning_board.text import html_to_text, norm


def test_korean_text_round_trips():
    assert norm("프로덕트 디자이너") == "프로덕트 디자이너"


def test_norm_casefolds_and_collapses_whitespace():
    assert norm("  Sleep \n\t NEURO  ") == "sleep neuro"


def test_html_to_text_neutralizes_markup():
    html = "<p>EEG &amp; fMRI</p><script>alert(1)</script>"
    assert html_to_text(html) == "EEG & fMRI"


def test_html_to_text_unescapes_and_separates_blocks():
    assert html_to_text("&lt;b&gt;x&lt;/b&gt;<p>one</p><p>two</p><style>p{}</style>") == "<b>x</b> one two"


def test_item_rejects_unknown_region(make_item):
    with pytest.raises(ValueError):
        make_item(region="EU")


@pytest.mark.parametrize(
    "bad",
    [
        {"kind": "post"},
        {"origin": "scrape"},
        {"eligible_regions": ("KR", "EU")},
        {"remote": "sometimes"},
        {"sponsorship": "maybe"},
        {"paid": "maybe"},
        {"posted_at": datetime(2026, 1, 1)},
    ],
)
def test_item_rejects_bad_values(make_item, bad):
    with pytest.raises(ValueError):
        make_item(**bad)


def test_item_defaults_and_none_posted_at(make_item):
    item = make_item(posted_at=None)
    assert item.region == "UNKNOWN" and item.remote == "unknown" and item.eligible_regions == ()
    with pytest.raises(Exception):
        item.title = "x"
