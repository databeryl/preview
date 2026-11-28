"""Outreach messages: render, validate, rank, export. Sending stays manual."""
from __future__ import annotations

import csv
import math
import re
from pathlib import Path
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from . import manifest as mf
from .config import ROOT, Config
from .parse import Lead

FIELDS = ["priority_rank", "batch_day", "sr_no", "lead_id", "name", "area", "phone_e164", "preview_url", "message",
          "wa_link", "status", "sent_at", "notes"]
FLAG_FIELDS = ["sr_no", "lead_id", "name", "reason"]
MAX_LEN = 700
BATCH = 20
GREAT_RATING = 4.5
BANNED = re.compile(r"\b(free|guarantee\w*|unlimited|lifetime)\b", re.I)
PRICE = re.compile(r"₹|\brs\.?\s*\d|\binr\b|\brupees?\b|\d\s*/-|\$\s*\d", re.I)

# Plain-text WhatsApp messages, not HTML: autoescape is deliberately off here (on for pages).
_env = Environment(loader=FileSystemLoader(str(ROOT / "templates" / "messages")), autoescape=False,
                   undefined=StrictUndefined)


def render_message(lead: Lead, lang: str, sender: str, agency: str, link: str) -> str:
    """Full version first; if over MAX_LEN (long names), fall back to the short variant."""
    t = _env.get_template(f"{lead.domain}/{lang}.txt")
    ctx = dict(name=lead.name, sender=sender, agency=agency, link=link, area=lead.area,
               rating=f"{lead.rating:.1f}" if lead.rating is not None else "",
               reviews=lead.reviews_display or "0",
               great=(lead.rating or 0) >= GREAT_RATING and bool(lead.reviews))
    msg = ""
    for short in (False, True):
        msg = re.sub(r"\s+", " ", t.render(short=short, **ctx)).strip()
        if len(msg) <= MAX_LEN:
            break
    return msg


def validate(msg: str, name: str, link: str) -> list[str]:
    errs = []
    low = msg.lower()
    if len(msg) > MAX_LEN:
        errs.append(f"too long ({len(msg)}>{MAX_LEN})")
    if msg.count("?") != 1:
        errs.append(f"needs exactly one '?' (has {msg.count('?')})")
    if not name or name not in msg:
        errs.append("business name missing")
    if not link or link not in msg:
        errs.append("link missing")
    if m := BANNED.search(msg):
        errs.append(f"banned word: {m.group(0)}")
    if m := PRICE.search(msg):
        errs.append(f"price mention: {m.group(0)}")
    if "sample" not in low or "google listing" not in low:
        errs.append("must say it is a sample made from public listing info")
    return errs


def wa_link(e164: str, msg: str) -> str:
    return f"https://wa.me/{e164.lstrip('+')}?text={quote(msg, safe='')}"


def priority(lead: Lead) -> float:
    return (lead.rating or 0.0) * math.log10((lead.reviews or 0) + 1)


def read_rows(path: str | Path) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    with open(p, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write_rows(path: str | Path, rows: list[dict], fields: list[str]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    # utf-8-sig so Excel shows Hinglish/₹ correctly.
    with open(p, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def sync_from_csv(cfg: Config, m: dict, now=None) -> None:
    """Pull user-edited status/sent_at/notes from out/messages.csv into the manifest."""
    now = now or mf.now_utc()
    rows = [r for sheet in cfg.sheets() for r in read_rows(sheet)]
    for r in rows:
        e = m["leads"].get((r.get("lead_id") or r.get("sr_no") or "").strip())
        if not e or e.get("status") in mf.INACTIVE:
            continue
        st = (r.get("status") or "").strip().lower()
        if st and st != e.get("status"):
            e["status"] = st
            e["status_updated"] = mf.iso(now)
        for k in ("sent_at", "notes"):
            if (r.get(k) or "").strip():
                e[k] = r[k].strip()


def mark_rows(cfg: Config, keys: set[str], status: str) -> None:
    for sheet in cfg.sheets():
        rows = read_rows(sheet)
        hit = False
        for r in rows:
            if (r.get("lead_id") or r.get("sr_no")) in keys:
                r.update(status=status, message="", wa_link="", preview_url="", priority_rank="", batch_day="")
                hit = True
        if hit:
            write_rows(sheet, rows, FIELDS)


def _sort_key(t):
    sr = t[1].sr_no
    return (-t[0], int(sr) if sr.isdigit() else 10**9, sr)


def generate(cfg: Config, leads: list[Lead], m: dict, lang: str) -> tuple[list[dict], list[dict]]:
    ok, flagged, inactive = [], [], []
    for lead in leads:
        e = m["leads"].get(lead.key, {})
        status = e.get("status") or "pending"
        base = {"sr_no": lead.sr_no, "lead_id": lead.key, "name": lead.name, "area": lead.area,
                "phone_e164": lead.phone_e164 or "", "status": status,
                "sent_at": e.get("sent_at", ""), "notes": e.get("notes", "")}
        if status in mf.INACTIVE:
            inactive.append(base)
            continue
        if not e.get("page") or e.get("slug") != lead.slug:
            flagged.append({"sr_no": lead.sr_no, "lead_id": lead.key, "name": lead.name, "reason": "page not built"})
            continue
        if not lead.phone_e164:
            flagged.append({"sr_no": lead.sr_no, "lead_id": lead.key, "name": lead.name, "reason": "invalid phone"})
            continue
        link = f"{cfg.base_url}/{lead.slug}/"
        msg = render_message(lead, lang, cfg.sender, cfg.agency, link)
        errs = validate(msg, lead.name, link)
        if errs:
            flagged.append({"sr_no": lead.sr_no, "lead_id": lead.key, "name": lead.name, "reason": "; ".join(errs)})
            continue
        if not base["notes"] and "instagram" in lead.website_note.lower():
            base["notes"] = "Has Instagram"
        ok.append((priority(lead), lead, dict(base, preview_url=link, message=msg,
                                              wa_link=wa_link(lead.phone_e164, msg))))
    ok.sort(key=_sort_key)
    rows = [dict(r, priority_rank=i, batch_day=math.ceil(i / BATCH)) for i, (_, _, r) in enumerate(ok, 1)]
    return rows + inactive, flagged
