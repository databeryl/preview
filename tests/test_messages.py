from dataclasses import replace
from urllib.parse import unquote

import pytest

from sitegen.domain import load_domain
from sitegen.messages import generate, render_message, validate, validate_for, wa_link
from sitegen.verify import WA_RE
from tests.conftest import DOMAINS, leads_of

LINK = "https://databeryl.github.io/preview/x-1a2b3c4d/"


@pytest.mark.parametrize("domain", DOMAINS)
@pytest.mark.parametrize("lang", ["hinglish", "en"])
def test_templates_pass_validator(domain, lang):
    dom = load_domain(domain)
    for lead in leads_of(domain).values():
        msg = render_message(lead, dom, lang, "Harsh", "Databeryl", LINK)
        assert validate_for(dom, msg, lead.name, LINK) == [], msg


def test_domain_wording(coaching, food):
    hc = render_message(leads_of("coaching")["1"], coaching, "hinglish", "H", "Databeryl", LINK)
    hf = render_message(leads_of("food")["1"], food, "hinglish", "H", "Databeryl", LINK)
    assert "Dapodi ki classes dekhte hue" in hc and "Parents bhi admission se pehle" in hc
    assert "Shivajinagar (JM Road) ke restaurants dekhte hue" in hf and "4.5★ rating (1,100+ reviews)" in hf
    assert "class" not in hf.lower() and "admission" not in hf.lower()


def test_rating_clause(coaching):
    c = leads_of("coaching")
    assert "5.0★ Google rating (30 reviews)" in render_message(c["1"], coaching, "en", "R", "D", LINK)
    lo = render_message(replace(c["1"], rating=4.4), coaching, "en", "R", "D", LINK)
    assert "★" not in lo and "no website yet" in lo
    assert "★" not in render_message(c["4"], coaching, "en", "R", "D", LINK)
    long_name = replace(c["1"], name="Reddy's Coaching Classes (Reddy's Institute of Excellence)")
    assert len(render_message(long_name, coaching, "hinglish", "H", "Databeryl", LINK + "x" * 30)) <= 700


def test_validator_failures(coaching):
    lead = leads_of("coaching")["1"]
    good = render_message(lead, coaching, "en", "R", "Databeryl", LINK)
    n = lead.name
    assert any("too long" in e for e in validate(good + " x" * 400, n, LINK))
    assert any("'?'" in e for e in validate(good + " Ok?", n, LINK))
    assert any("banned" in e for e in validate(good.replace("sample website", "free website"), n, LINK))
    assert any("price" in e for e in validate(good + " Only ₹999.", n, LINK))
    assert any("price" in e for e in validate(good + " Rs 500.", n, LINK))
    assert any("name" in e for e in validate(good, "Other Classes", LINK))
    assert any("link" in e for e in validate(good, n, LINK + "zz"))
    assert any("sample" in e for e in validate(good.replace("Google listing", "page"), n, LINK))
    assert any("opt-out" in e for e in validate(good.replace("Reply STOP", "Bye"), n, LINK, require_optout=True))


def test_wa_link_encoding(coaching):
    msg = render_message(leads_of("coaching")["2"], coaching, "en", "R", "Databeryl", LINK)   # ' and &
    link = wa_link("+919822012345", msg)
    assert link.startswith("https://wa.me/919822012345?text=") and WA_RE.match(link)
    q = link.split("?text=", 1)[1]
    assert not set(" &'?") & set(q) and unquote(q) == msg


def test_priority_and_batches(cfg, coaching):
    base = leads_of("coaching")["1"]
    leads, m = [], {"leads": {}}
    for i in range(1, 46):
        lead = replace(base, sr_no=str(i), name=f"Class {i}", slug=f"class-{i}",
                       phone_e164=f"+9198{i:08d}", rating=5.0, reviews=i)
        leads.append(lead)
        m["leads"][str(i)] = {"slug": lead.slug, "page": True, "status": "pending"}
    m["leads"]["45"]["status"] = "stop"
    rows, flagged = generate(cfg, coaching, leads, m, "en")
    ranked = [r for r in rows if r.get("priority_rank")]
    assert not flagged and len(ranked) == 44 and ranked[0]["sr_no"] == "44"
    assert [r["batch_day"] for r in ranked][19:22] == [1, 2, 2] and ranked[-1]["batch_day"] == 3
    assert rows[-1]["sr_no"] == "45" and rows[-1]["status"] == "stop" and not rows[-1].get("wa_link")


def test_preview_url_uses_domain_prefix(cfg, food, coaching):
    lead = leads_of("food")["1"]
    rows, _ = generate(cfg, food, [lead], {"leads": {"1": {"slug": lead.slug, "page": True}}}, "hinglish")
    assert rows[0]["preview_url"] == f"https://databeryl.github.io/preview/food/{lead.slug}/"
    c = leads_of("coaching")["1"]
    rows, _ = generate(cfg, coaching, [c], {"leads": {"1": {"slug": c.slug, "page": True}}}, "hinglish")
    assert rows[0]["preview_url"] == f"https://databeryl.github.io/preview/{c.slug}/"   # root: links already sent


def test_flagged_not_exported(cfg, coaching):
    lead4 = leads_of("coaching")["4"]
    rows, flagged = generate(cfg, coaching, [lead4], {"leads": {"4": {"slug": lead4.slug, "page": True}}}, "en")
    assert rows == [] and flagged[0]["reason"] == "invalid phone"
