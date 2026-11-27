import pytest

from sitegen.parse import (kebab, load_leads, make_slug, normalize_phone, parse_details,
                           pick_theme, pick_variant)
from tests.conftest import FIXTURE, SALT


@pytest.mark.parametrize("raw,expected", [
    ("095118 03405", "+919511803405"),
    ("98220-12345", "+919822012345"),
    ("9822012345", "+919822012345"),
    ("+91 98220 12345", "+919822012345"),
    ("12345", None),
    ("5822012345", None),       # must start 6-9
    ("00982201234", None),      # only one leading 0 removed
    ("", None),
    (None, None),
])
def test_normalize_phone(raw, expected):
    assert normalize_phone(raw) == expected


def test_details_full_with_plus_reviews():
    d = parse_details("Computer & Technical Classes | Rating: 4.8/5 (1,500+ reviews) | "
                      "Timings: Open 24 hours | No Website (Instagram only)")
    assert d["category"] == "Computer & Technical Classes"
    assert d["rating"] == 4.8 and d["reviews"] == 1500 and d["reviews_plus"]
    assert d["hours"] == "Open 24 hours"
    assert d["website_note"] == "No Website (Instagram only)"


def test_details_hours_unlisted_and_missing_rating():
    d = parse_details("Spoken English Classes | Timings: Open (Hours unlisted)")
    assert d["hours"] == "Open (Hours unlisted)"
    assert d["rating"] is None and d["reviews"] is None


def test_details_empty_raises():
    with pytest.raises(ValueError):
        parse_details("")


def test_slug_stable_and_shaped():
    a = make_slug(SALT, "2", "Raj's Computer & MS-CIT Centre")
    assert a == make_slug(SALT, "2", "Raj's Computer & MS-CIT Centre")
    assert a != make_slug("other", "2", "Raj's Computer & MS-CIT Centre")
    base, h = a.rsplit("-", 1)
    assert len(h) == 8 and len(base) <= 30
    assert base.startswith("rajs-computer-and-ms-cit")


def test_kebab_edge():
    assert kebab("Bright <Future> Classes") == "bright-future-classes"
    assert kebab("!!!") == "class"


def test_theme_and_variant():
    assert pick_theme("Computer & Technical Classes") == "tech"
    assert pick_theme("MS-CIT Training") == "tech"
    assert pick_theme("IELTS Coaching") == "language"
    assert pick_theme("School Tuition Classes") == "academic"
    assert pick_variant("X") == pick_variant("X") and 0 <= pick_variant("X") < 4


def test_load_fixture(loaded):
    leads, rejects = loaded
    by_sr = {l.sr_no: l for l in leads}
    assert set(by_sr) == {"1", "2", "4"}
    reasons = {r["sr_no"]: r["reason"] for r in rejects}
    assert "duplicate phone of sr_no 2" == reasons["3"]
    assert "no category" in reasons["5"]
    assert by_sr["1"].phone_e164 == "+919511803405"
    assert by_sr["2"].reviews_display == "1,500+"
    assert by_sr["2"].theme == "tech"
    assert by_sr["4"].phone_e164 is None and "invalid_phone" in by_sr["4"].flags
    assert "no_rating" in by_sr["4"].flags
    assert by_sr["4"].name == "Bright <Future> Classes"  # escaping happens at render


def test_slugs_stable_across_loads():
    a = [l.slug for l in load_leads(FIXTURE, SALT)[0]]
    b = [l.slug for l in load_leads(FIXTURE, SALT)[0]]
    assert a == b and len(set(a)) == len(a)
