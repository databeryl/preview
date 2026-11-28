"""Restaurant ("hotel") domain: parsing, pages, messages, and coexistence with coaching leads."""
import re
from pathlib import Path

from sitegen import manifest as mf
from sitegen.cli import cmd_build, cmd_messages, cmd_suppress, cmd_verify
from sitegen.config import ROOT
from sitegen.messages import read_rows, render_message, validate
from sitegen.parse import load_leads
from sitegen.render import render_page
from sitegen.verify import PAGE_MAX, external_requests
from tests.conftest import SALT

FOOD = Path(__file__).parent / "fixtures" / "food3.csv"
LINK = "https://databeryl.github.io/preview/x-1a2b3c4d/"


def food():
    return {l.sr_no: l for l in load_leads(FOOD, SALT)[0]}


def test_parse_food_rows():
    f = food()
    d = f["1"]
    assert d.domain == "food" and d.theme == "food" and d.key == "food-1"
    assert d.reviews == 1100 and d.reviews_display == "1,100+" and d.rating == 4.5
    assert d.hours == "8:30AM-4PM, 7PM-11PM"
    assert f["2"].hours == "Open"
    assert f["3"].rating is None and f["3"].domain == "food"


def test_food_page_copy_and_assets():
    for lead in food().values():
        html = render_page(lead, "Databeryl", 2026)
        assert 'data-domain="food"' in html and "admission" not in html.lower()
        assert "How customers could find you on Google" in html and "Why dine with us" in html
        assert "ph-food-hero-800.jpg" in html and "ph-food-feature-640.jpg" in html
        assert len(html.encode()) <= PAGE_MAX and external_requests(html) == []
        for f in re.findall(r"assets/(ph-[\w-]+\.jpg)", html):
            assert (ROOT / "assets" / f).exists(), f
    assert "Annapurna&#39;s Mess &amp; Cafe" in render_page(food()["3"], "Databeryl", 2026)


def test_food_messages_pass_validator():
    for lang in ("hinglish", "en"):
        for lead in food().values():
            msg = render_message(lead, lang, "Harsh", "Databeryl", LINK)
            assert validate(msg, lead.name, LINK) == [], msg
            assert "class" not in msg.lower() and "admission" not in msg.lower()
    hi = render_message(food()["1"], "hinglish", "Harsh", "Databeryl", LINK)
    assert "Shivajinagar (JM Road) ke restaurants dekhte hue" in hi and "4.5★ rating (1,100+ reviews)" in hi


def test_coaching_and_food_coexist(cfg):
    assert cmd_build(cfg) == 0 and cmd_messages(cfg, "hinglish") == 0       # coaching fixture, sr 1..
    cfg.leads_csv = FOOD
    assert cmd_build(cfg) == 0                                               # sr 1 again: no clash
    assert cmd_messages(cfg, "hinglish") == 0
    m = mf.load(cfg.manifest_path)["leads"]
    assert "1" in m and "food-1" in m and m["food-1"]["domain"] == "food"
    coach = read_rows(cfg.sheet("coaching"))
    eat = read_rows(cfg.sheet("food"))
    assert coach and all(r["lead_id"] == r["sr_no"] for r in coach)          # coaching sheet untouched
    assert {r["lead_id"] for r in eat} == {"food-1", "food-2", "food-3"}
    assert cmd_verify(cfg) == 0
    assert cmd_suppress(cfg, "food-2") == 0
    assert not (cfg.docs / m["food-2"]["slug"]).exists() and (cfg.docs / m["2"]["slug"]).exists()
    row = next(r for r in read_rows(cfg.sheet("food")) if r["lead_id"] == "food-2")
    assert row["status"] == "stop" and row["wa_link"] == ""
    assert cmd_verify(cfg) == 0
