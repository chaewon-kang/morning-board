from datetime import datetime, timedelta, timezone

import pytest

from morning_board.matching import match_all, score_item
from morning_board.models import ConfigError, Field
from morning_board.config import load_fields

NOW = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def item(make_item):
    def build(title="Keyword", **overrides):
        return make_item(title=title, **overrides)

    return build


def make_field(include=("keyword",), exclude=(), require_any=(), sources="all", slug="test"):
    return Field(
        slug=slug,
        name=slug,
        include=tuple(include),
        exclude=tuple(exclude),
        require_any=tuple(tuple(g) for g in require_any),
        weight={"job": 3, "opp": 2, "news": 1},
        sources=sources,
    )


def field_including(*patterns):
    return make_field(include=patterns)


def field_excluding(*patterns):
    return make_field(exclude=patterns)


@pytest.fixture
def score(make_item):
    def run(title="Keyword", desc="", age=0, field=None, **overrides):
        if "posted_at" not in overrides:
            overrides["posted_at"] = NOW - timedelta(days=age)
        it = make_item(title=title, description_text=desc, **overrides)
        match = score_item(it, field or make_field(), NOW)
        return None if match is None else match.score

    return run


def test_title_hit_today_kr(score):
    assert score(region="KR", age=0) == pytest.approx(9.0)


def test_half_life(score):
    assert score(region="KR", age=14) == pytest.approx(4.5)


def test_a_job_abroad_scores_like_any_other(score):
    # Was 2.25 for "no sponsorship" abroad; the factor was removed on 2026-11-30,
    # when the board stopped judging what a posting says about visas.
    assert score(region="CA", age=0) == pytest.approx(9.0)


def test_us_boost(score):
    assert score(region="US", age=0) == pytest.approx(9.9)


def test_board_origin(score):
    assert score(region="KR", age=0, origin="board") == pytest.approx(7.65)


def test_undated(score):
    assert score(region="KR", posted_at=None) == pytest.approx(4.5)


def test_future_date_counts_as_today(score):
    assert score(region="KR", age=-3) == pytest.approx(9.0)


def test_opportunity_uses_opp_weight(score):
    assert score(region="KR", age=0, kind="opportunity") == pytest.approx(6.0)


def test_description_hit_scores_one_point(score):
    assert score(title="Other", desc="a keyword here", region="KR", age=0) == pytest.approx(3.0)


def test_title_and_description_count_once(score):
    assert score(title="Keyword", desc="keyword keyword", region="KR", age=0) == pytest.approx(9.0)


def test_title_hit_says_whether_a_keyword_is_in_the_title(item):
    assert score_item(item("Keyword"), make_field(), NOW).title_hit is True
    assert score_item(item("Other", description_text="a keyword here"), make_field(), NOW).title_hit is False
    f = make_field(include=("alpha", "beta"))
    assert score_item(item("Beta lead", description_text="alpha"), f, NOW).title_hit is True


def test_exclude_in_title_removes(item):
    assert score_item(item("Postdoc keyword"), field_excluding("postdoc"), NOW) is None


def test_exclude_in_description_does_not_remove(item):
    it = item("Keyword", description_text="no postdoc here")
    assert score_item(it, field_excluding("postdoc"), NOW) is not None


def test_pm_does_not_match_rpm(item):
    assert score_item(item("Motor at 3000 rpm"), field_including("PM"), NOW) is None


def test_pm_matches_as_word(item):
    assert score_item(item("Senior PM, Growth"), field_including("PM"), NOW) is not None


def test_literal_is_not_a_prefix(item):
    f = field_including("product manager")
    assert score_item(item("Product Managers wanted"), f, NOW) is None


def test_korean_keyword(item):
    assert score_item(item("뇌과학 연구원 채용"), field_including("연구원"), NOW) is not None


def test_korean_is_plain_substring(item):
    assert score_item(item("선임연구원"), field_including("연구원"), NOW) is not None


def test_nfd_text_matches_nfc_pattern(item):
    import unicodedata

    title = unicodedata.normalize("NFD", "연구원 채용")
    assert score_item(item(title), field_including("연구원"), NOW) is not None


