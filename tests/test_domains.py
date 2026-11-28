"""Domain isolation guarantees, snapshots, immutable assets and the new-domain scaffold."""
import hashlib
import os
import shutil
import sys
from pathlib import Path

import pytest

from sitegen.assets import core_fingerprint, publish
from sitegen.cli import cmd_build, cmd_messages, cmd_verify
from sitegen.config import ROOT
from sitegen.domain import list_domains, load_domain, new_domain
from sitegen.messages import render_message, validate_for
from sitegen.parse import load_leads
from tests.conftest import DOMAINS, SALT, AnyAssets, fixture_csv, leads_of, page

SNAP = Path(__file__).parent / "snapshots"
UPDATE = os.environ.get("UPDATE_SNAPSHOTS") == "1"


def _tree_digest(root: Path, skip: tuple[str, ...] = ()) -> dict[str, str]:
    out = {}
    for p in sorted(root.rglob("*")) if root.exists() else []:
        rel = p.relative_to(root).as_posix()
        if p.is_file() and not rel.startswith(skip):
            out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def test_template_is_not_a_domain():
    assert "_template" not in list_domains() and {"coaching", "food"} <= set(DOMAINS)


def test_building_one_domain_never_touches_another(cfg, coaching, food):
    assert cmd_build(cfg, coaching, fixture_csv("coaching")) == 0
    assert cmd_messages(cfg, coaching, fixture_csv("coaching"), "hinglish") == 0
    coach_docs = _tree_digest(cfg.docs, skip=("food/", "assets/food/"))
    coach_out = _tree_digest(cfg.out / "coaching")

    assert cmd_build(cfg, food, fixture_csv("food")) == 0                  # same Sr. Nos 1..3: no clash
    assert cmd_messages(cfg, food, fixture_csv("food"), "hinglish") == 0

    assert _tree_digest(cfg.docs, skip=("food/", "assets/food/")) == coach_docs    # byte-for-byte unchanged
    assert _tree_digest(cfg.out / "coaching") == coach_out
    assert len(list((cfg.docs / "food").glob("*/index.html"))) == 3
    assert set(mf_keys(cfg, "food")) == {"1", "2", "3"} and set(mf_keys(cfg, "coaching")) == {"1", "2", "4"}
    assert cmd_verify(cfg, coaching) == 0 and cmd_verify(cfg, food) == 0


def mf_keys(cfg, d):
    from sitegen import manifest as mf
    return mf.load(cfg.manifest(d))["leads"].keys()


def test_assets_are_immutable_and_hashed(cfg, food):
    a1 = publish(cfg, food)
    a2 = publish(cfg, food)
    assert a1 == a2
    for logical, path in a1.items():
        stem = Path(path).stem
        assert len(stem.rsplit("-", 1)[1]) == 8, path                   # name-<8 hex>.ext
        assert (cfg.docs / path).exists()
    css = (cfg.docs / a1["theme.css"]).read_text("utf-8")
    assert "url(ph-food-texture-1000-" in css                          # backdrop rewritten to hashed name


@pytest.mark.parametrize("domain", DOMAINS)
def test_snapshot(domain):
    """A shared-engine change that alters a domain's page fails here until re-approved with
    UPDATE_SNAPSHOTS=1. Changing one domain's pack never changes another domain's snapshot."""
    dom = load_domain(domain)
    lead = sorted(leads_of(domain).values(), key=lambda l: int(l.sr_no))[0]
    html = page(lead, dom)
    f = SNAP / f"{domain}.html"
    if UPDATE or not f.exists():
        SNAP.mkdir(exist_ok=True)
        f.write_text(html, "utf-8", newline="\n")
        if not UPDATE:
            pytest.fail(f"snapshot created for {domain}; review tests/snapshots/{domain}.html and re-run")
    assert html == f.read_text("utf-8"), (f"{domain} page output changed. If intended, run with "
                                          f"UPDATE_SNAPSHOTS=1 and review the diff in tests/snapshots/{domain}.html")


def test_core_assets_fingerprint():
    """Changing shared CSS/icons/logo affects every domain the next time it is rebuilt."""
    f = SNAP / "core.txt"
    fp = core_fingerprint()
    if UPDATE or not f.exists():
        SNAP.mkdir(exist_ok=True)
        f.write_text(fp + "\n", "utf-8", newline="\n")
    assert fp == f.read_text("utf-8").strip(), ("Shared assets (assets/site.css, i.svg, logo) changed: every "
                                                "domain will pick this up when rebuilt. Re-approve with UPDATE_SNAPSHOTS=1.")


def test_new_domain_scaffold(tmp_path):
    base = tmp_path / "domains"
    shutil.copytree(ROOT / "domains" / "_template", base / "_template")
    dst = new_domain("gym", base)
    assert (dst / "domain.toml").exists() and "__DOMAIN__" not in (dst / "domain.toml").read_text("utf-8")
    assert list_domains(base) == ["gym"]
    dom = load_domain("gym", base)
    assert dom.prefix == "gym" and dom.rel() == "../../"
    for lead in load_leads(dom.root / "fixture.csv", SALT, dom)[0]:
        html = page(lead, dom)
        assert 'data-domain="gym"' in html and "ph-gym-hero-800.jpg" in html
        msg = render_message(lead, dom, "hinglish", "Harsh", "Databeryl", "https://x.test/gym/a-1/")
        assert validate_for(dom, msg, lead.name, "https://x.test/gym/a-1/") == [], msg
    with pytest.raises(SystemExit):
        new_domain("gym", base)
    with pytest.raises(SystemExit):
        new_domain("Bad Name", base)


def test_publish_paths_are_scoped(cfg):
    sys.path.insert(0, str(ROOT))
    import run
    food_paths = run.publish_paths(cfg, load_domain("food"))
    assert food_paths == ["docs/assets/core", "docs/assets/food", "docs/food"]
    coach_paths = run.publish_paths(cfg, load_domain("coaching"))
    assert "docs" in coach_paths and ":(exclude)docs/food" in coach_paths and ":(exclude)docs/assets" in coach_paths
