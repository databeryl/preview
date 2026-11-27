from sitegen.config import ROOT
from sitegen.render import render_page
from sitegen.verify import CSS_MAX, PAGE_MAX, css_external, external_requests


def test_html_escaping(by_sr):
    h4 = render_page(by_sr["4"], "Databeryl", 2026)
    assert "Bright &lt;Future&gt; Classes" in h4 and "<Future>" not in h4
    h2 = render_page(by_sr["2"], "Databeryl", 2026)
    assert "Raj&#39;s Computer &amp; MS-CIT Centre" in h2
    assert "Raj's Computer" not in h2


def test_page_size_budget(by_sr):
    for lead in by_sr.values():
        assert len(render_page(lead, "Databeryl", 2026).encode()) <= PAGE_MAX
    assert len((ROOT / "assets" / "site.css").read_bytes()) <= CSS_MAX


def test_no_external_requests(by_sr):
    for lead in by_sr.values():
        assert external_requests(render_page(lead, "Databeryl", 2026)) == []
    assert css_external((ROOT / "assets" / "site.css").read_text("utf-8")) == []


def test_external_detector_catches_violations():
    bad = ('<img src="https://x.test/a.png"><script src="a.js"></script><iframe src="//maps"></iframe>'
           '<link rel="stylesheet" href="https://fonts.test/css"><div style="background:url(x)"></div>'
           '<style>@import "https://x";</style>')
    assert len(external_requests(bad)) >= 6


def test_required_markers_and_facts_only(by_sr):
    h1 = render_page(by_sr["1"], "Databeryl", 2026)
    assert '<meta name="robots" content="noindex,nofollow">' in h1
    assert ("Unofficial concept preview prepared by Databeryl, not the official website of "
            "Anand Tuition Classes.") in h1
    assert "Sample content" in h1 and "5.0</b><span>on Google" in h1
    assert "https://wa.me/919511803405" in h1 and "../assets/agency-logo.jpg" in h1
    assert "<iframe" not in h1 and "Mon-Sat 10AM-7PM" in h1
    h4 = render_page(by_sr["4"], "Databeryl", 2026)
    assert "wa.me" not in h4 and "on Google" not in h4  # invalid phone, no rating
    h2 = render_page(by_sr["2"], "Databeryl", 2026)
    assert "1,500+ reviews" in h2 and "Open 24 hours" in h2 and 'data-theme="tech"' in h2


def test_maps_link_fallback(by_sr):
    from dataclasses import replace
    from sitegen.render import maps_link
    lead = by_sr["1"]
    assert maps_link(lead) == lead.maps_url
    assert maps_link(replace(lead, maps_url="javascript:alert(1)")).startswith(
        "https://www.google.com/maps/search/?api=1&query=")
