import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
FIXTURE = Path(__file__).parent / "fixtures" / "leads5.csv"
SALT = "test-salt"


@pytest.fixture
def cfg(tmp_path):
    from sitegen.config import Config
    return Config(salt=SALT, agency="Databeryl", sender="Rohan", base_url="https://databeryl.github.io/preview",
                  leads_csv=FIXTURE, docs=tmp_path / "docs", out=tmp_path / "out")


@pytest.fixture
def by_sr():
    from sitegen.parse import load_leads
    return {l.sr_no: l for l in load_leads(FIXTURE, SALT)[0]}


@pytest.fixture
def loaded():
    from sitegen.parse import load_leads
    return load_leads(FIXTURE, SALT)
