import re

import pytest

from sitegen.config import ROOT
from sitegen.domain import load_domain
from sitegen.verify import CSS_MAX, PAGE_MAX, css_external, external_requests
from tests.conftest import DOMAINS, leads_of, page


@pytest.mark.parametrize("domain", DOMAINS)
def test_every_page_safe_and_small(domain):
    dom = load_domain(domain)
    for lead in leads_of(domain).values():
        html = page(lead, dom)
        assert len(html.encode()) <= PAGE_MAX
        assert external_requests(html) == []
        assert '<meta name="robots" content="noindex,nofollow">' in html
        assert "not the official website of" in html and f'data-domain="{domain}"' in html
        assert "Sample content" in html and "Sample photo" in html
        assert "<iframe" not in html and "<script" not in html
        depth = "../../assets/" if dom.prefix else "../assets/"   # prefixed domains sit one folder deeper
        assert depth + "assets/site.css" not in html
        assert f'href="{depth}site.css"' in html and f'href="{depth}theme.css"' in html


def test_core_css_budget_and_no_domain_leakage():
    css = (ROOT / "assets" / "site.css").read_text("utf-8")
    assert len(css.encode()) <= CSS_MAX and css_external(css) == []
    assert "url(ph-" not in css and "[data-theme=" not in css      # palettes/photos belong to domain packs


def test_html_escaping(coaching, food):
    c = leads_of("coaching")
    h4 = page(c["4"], coaching)
    assert "Bright &lt;Future&gt; Classes" in h4 and "<Future>" not in h4
    assert "Raj&#39;s Computer &amp; MS-CIT Centre" in page(c["2"], coaching)
    assert "Annapurna&#39;s Mess &amp; Cafe" in page(leads_of("food")["3"], food)


def test_facts_only_and_contact(coaching):
    c = leads_of("coaching")
    h1 = page(c["1"], coaching)
    assert "Unofficial concept preview prepared by Databeryl, not the official website of Anand Tuition Classes." in h1
    assert "<b>5.0</b>" in h1 and "<small>on Google</small>" in h1 and "Mon-Sat 10AM-7PM" in h1
    assert "https://wa.me/919511803405" in h1 and '<form action="https://wa.me/919511803405" method="get"' in h1
    assert 'class="stars r50"' in h1 and '<span class="mono" aria-hidden="true">AT</span>' in h1
    h4 = page(c["4"], coaching)                              # invalid phone, no rating
    assert "wa.me" not in h4 and "<form" not in h4 and "Rating:" not in h4 and "<small>on Google</small>" not in h4
    h2 = page(c["2"], coaching)
    assert "1,500+" in h2 and "Open 24 hours" in h2 and 'data-theme="tech"' in h2


def test_domain_copy_does_not_leak(coaching, food):
    hc = page(leads_of("coaching")["1"], coaching)
    hf = page(leads_of("food")["1"], food)
    assert "How parents could find you on Google" in hc and "admission" in hc.lower()
    assert "How customers could find you on Google" in hf and "Why dine with us" in hf
    assert "admission" not in hf.lower() and "Menu highlights" in hf and "Menu highlights" not in hc
    assert "ph-food-hero-800.jpg" in hf and "ph-library-800.jpg" in hc and "ph-food" not in hc


@pytest.mark.parametrize("domain", DOMAINS)
def test_icons_and_photos_exist(domain):
    dom = load_domain(domain)
    ids = set(re.findall(r'id="([^"]+)"', (ROOT / "assets" / "i.svg").read_text("utf-8")))
    for lead in leads_of(domain).values():
        html = page(lead, dom)
        used = set(re.findall(r'i\.svg#([\w-]+)', html))
        assert used and used <= ids, used - ids
        photos = re.findall(r"assets/(ph-[\w-]+\.jpg)", html)
        assert len(photos) >= 6
        for f in photos:
            assert (dom.root / "assets" / f).exists(), f"{domain}: {f}"
        imgs = [t for t in re.findall(r"<img [^>]*>", html) if "ph-" in t]
        assert all('width="' in t and 'height="' in t for t in imgs)
        assert sum('loading="lazy"' in t for t in imgs) == len(imgs) - 1      # hero loads eagerly


def test_external_detector_catches_violations():
    bad = ('<img src="https://x.test/a.png"><script src="a.js"></script><iframe src="//maps"></iframe>'
           '<link rel="stylesheet" href="https://fonts.test/css"><div style="background:url(x)"></div>'
           '<style>@import "https://x";</style><form action="https://evil.test/x"></form>')
    assert len(external_requests(bad)) >= 7
    assert external_requests('<form action="https://wa.me/919511803405"></form>') == []


def test_maps_link_fallback(by_sr):
    from dataclasses import replace
    from sitegen.render import maps_link
    lead = by_sr["1"]
    assert maps_link(lead) == lead.maps_url
    assert maps_link(replace(lead, maps_url="javascript:alert(1)")).startswith(
        "https://www.google.com/maps/search/?api=1&query=")
