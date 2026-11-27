from datetime import datetime, timezone
from pathlib import Path

import pytest


@pytest.fixture
def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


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
