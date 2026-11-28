"""CSV -> Lead records. Stdlib only. Theme choice comes from the domain pack."""
from __future__ import annotations

import csv
import hashlib
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .domain import Domain

COL_SR = "Sr. No."
NAME_COLS = ("Class Name", "Hotel / Restaurant Name")   # others: first header containing "name"
COL_AREA = "Area / Locality"
COL_DETAILS = "Details (Category, Rating & Timings)"
COL_ADDR = "Address"
COL_PHONE = "Mobile Number"
COL_MAPS = "Google Maps Location"

RATING_RE = re.compile(
    r"Rating:\s*(?P<r>\d+(?:\.\d+)?)\s*/\s*5\s*\(\s*(?P<n>[\d,.]+)\s*(?P<k>[kK])?(?P<plus>\+)?\s*reviews?\s*\)", re.I
)


@dataclass
class Lead:
    sr_no: str
    name: str
    area: str
    category: str
    rating: float | None
    reviews: int | None
    reviews_plus: bool
    hours: str
    website_note: str
    address: str
    phone_raw: str
    phone_e164: str | None
    maps_url: str
    slug: str
    theme: str
    variant: int
    flags: list[str] = field(default_factory=list)
    domain: str = "coaching"

    @property
    def reviews_display(self) -> str:
        if self.reviews is None:
            return ""
        return f"{self.reviews:,}{'+' if self.reviews_plus else ''}"

    @property
    def phone_display(self) -> str:
        if not self.phone_e164:
            return self.phone_raw
        d = self.phone_e164[3:]
        return f"+91 {d[:5]} {d[5:]}"


def load_env(path: str | Path = ".env") -> dict[str, str]:
    env: dict[str, str] = {}
    p = Path(path)
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    env.update({k: v for k, v in os.environ.items() if k in env or k in
                ("SALT", "AGENCY_NAME", "SENDER", "BASE_URL")})
    return env


def normalize_phone(raw: str | None) -> str | None:
    """Return +91XXXXXXXXXX or None."""
    s = re.sub(r"[\s\-]", "", raw or "")
    if s.startswith("+91") and len(s) == 13:
        s = s[3:]
    if s.startswith("0"):
        s = s[1:]
    if re.fullmatch(r"[6-9]\d{9}", s):
        return "+91" + s
    return None


def parse_details(details: str) -> dict:
    """Split on ' | ', tolerate missing parts. Raises ValueError if no category."""
    out = {"category": "", "rating": None, "reviews": None, "reviews_plus": False,
           "hours": "", "website_note": ""}
    parts = [p.strip() for p in (details or "").split(" | ") if p.strip()]
    for p in parts:
        low = p.lower()
        if low.startswith("rating"):
            m = RATING_RE.search(p)
            if m:
                out["rating"] = float(m["r"])
                n = m["n"].replace(",", "")
                if m["k"]:                      # "1.1K reviews" -> 1,100+ (Google rounds these)
                    out["reviews"] = int(round(float(n) * 1000))
                    out["reviews_plus"] = True
                else:
                    out["reviews"] = int(float(n))
                    out["reviews_plus"] = bool(m["plus"])
        elif low.startswith("timings"):
            out["hours"] = p.split(":", 1)[1].strip() if ":" in p else ""
        elif low.startswith("open") and not out["hours"]:
            out["hours"] = p
        elif low.startswith("no website"):
            out["website_note"] = p
        elif not out["category"]:
            out["category"] = p
    if not out["category"]:
        raise ValueError("details: no category")
    if out["rating"] is not None and not 0 <= out["rating"] <= 5:
        raise ValueError("details: rating out of range")
    return out


def kebab(name: str, max_len: int = 30) -> str:
    s = name.lower().replace("&", " and ").replace("'", "").replace("’", "")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    s = s[:max_len].rstrip("-")
    return s or "page"


def make_slug(salt: str, sr_no: str, name: str) -> str:
    h = hashlib.sha256(f"{salt}{sr_no}{name}".encode("utf-8")).hexdigest()[:8]
    return f"{kebab(name)}-{h}"


def name_column(fieldnames: list[str]) -> str:
    for c in NAME_COLS:
        if c in fieldnames:
            return c
    for c in fieldnames:
        if "name" in c.lower() and not c.lower().startswith("combined"):
            return c
    raise SystemExit(f"No name column found in CSV header: {fieldnames}")


def pick_variant(name: str) -> int:
    return int(hashlib.sha256(name.encode("utf-8")).hexdigest(), 16) % 4


def load_leads(csv_path: str | Path, salt: str, dom: "Domain") -> tuple[list[Lead], list[dict]]:
    if not salt:
        raise SystemExit("SALT missing: set it in .env")
    leads: list[Lead] = []
    rejects: list[dict] = []
    seen_phone: dict[str, str] = {}
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        col_name = name_column(reader.fieldnames or [])
        for row in reader:
            sr = (row.get(COL_SR) or "").strip()
            name = (row.get(col_name) or "").strip()
            try:
                if not sr or not name:
                    raise ValueError("missing sr_no or name")
                d = parse_details(row.get(COL_DETAILS) or "")
            except ValueError as e:
                rejects.append({"sr_no": sr, "name": name, "reason": str(e)})
                continue
            phone_raw = (row.get(COL_PHONE) or "").strip()
            e164 = normalize_phone(phone_raw)
            flags = [] if e164 else ["invalid_phone"]
            if e164 and e164 in seen_phone:
                rejects.append({"sr_no": sr, "name": name,
                                "reason": f"duplicate phone of sr_no {seen_phone[e164]}"})
                continue
            if e164:
                seen_phone[e164] = sr
            if d["rating"] is None:
                flags.append("no_rating")
            leads.append(Lead(
                sr_no=sr, name=name, area=(row.get(COL_AREA) or "").strip(),
                address=(row.get(COL_ADDR) or "").strip(), phone_raw=phone_raw,
                phone_e164=e164, maps_url=(row.get(COL_MAPS) or "").strip(),
                slug=make_slug(salt, sr, name), theme=dom.theme_for(d["category"]),
                variant=pick_variant(name), flags=flags, domain=dom.name, **d,
            ))
    return leads, rejects


def write_rejects(rejects: list[dict], path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["sr_no", "name", "reason"])
        w.writeheader()
        w.writerows(rejects)
