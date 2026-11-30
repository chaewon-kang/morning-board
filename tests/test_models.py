from datetime import datetime

import pytest

from morning_board.text import html_to_text, norm


def test_korean_text_round_trips():
    assert norm("프로덕트 디자이너") == "프로덕트 디자이너"


def test_norm_casefolds_and_collapses_whitespace():
    assert norm("  Sleep \n\t NEURO  ") == "sleep neuro"


def test_html_to_text_neutralizes_markup():
    html = "&lt;p&gt;EEG &amp;amp; fMRI&lt;/p&gt;&lt;script&gt;alert(1)&lt;/script&gt;"
    assert html_to_text(html) == "EEG & fMRI"


def test_html_to_text_plain_html():
    html = "<p>EEG &amp; fMRI</p><script>alert(1)</script><style>p{}</style><p>two</p>"
    assert html_to_text(html) == "EEG & fMRI\ntwo"


def test_html_to_text_keeps_block_boundaries_as_newlines():
    html = "<p>Intro <b>bold</b>\n  text</p><ul><li>One</li><li>Two<br>Three</li></ul><div></div><p>End</p>"
    assert html_to_text(html) == "Intro bold text\nOne\nTwo\nThree\nEnd"


def test_html_to_text_keeps_block_boundaries_in_escaped_html():
    html = "&lt;ul&gt;&lt;li&gt;First &amp;amp; one&lt;/li&gt;\n&lt;li&gt;Second&lt;/li&gt;&lt;/ul&gt;"
    assert html_to_text(html) == "First & one\nSecond"


def test_html_to_text_escaped_script_block_is_dropped():
    html = "&lt;div&gt;keep&lt;/div&gt;&lt;script&gt;steal()&lt;/script&gt;&lt;style&gt;p{}&lt;/style&gt;"
    assert html_to_text(html) == "keep"


def test_html_to_text_leaves_plain_text_alone():
    assert html_to_text("a < b & c") == "a < b & c"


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
        {"paid": "maybe"},
        {"paid": "yes"},  # no longer produced: pay is quoted, not judged
        {"posted_at": datetime(2026, 1, 1)},
    ],
)
def test_item_rejects_bad_values(make_item, bad):
    with pytest.raises(ValueError):
        make_item(**bad)


def test_an_item_holds_quotes_and_no_sponsorship_verdict(make_item):
    item = make_item()
    assert (item.visa_quotes, item.visa_more, item.pay_quote, item.paid) == ((), 0, "", "unknown")
    assert not hasattr(item, "sponsorship")


def test_item_defaults_and_none_posted_at(make_item):
    item = make_item(posted_at=None)
    assert item.region == "UNKNOWN" and item.remote == "unknown" and item.eligible_regions == ()
    with pytest.raises(Exception):
        item.title = "x"
