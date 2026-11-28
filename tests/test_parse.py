import pytest

from sitegen.parse import kebab, load_leads, make_slug, name_column, normalize_phone, parse_details, pick_variant
from tests.conftest import SALT, fixture_csv


@pytest.mark.parametrize("raw,expected", [
    ("095118 03405", "+919511803405"), ("98220-12345", "+919822012345"), ("9822012345", "+919822012345"),
    ("+91 98220 12345", "+919822012345"), ("12345", None), ("5822012345", None), ("00982201234", None),
    ("", None), (None, None),
])
def test_normalize_phone(raw, expected):
    assert normalize_phone(raw) == expected


def test_details_full_with_plus_reviews():
    d = parse_details("Computer & Technical Classes | Rating: 4.8/5 (1,500+ reviews) | "
                      "Timings: Open 24 hours | No Website (Instagram only)")
    assert d["category"] == "Computer & Technical Classes"
    assert d["rating"] == 4.8 and d["reviews"] == 1500 and d["reviews_plus"]
    assert d["hours"] == "Open 24 hours" and d["website_note"] == "No Website (Instagram only)"


def test_details_k_reviews_and_bare_open():
    d = parse_details("Pure Veg Restaurant | Rating: 4.5/5 (1.1K reviews) | Open | No Website")
    assert d["reviews"] == 1100 and d["reviews_plus"] and d["hours"] == "Open"


def test_details_hours_unlisted_and_missing_rating():
    d = parse_details("Spoken English Classes | Timings: Open (Hours unlisted)")
    assert d["hours"] == "Open (Hours unlisted)" and d["rating"] is None


def test_details_empty_raises():
    with pytest.raises(ValueError):
        parse_details("")


def test_slug_stable_and_shaped():
    a = make_slug(SALT, "2", "Raj's Computer & MS-CIT Centre")
    assert a == make_slug(SALT, "2", "Raj's Computer & MS-CIT Centre") != make_slug("x", "2", "Raj's Computer & MS-CIT Centre")
    base, h = a.rsplit("-", 1)
    assert len(h) == 8 and len(base) <= 30 and base.startswith("rajs-computer-and-ms-cit")


def test_kebab_edge():
    assert kebab("Bright <Future> Classes") == "bright-future-classes" and kebab("!!!") == "page"


def test_name_column():
    assert name_column(["Sr. No.", "Class Name"]) == "Class Name"
    assert name_column(["Sr. No.", "Hotel / Restaurant Name"]) == "Hotel / Restaurant Name"
    assert name_column(["Sr. No.", "Gym Name", "Combined Summary (Name, Address & Mobile)"]) == "Gym Name"


def test_themes_come_from_domain(coaching, food):
    assert coaching.theme_for("Computer & Technical Classes") == "tech"
    assert coaching.theme_for("MS-CIT Training") == "tech"
    assert coaching.theme_for("IELTS Coaching") == "language"
    assert coaching.theme_for("School Tuition Classes") == "academic"
    assert food.theme_for("Pure Veg Dining Hall") == "food"
    assert pick_variant("X") == pick_variant("X") and 0 <= pick_variant("X") < 4


def test_load_coaching_fixture(coaching):
    leads, rejects = load_leads(fixture_csv("coaching"), SALT, coaching)
    by = {l.sr_no: l for l in leads}
    assert set(by) == {"1", "2", "4"}
    reasons = {r["sr_no"]: r["reason"] for r in rejects}
    assert reasons["3"] == "duplicate phone of sr_no 2" and "no category" in reasons["5"]
    assert by["1"].phone_e164 == "+919511803405" and by["2"].reviews_display == "1,500+"
    assert by["2"].theme == "tech" and all(l.domain == "coaching" for l in leads)
    assert by["4"].phone_e164 is None and {"invalid_phone", "no_rating"} <= set(by["4"].flags)


def test_load_food_fixture(food):
    leads, rejects = load_leads(fixture_csv("food"), SALT, food)
    by = {l.sr_no: l for l in leads}
    assert not rejects and all(l.domain == "food" and l.theme == "food" for l in leads)
    assert by["1"].reviews_display == "1,100+" and by["2"].hours == "Open" and by["3"].rating is None


def test_slugs_stable_across_loads(coaching):
    a = [l.slug for l in load_leads(fixture_csv("coaching"), SALT, coaching)[0]]
    assert a == [l.slug for l in load_leads(fixture_csv("coaching"), SALT, coaching)[0]] and len(set(a)) == len(a)
