"""Only explicit restrictions should remove an otherwise visible job."""

from pathlib import Path

import pytest
import yaml

from morning_board.restrictions import job_restrictions


@pytest.mark.parametrize("text", [
    "US citizens only", "U.S. citizenship is required.", "Must be a U.S. citizen.",
    "Candidates must be United States citizens.", "Only US citizens may apply.",
    "This position requires U.S. citizenship.", "Canadian citizenship required",
    "You must be a citizen of the United States.",
    "미국 시민권 필수", "미국 시민권자만 지원 가능",
])
def test_citizens_only(text):
    assert job_restrictions("", text) == (True, False)


@pytest.mark.parametrize("text", [
    "We cannot provide visa sponsorship", "We are unable to offer visa sponsorship for this role.",
    "Visa sponsorship: No", "Visa sponsorship is not offered.", "No visa sponsorship available.",
    "We don't sponsor work visas.", "This position is not eligible for sponsorship.",
    "You must be authorized to work in the US without sponsorship.",
    "No visa sponsorship is offered.", "Visa sponsorship will not be provided.",
    "You must not require visa sponsorship.", "No visa sponsorship. Remote unless otherwise specified.",
    "비자 스폰서십 불가", "비자 지원 불가",
])
def test_denial_only(text):
    assert job_restrictions("", text) == (False, True)


@pytest.mark.parametrize("text", [
    "", "Visa sponsorship available", "Do you require sponsorship?",
    "Will you now or in the future require visa sponsorship?", "US citizens only?",
    "US citizens or permanent residents only", "Must be a US citizen or a green card holder.",
    "Non-US citizens only", "Not US citizens only", "US citizens only or permanent residents",
    "US citizenship preferred.", "US citizenship is not required.", "Not limited to US citizens only.",
    "Must be authorized to work in the United States.", "US persons only",
    "Must be a US citizen\nor permanent resident.", "U.S. citizens only for some projects.",
    "Visa sponsorship may not be available.", "No visa sponsorship required.",
    "We cannot guarantee visa sponsorship.", "No sponsorship for conference travel.",
    "We cannot provide visa sponsorship for contractors.", "No H-1B sponsorship.",
    "If we cannot provide visa sponsorship, we can consider remote work.",
    "Visa sponsorship available. We cannot provide visa sponsorship.",
    "We cannot provide visa sponsorship. Exceptions may apply.",
    "We cannot provide visa sponsorship unless you qualify for an exemption.",
    "비자 스폰서십 불가 여부를 확인하세요.", "미국 시민권 필수 아님",
])
def test_open_or_uncertain(text):
    assert job_restrictions("", text) == (False, False)


@pytest.mark.parametrize("text", ["US citizens only, no visa sponsorship", "No visa sponsorship, US citizens only"])
def test_both_in_one_line(text):
    assert job_restrictions("", text) == (True, True)


def test_title_and_body_beyond_two_quotes():
    text = "A visa question. Another visa question. We cannot provide visa sponsorship."
    assert job_restrictions("Product Manager (US citizens only)", text) == (True, True)


def test_real_posting_excerpts():
    path = Path(__file__).parent / "fixtures" / "classifiers" / "sponsorship.yaml"
    for entry in yaml.safe_load(path.read_text(encoding="utf-8")):
        assert job_restrictions("", entry["text"]) == (False, entry["label"] == "no"), entry["text"]
