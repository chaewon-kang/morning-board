from morning_board.config import load_employers

# The directory alone: employers carried by a live field file are checked by
# tests/test_config.py, test_live_field_files_are_well_formed.


def test_directory_is_valid_and_verified(repo_root):
    employers = load_employers(repo_root, [])
    assert len({(e.system, e.slug) for e in employers}) == len(employers)
    assert all(e.careers_url.startswith("https://") and e.why for e in employers)
    assert all(e.verified and e.verified_result.startswith("ok") for e in employers if e.system != "link_only")
    assert all(e.type in ("university", "research_institute") for e in employers if e.h1b_lottery_exempt)
    assert {"KR", "US"} <= {e.region for e in employers}


def test_link_only_slugs_are_stable_lowercase_and_unique(repo_root):
    import re

    employers = load_employers(repo_root, [])
    slugs = [e.slug for e in employers if e.system == "link_only"]
    assert all(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", s) for s in slugs)
    assert len(set(slugs)) == len(slugs)
    every = [e.slug for e in employers]
    assert len(set(every)) == len(every)
