import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sitegen.domain import list_domains, load_domain  # noqa: E402

SALT = "test-salt"
DOMAINS = list_domains()


def fixture_csv(domain: str) -> Path:
    return ROOT / "domains" / domain / "fixture.csv"


class AnyAssets(dict):
    """Asset map stand-in for rendering without publishing: every logical name resolves to assets/<name>."""
    def __contains__(self, key):
        return True

    def __missing__(self, key):
        return f"assets/{key}"


def page(lead, dom, year=2026):
    from sitegen.render import render_page
    return render_page(lead, dom, AnyAssets(), "Databeryl", year)


def leads_of(domain: str):
    from sitegen.parse import load_leads
    dom = load_domain(domain)
    return {l.sr_no: l for l in load_leads(fixture_csv(domain), SALT, dom)[0]}


@pytest.fixture
def cfg(tmp_path):
    from sitegen.config import Config
    return Config(salt=SALT, agency="Databeryl", sender="Harsh", base_url="https://databeryl.github.io/preview",
                  docs=tmp_path / "docs", out=tmp_path / "out")


@pytest.fixture
def coaching():
    return load_domain("coaching")


@pytest.fixture
def food():
    return load_domain("food")


@pytest.fixture
def by_sr():
    return leads_of("coaching")
