from datetime import timedelta

import pytest

from sources.base import COUNTRY_NAMES, as_text, parse_iso_utc, with_country


def test_as_text_passes_strings_and_blanks_everything_else():
    assert as_text("abc") == "abc"
    assert as_text(None) == "" and as_text(5) == "" and as_text(["x"]) == ""


def test_parse_iso_utc_converts_offsets_to_utc():
    got = parse_iso_utc("2026-11-20T15:14:03.338+01:00")
    assert got.isoformat() == "2026-11-20T14:14:03.338000+00:00"
    assert got.utcoffset() == timedelta(0)


def test_parse_iso_utc_reads_a_naive_time_as_utc():
    assert parse_iso_utc("2026-11-20T14:14:03").isoformat() == "2026-11-20T14:14:03+00:00"


@pytest.mark.parametrize("value", [None, 5, True, "", "  ", "soon", "2026-13-45"])
def test_parse_iso_utc_none_when_missing_or_unusable(value):
    assert parse_iso_utc(value) is None


def test_country_names_are_only_the_four_spelled_out():
    assert COUNTRY_NAMES == {"US": "United States", "CA": "Canada", "GB": "United Kingdom", "KR": "South Korea"}


@pytest.mark.parametrize(
    "location,country,expected",
    [
        ("Boston, MA", "US", "Boston, MA, United States"),
        ("", "US", "United States"),
        ("", "United States", "United States"),
        ("", "FR", ""),
        ("Paris", "FR", "Paris"),
        ("Toronto, Canada", "CA", "Toronto, Canada"),
        ("Seoul", "kr", "Seoul, South Korea"),
        ("", None, ""),
        ("Paris", "France", "Paris, France"),
    ],
)
def test_with_country(location, country, expected):
    assert with_country(location, country) == expected
