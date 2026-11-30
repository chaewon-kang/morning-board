from datetime import datetime, timezone
from pathlib import Path

import pytest


@pytest.fixture
def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


@pytest.fixture
def seed_root(repo_root) -> Path:
    """A root whose fields/ is the frozen copy of the five seed fields.

    The live fields/ folder is the user's to change; tests that need a field
    by name read this copy instead (tests/fixtures/fields/)."""
    return repo_root / "tests" / "fixtures"


@pytest.fixture
def make_item():
    from morning_board.models import Item

    def factory(**overrides):
        values = dict(
            id="greenhouse:acme:1",
            kind="job",
            title="Research Technician",
            org="Acme",
            url="https://example.org/jobs/1",
            posted_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
            location_raw="Seoul",
            description_text="",
            source_id="greenhouse:acme",
            origin="direct",
        )
        values.update(overrides)
        return Item(**values)

    return factory


@pytest.fixture(scope="session")
def rules():
    from morning_board.classify import load_rules

    return load_rules(Path(__file__).resolve().parent.parent)


FIELD_YAML = """\
name: Design
include:
  - designer
exclude: []
require_any: []
weight: {job: 1, opp: 1, news: 1}
sources: all
"""


def _employer_yaml(slug: str, system: str = "greenhouse") -> str:
    return (
        f"- name: Example {slug.title()} Lab\n"
        "  type: company\n"
        f"  system: {system}\n"
        f"  slug: {slug}\n"
        f"  careers_url: https://example.org/{slug}\n"
        "  region: US\n"
        f"  verified_result: 'ok: test {slug}'\n"
    )


@pytest.fixture
def board_root(tmp_path, repo_root) -> Path:
    """A small repository root: real classifier vocab, one field, three fake
    fetchable employers (good, bad, quiet) and one link-only one."""
    root = tmp_path / "root"
    (root / "config").mkdir(parents=True)
    (root / "fields").mkdir()
    for name in ("regions.yaml", "visa.yaml"):
        (root / "config" / name).write_bytes((repo_root / "config" / name).read_bytes())
    (root / "fields" / "design.yaml").write_text(FIELD_YAML, encoding="utf-8")
    employers = "".join(_employer_yaml(s) for s in ("good", "bad", "quiet"))
    employers += _employer_yaml("pending", system="lever")
    (root / "config" / "employers.yaml").write_text(employers, encoding="utf-8")
    (root / "config" / "boards.yaml").write_text("[]\n", encoding="utf-8")
    return root


class FakeAdapter:
    """Stands in for an adapter module. Behaviour is chosen by the employer's slug."""

    SYSTEM = "fake"
    KIND = "job"
    METHOD = "api"

    def __init__(self, make_item):
        self._make_item = make_item

    def fetch(self, employer, http):
        from morning_board.http import HttpError

        if employer.slug == "bad":
            raise HttpError("https://example.org/bad", 503, "server error")
        if employer.slug == "quiet":
            return []
        return [
            self._make_item(
                id=f"fake:{employer.slug}:{n}",
                title=f"Product Designer {n}",
                url=f"https://example.org/{employer.slug}/{n}",
                source_id=f"fake:{employer.slug}",
                description_text="Secret description text.",
            )
            for n in (1, 2)
        ]


@pytest.fixture
def systems(make_item):
    # The employers file may only name real systems, so the fake adapter is
    # registered under "greenhouse"; its own SYSTEM ("fake") names the sources.
    return {"greenhouse": FakeAdapter(make_item)}


@pytest.fixture
def now() -> datetime:
    return datetime(2026, 11, 27, 6, 0, tzinfo=timezone.utc)


def previous_item(item_id: str, source_id: str, first_seen: str = "2026-11-20", **extra) -> dict:
    """An item as it appears in a published jobs.json."""
    item = {
        "id": item_id, "kind": "job", "title": "Old Designer", "org": "Example",
        "url": "https://example.org/old", "posted_at": None, "first_seen": first_seen,
        "location_raw": "Boston, MA", "region": "US", "eligible_regions": ["US"],
        "remote": "onsite", "sponsorship": "unknown", "visa_mentions": [], "paid": "unknown",
        "origin": "direct", "h1b_lottery_exempt": False, "source_id": source_id,
        "stale": False, "matches": [{"field": "design", "score": 1.5, "why": ["designer"], "title_hit": True}],
    }
    item.update(extra)
    return item


@pytest.fixture
def make_previous():
    def factory(*items: dict) -> dict:
        return {
            "jobs": {"schema": 1, "generated_at": "2026-11-26T06:00:00+00:00", "items": list(items)},
            "meta": {"schema": 1, "generated_at": "2026-11-26T06:00:00+00:00"},
        }

    return factory


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class HostAdapter:
    """Behaviour by the first word of the slug: down (timeout), busy (429),
    broken (503), gone (404), otherwise one good posting. Each request costs
    `cost` seconds on the clock."""

    SYSTEM = "fake"
    KIND = "job"
    METHOD = "api"

    def __init__(self, make_item, clock=None, cost=0.0):
        self.make_item, self.clock, self.cost = make_item, clock, cost
        self.requested = []

    def fetch(self, employer, http):
        from morning_board.http import HttpError

        self.requested.append(employer.slug)
        if self.clock:
            self.clock.t += self.cost
        url = f"https://example.org/{employer.slug}"
        kind = employer.slug.split("-")[0]
        if kind == "down":
            raise HttpError(url, None, "transport error ConnectTimeout")
        if kind in ("busy", "broken", "gone"):
            status = {"busy": 429, "broken": 503, "gone": 404}[kind]
            raise HttpError(url, status, f"HTTP {status}")
        return [self.make_item(id=f"fake:{employer.slug}:1", title="Product Designer", url=url,
                               source_id=f"fake:{employer.slug}")]


def with_employers(board_root, *entries):
    """entries: slug, or (slug, system)."""
    text = ""
    for entry in entries:
        slug, system = entry if isinstance(entry, tuple) else (entry, "greenhouse")
        text += (f"- {{name: {slug}, type: company, system: {system}, slug: {slug}, "
                 f"careers_url: 'https://example.org/{slug}', region: US}}\n")
    (board_root / "config" / "employers.yaml").write_text(text, encoding="utf-8")


class MixedLinks(HostAdapter):
    def fetch(self, employer, http):
        good = super().fetch(employer, http)[0]
        bad = [self.make_item(id=f"fake:{employer.slug}:{n}", title="Product Designer", url=url,
                              source_id=f"fake:{employer.slug}")
               for n, url in enumerate(["javascript:alert(1)", "//host/path", "mailto:x"], start=2)]
        return [good, *bad]
