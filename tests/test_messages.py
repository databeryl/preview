from dataclasses import replace
from urllib.parse import unquote

import pytest

from sitegen.messages import generate, render_message, validate, wa_link
from sitegen.verify import WA_RE

LINK = "https://databeryl.github.io/preview/x-1a2b3c4d/"


@pytest.mark.parametrize("lang", ["en", "hinglish"])
def test_templates_pass_validator(by_sr, lang):
    for lead in by_sr.values():
        msg = render_message(lead, lang, "Rohan", "Databeryl", LINK)
        assert validate(msg, lead.name, LINK) == [], msg


def test_rating_clause(by_sr):
    hi = render_message(by_sr["1"], "en", "R", "Databeryl", LINK)     # 5.0, 30 reviews
    assert "5.0★ Google rating (30 reviews)" in hi and "Dapodi" in hi
    assert "5.0★ rating (30 reviews)" in render_message(by_sr["1"], "hinglish", "R", "D", LINK)
    long_name = replace(by_sr["1"], name="Reddy's Coaching Classes (Reddy's Institute of Excellence)")
    long_msg = render_message(long_name, "hinglish", "Rohan", "Databeryl", LINK + "x" * 30)
    assert len(long_msg) <= 450 and "dekhte hue" not in long_msg and "★" in long_msg
    assert "1,500+ reviews" in render_message(by_sr["2"], "en", "R", "D", LINK)
    lo = render_message(replace(by_sr["1"], rating=4.4), "en", "R", "Databeryl", LINK)
    assert "★" not in lo and "no website yet" in lo
    none = render_message(by_sr["4"], "en", "R", "Databeryl", LINK)
    assert "★" not in none


def test_validator_failures(by_sr):
    name = by_sr["1"].name
    good = render_message(by_sr["1"], "en", "R", "Databeryl", LINK)
    assert any("too long" in e for e in validate(good + " x" * 200, name, LINK))
    assert any("'?'" in e for e in validate(good + " Ok?", name, LINK))
    assert any("banned" in e for e in validate(good.replace("sample website", "free website"), name, LINK))
    assert any("banned" in e for e in validate(good + " Lifetime.", name, LINK))
    assert any("price" in e for e in validate(good + " Only ₹999.", name, LINK))
    assert any("price" in e for e in validate(good + " Rs 500.", name, LINK))
    assert any("opt-out" in e for e in validate(good.replace("Reply STOP", "Bye"), name, LINK))
    assert any("name" in e for e in validate(good, "Other Classes", LINK))
    assert any("link" in e for e in validate(good, name, LINK + "zz"))
    assert any("sample" in e for e in validate(good.replace("Google listing", "page"), name, LINK))


def test_wa_link_encoding(by_sr):
    msg = render_message(by_sr["2"], "en", "R", "Databeryl", LINK)   # has ' and &
    link = wa_link("+919822012345", msg)
    assert link.startswith("https://wa.me/919822012345?text=")
    assert WA_RE.match(link)
    q = link.split("?text=", 1)[1]
    assert " " not in q and "&" not in q and "'" not in q and "?" not in q
    assert unquote(q) == msg


def test_priority_and_batches(cfg, by_sr):
    base = by_sr["1"]
    leads, m = [], {"leads": {}}
    for i in range(1, 46):
        lead = replace(base, sr_no=str(i), name=f"Class {i}", slug=f"class-{i}",
                       phone_e164=f"+9198{i:08d}", rating=5.0, reviews=i)
        leads.append(lead)
        m["leads"][str(i)] = {"slug": lead.slug, "page": True, "status": "pending"}
    m["leads"]["45"]["status"] = "stop"
    rows, flagged = generate(cfg, leads, m, "en")
    assert flagged == []
    ranked = [r for r in rows if r.get("priority_rank")]
    assert len(ranked) == 44 and ranked[0]["sr_no"] == "44"      # most reviews first
    assert [r["batch_day"] for r in ranked][19:22] == [1, 2, 2]
    assert ranked[-1]["batch_day"] == 3
    assert rows[-1]["sr_no"] == "45" and rows[-1]["status"] == "stop" and not rows[-1].get("wa_link")


def test_flagged_not_exported(cfg, by_sr):
    lead4 = by_sr["4"]
    m = {"leads": {"4": {"slug": lead4.slug, "page": True}}}
    rows, flagged = generate(cfg, [lead4], m, "en")
    assert rows == [] and flagged[0]["reason"] == "invalid phone"
