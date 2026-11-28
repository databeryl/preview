"""Lead -> static HTML page under docs/<slug>/index.html."""
from __future__ import annotations

import hashlib
import re
import shutil
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader

from . import manifest as mf
from .config import ROOT, Config
from .content import domain_copy, sample_for
from .parse import Lead, kebab

MAPS_OK = re.compile(r"^https://(www\.)?google\.[a-z.]+/maps[/?]|^https://maps\.(google\.[a-z.]+|app\.goo\.gl)/")
INDEX_HTML = ('<!doctype html><html lang="en"><meta charset="utf-8">'
              '<meta name="robots" content="noindex,nofollow"><title>Previews</title>'
              '<p>Concept previews.</p></html>\n')

_env: Environment | None = None
_av: str | None = None


def asset_version() -> str:
    """Short hash of shared assets; appended as ?v= so phones never mix a new page with a cached old CSS."""
    global _av
    if _av is None:
        h = hashlib.sha256()
        for f in sorted((ROOT / "assets").iterdir()):
            if f.is_file():
                h.update(f.read_bytes())
        _av = h.hexdigest()[:8]
    return _av


def env() -> Environment:
    global _env
    if _env is None:
        _env = Environment(loader=FileSystemLoader(str(ROOT / "templates")),
                           autoescape=True, trim_blocks=True, lstrip_blocks=True)
    return _env


def maps_link(lead: Lead) -> str:
    if MAPS_OK.match(lead.maps_url):
        return lead.maps_url
    return "https://www.google.com/maps/search/?api=1&query=" + quote(f"{lead.name}, {lead.address}")


def wa_page_link(lead: Lead) -> str:
    return f"https://wa.me/{lead.phone_e164[1:]}" if lead.phone_e164 else ""


def minify(html: str) -> str:
    html = re.sub(r">\s+<", "><", html)
    return re.sub(r"\s{2,}", " ", html).strip() + "\n"


def monogram(name: str) -> str:
    words = re.findall(r"[A-Za-z0-9]+", name.replace("'", "").replace("’", ""))
    return "".join(w[0] for w in words[:2]).upper() or "•"


def sample_domain(name: str) -> str:
    """Illustrative web address for the Google-search preview (labelled 'sample' on the page)."""
    return (kebab(name, 24).replace("-", "") or "yourclass") + ".in"


def render_page(lead: Lead, agency: str, year: int) -> str:
    r = lead.rating
    html = env().get_template("page.html.j2").render(
        lead=lead, agency=agency, year=year, wa=wa_page_link(lead), maps=maps_link(lead),
        sample=sample_for(lead.theme, lead.area, lead.domain), dm=domain_copy(lead.domain, lead.name), mono=monogram(lead.name), domain=sample_domain(lead.name), av=asset_version(),
        rating=f"{r:.1f}" if r is not None else "",
        rclass=int(round((r or 0) * 2)) * 5)
    return minify(html)


def write_static(cfg: Config) -> None:
    (cfg.docs / "assets").mkdir(parents=True, exist_ok=True)
    for f in (ROOT / "assets").iterdir():
        if f.is_file():
            shutil.copyfile(f, cfg.docs / "assets" / f.name)
    (cfg.docs / ".nojekyll").write_text("")
    (cfg.docs / "index.html").write_text(INDEX_HTML, encoding="utf-8", newline="\n")


def build_pages(cfg: Config, leads: list[Lead], m: dict, only: list[str] | None, now) -> tuple[list, list]:
    write_static(cfg)
    entries = m["leads"]
    stop_phones = {e.get("phone") for e in entries.values() if e.get("status") == "stop" and e.get("phone")}
    built, skipped = [], []
    for lead in leads:
        if only and lead.sr_no not in only and lead.key not in only:
            continue
        e = entries.get(lead.key, {})
        st = e.get("status")
        if st == "stop" or (lead.phone_e164 and lead.phone_e164 in stop_phones):
            skipped.append(lead.key)
            continue
        if st == "pruned" and not only:
            skipped.append(lead.key)
            continue
        if e.get("slug") and e["slug"] != lead.slug:
            shutil.rmtree(cfg.docs / e["slug"], ignore_errors=True)
        d = cfg.docs / lead.slug
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(render_page(lead, cfg.agency, now.year), encoding="utf-8", newline="\n")
        if not e or st == "pruned":
            e = {"built_at": mf.iso(now), "status": "pending"}
        e.update(slug=lead.slug, name=lead.name, phone=lead.phone_e164 or "", flags=lead.flags,
                 page=True, last_built=mf.iso(now))
        e["domain"] = lead.domain
        entries[lead.key] = e
        built.append(lead.key)
    return built, skipped
