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
    assert "Sample content" in h1 and "<b>5.0</b>" in h1 and "<small>on Google</small>" in h1
    assert "https://wa.me/919511803405" in h1 and "../assets/agency-logo.jpg" in h1
    assert "<iframe" not in h1 and "Mon-Sat 10AM-7PM" in h1
    h4 = render_page(by_sr["4"], "Databeryl", 2026)
    assert "wa.me" not in h4 and "<small>on Google</small>" not in h4 and "Rating:" not in h4  # invalid phone, no rating
    h2 = render_page(by_sr["2"], "Databeryl", 2026)
    assert "1,500+ reviews" in h2 and "Open 24 hours" in h2 and 'data-theme="tech"' in h2


def test_maps_link_fallback(by_sr):
    from dataclasses import replace
    from sitegen.render import maps_link
    lead = by_sr["1"]
    assert maps_link(lead) == lead.maps_url
    assert maps_link(replace(lead, maps_url="javascript:alert(1)")).startswith(
        "https://www.google.com/maps/search/?api=1&query=")


def test_feature_sections(by_sr):
    h1 = render_page(by_sr["1"], "Databeryl", 2026)
    assert '<form action="https://wa.me/919511803405" method="get"' in h1
    assert "<summary>What are the timings?</summary><p>Mon-Sat 10AM-7PM</p>" in h1
    assert 'class="stars r50"' in h1 and '<span class="mono" aria-hidden="true">AT</span>' in h1
    assert h1.count("Sample content") >= 4
    h2 = render_page(by_sr["2"], "Databeryl", 2026)
    assert '<span class="mono" aria-hidden="true">RC</span>' in h2 and "r50" in h2  # 4.8 rounds to 5.0
    h4 = render_page(by_sr["4"], "Databeryl", 2026)
    assert "<form" not in h4 and "Reviews on Google" not in h4 and "stars" not in h4


def test_form_action_must_be_wa():
    assert any("form" in e for e in external_requests('<form action="https://evil.test/x"></form>'))
    assert external_requests('<form action="https://wa.me/919511803405"></form>') == []


def test_icons_exist_in_sprite_and_search_preview(by_sr):
    import re
    sprite = (ROOT / "assets" / "i.svg").read_text("utf-8")
    ids = set(re.findall(r'id="([^"]+)"', sprite))
    for lead in by_sr.values():
        html = render_page(lead, "Databeryl", 2026)
        used = set(re.findall(r'i\.svg(?:\?v=\w+)?#([\w-]+)', html))
        assert used and used <= ids, used - ids
    h1 = render_page(by_sr["1"], "Databeryl", 2026)
    assert "How parents could find you on Google" in h1 and "https://www.anandtuitionclasses.in" in h1
    assert "Preview · sample web address" in h1


def test_photos_exist_sized_and_labelled(by_sr):
    import re
    for lead in by_sr.values():
        html = render_page(lead, "Databeryl", 2026)
        imgs = re.findall(r"<img [^>]*>", html)
        photos = [t for t in imgs if "ph-" in t]
        assert len(photos) >= 5
        for t in photos:
            assert 'width="' in t and 'height="' in t, t
            for f in re.findall(r"assets/(ph-[\w-]+\.jpg)", t):
                assert (ROOT / "assets" / f).exists(), f
        assert sum('loading="lazy"' in t for t in photos) == len(photos) - 1   # hero loads eagerly
        assert html.count("Sample photo") >= 3