def test_regex_pattern(item):
    m = score_item(item("Neuroscience Technician"), field_including(r"re:neuro\w*"), NOW)
    assert m is not None
    assert m.why == ("neuroscience",)


def test_invalid_regex_is_config_error(item):
    with pytest.raises(ConfigError, match=r"re:\(unclosed"):
        score_item(item("x"), field_including("re:(unclosed"), NOW)


def test_why_literal_as_written_in_include_order(item):
    f = make_field(include=("Zeta", "alpha"))
    m = score_item(item("alpha and zeta"), f, NOW)
    assert m.why == ("Zeta", "alpha")


def test_why_has_no_duplicates(item):
    f = make_field(include=(r"re:key\w*", r"re:KEY\w*"))
    m = score_item(item("Keyword"), f, NOW)
    assert m.why == ("keyword",)


def test_points_add_across_patterns(score):
    f = make_field(include=("alpha", "beta"))
    assert score(title="alpha", desc="beta", field=f, region="KR") == pytest.approx(12.0)


def test_require_any_needs_every_group(item):
    f = make_field(require_any=(("sleep", "brain"), ("lab", "clinic")))
    assert score_item(item("Keyword sleep"), f, NOW) is None
    assert score_item(item("Keyword sleep", description_text="in a lab"), f, NOW) is not None


def test_sources_restrict_eligibility(item):
    f = make_field(sources=("greenhouse:",))
    assert score_item(item("Keyword"), f, NOW) is not None
    assert score_item(item("Keyword", source_id="lever:acme"), f, NOW) is None


def test_match_all_best_first_and_only_matches(item):
    items = [
        item("Keyword", id="a"),
        item("Nothing", id="b"),
        item("Keyword", id="c", kind="news"),
        item("Unrelated", id="d"),
    ]
    result = match_all(items, [make_field(slug="one"), make_field(include=("nothing",), slug="two")], NOW)
    assert set(result) == {"a", "b", "c"}
    assert "d" not in result
    assert [m.field for m in result["a"]] == ["one"]
    assert [m.field for m in result["b"]] == ["two"]


def test_match_all_orders_by_score(item):
    f_hi = make_field(include=("keyword",), slug="hi")
    f_lo = make_field(include=("other",), slug="lo")
    it = item("Keyword", description_text="other")
    result = match_all([it], [f_lo, f_hi], NOW)
    assert [m.field for m in result[it.id]] == ["hi", "lo"]


@pytest.mark.parametrize(
    "title,desc,field,matches",
    [
        ("Research Technician II, Sleep Neuroscience Laboratory", "", "academic-neuroscience", True),
        ("Postdoctoral Fellow, Neuroscience", "", "academic-neuroscience", False),
        ("Research Technician, Plant Genetics", "", "academic-neuroscience", False),
        ("Machine Learning Engineer, Medical Imaging", "Radiology AI for hospitals", "medical-ai", True),
        ("Machine Learning Engineer, Ads Ranking", "", "medical-ai", False),
        ("EEG Data Scientist", "", "neurotech", True),
        ("Product Manager, Clinical Workflow", "EHR integrations for hospitals", "health-product-planning", True),
        ("Product Manager, Payments", "", "health-product-planning", False),
        ("Senior Product Designer", "", "ux-design", True),
        ("Interior Designer", "", "ux-design", False),
        ("프로덕트 디자이너", "", "ux-design", True),
    ],
)
def test_seed_fields(make_item, repo_root, title, desc, field, matches):
    fields = {f.slug: f for f in load_fields(repo_root)}
    it = make_item(title=title, description_text=desc)
    assert (score_item(it, fields[field], NOW) is not None) is matches


def test_one_word_never_scores_twice_for_one_field(repo_root):
    # Two include patterns that both hit the same word would count it twice
    # ("Biosignal Engineer" used to score double "Biosignals Engineer").
    from morning_board.matching import _compile
    from morning_board.text import norm

    doubled = []
    for field in load_fields(repo_root):
        for literal in (p for p in field.include if not p.startswith("re:")):
            hits = [p for p in field.include if _compile(p).search(norm(literal))]
            if len(hits) > 1:
                doubled.append((field.slug, hits))
    assert doubled == []
