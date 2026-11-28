"""Static checks over docs/ and out/messages.csv."""
from __future__ import annotations

import re
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

from . import manifest as mf
from .config import Config
from .messages import read_rows, validate

PAGE_MAX = 10 * 1024
CSS_MAX = 16 * 1024
ASSET_MAX = 160 * 1024
WA_RE = re.compile(r"^https://wa\.me/91[6-9]\d{9}\?text=[A-Za-z0-9%._~-]+$")
RES_ATTRS = {"img": ("src", "srcset"), "script": ("src",), "iframe": ("src",), "link": ("href",),
             "source": ("src", "srcset"), "video": ("src", "poster"), "audio": ("src",), "embed": ("src",),
             "object": ("data",), "track": ("src",), "input": ("src",), "image": ("href",),
             "use": ("href", "xlink:href")}
BANNED_TAGS = {"script", "iframe", "frame", "embed", "object", "base"}
CSS_EXT = re.compile(r"@import[^;]*|url\(\s*['\"]?(?:https?:)?//[^)]*\)", re.I)


def _is_ext(u: str) -> bool:
    return u.strip().lower().startswith(("http:", "https:", "//"))


class _Scan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ext: list[str] = []
        self.refs: list[str] = []
        self.anchors: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag in BANNED_TAGS:
            self.ext.append(f"<{tag}> not allowed")
        for k in RES_ATTRS.get(tag, ()):
            for part in a.get(k, "").split(","):
                u = part.strip().split(" ")[0]
                if not u or u.startswith("data:"):
                    continue
                (self.ext if _is_ext(u) else self.refs).append(f"{tag}[{k}]={u}" if _is_ext(u) else u)
        if "url(" in a.get("style", ""):
            self.ext.append("inline style url() not allowed")
        if any(k.startswith("on") for k in a):
            self.ext.append(f"<{tag}> inline JS handler not allowed")
        if tag == "a" and a.get("href"):
            self.anchors.append(a["href"])
        if tag == "form":
            act = a.get("action", "")
            if not act.startswith("https://wa.me/"):
                self.ext.append(f"<form> action must be https://wa.me/: {act[:40]}")

    handle_startendtag = handle_starttag


def scan(html: str) -> _Scan:
    s = _Scan()
    s.feed(html)
    s.ext += [f"css: {m.group(0)}" for m in CSS_EXT.finditer(html)]
    return s


def external_requests(html: str) -> list[str]:
    return scan(html).ext


def css_external(css: str) -> list[str]:
    return [f"css: {m.group(0)}" for m in CSS_EXT.finditer(css)]


def verify_all(cfg: Config) -> tuple[list[str], dict]:
    errs: list[str] = []
    stats = {"pages": 0, "max_page_bytes": 0, "css_bytes": 0, "wa_links": 0}
    css_p = cfg.docs / "assets" / "site.css"
    if not css_p.exists():
        errs.append("missing docs/assets/site.css")
    else:
        b = css_p.read_bytes()
        stats["css_bytes"] = len(b)
        if len(b) > CSS_MAX:
            errs.append(f"site.css {len(b)}B > {CSS_MAX}B")
        errs += css_external(b.decode("utf-8"))
    if not (cfg.docs / ".nojekyll").exists():
        errs.append("missing docs/.nojekyll")
    sprite_ids: set[str] = set()
    for f in sorted((cfg.docs / "assets").glob("*")):
        if f.stat().st_size > ASSET_MAX:
            errs.append(f"assets/{f.name}: {f.stat().st_size}B > {ASSET_MAX}B")
        if f.suffix == ".svg":
            txt = f.read_text("utf-8")
            if re.search(r"(?:href|src)\s*=\s*[\"'](?:https?:)?//", txt) or CSS_EXT.search(txt):
                errs.append(f"assets/{f.name}: external reference")
            sprite_ids |= {f"{f.name}#{i}" for i in re.findall(r'id="([^"]+)"', txt)}

    m = mf.load(cfg.manifest_path)
    live = {e["slug"] for e in m["leads"].values() if e.get("page") and e.get("slug")}
    for page in sorted(cfg.docs.glob("*/index.html")):
        rel = page.parent.name
        if rel == "assets":
            continue
        b = page.read_bytes()
        html = b.decode("utf-8")
        stats["pages"] += 1
        stats["max_page_bytes"] = max(stats["max_page_bytes"], len(b))
        if rel not in live:
            errs.append(f"{rel}: orphan page (not live in manifest)")
        if len(b) > PAGE_MAX:
            errs.append(f"{rel}: {len(b)}B > {PAGE_MAX}B")
        s = scan(html)
        errs += [f"{rel}: {x}" for x in s.ext]
        if '<meta name="robots" content="noindex,nofollow">' not in html:
            errs.append(f"{rel}: robots noindex missing")
        if "Unofficial concept preview prepared by" not in html:
            errs.append(f"{rel}: disclaimer missing")
        refs = list(s.refs)
        for h in s.anchors:
            scheme = urlsplit(h).scheme
            if scheme in ("https", "tel"):
                continue
            if scheme:
                errs.append(f"{rel}: bad link scheme {h[:40]}")
            else:
                refs.append(h)
        for u in refs:
            sp = urlsplit(u)
            path = unquote(sp.path)
            if path and not (page.parent / path).resolve().exists():
                errs.append(f"{rel}: broken link {u}")
            elif path.endswith(".svg") and sp.fragment and f"{path.rsplit('/', 1)[-1]}#{sp.fragment}" not in sprite_ids:
                errs.append(f"{rel}: missing svg symbol {u}")

    for sr, e in m["leads"].items():
        exists = bool(e.get("slug")) and (cfg.docs / e["slug"] / "index.html").exists()
        if e.get("page") and not exists:
            errs.append(f"sr {sr}: manifest says page exists but it is missing")
        if e.get("status") in mf.INACTIVE and exists:
            errs.append(f"sr {sr}: status {e['status']} but page still published")

    for r in (r for sheet in cfg.sheets() for r in read_rows(sheet)):
        link = r.get("wa_link") or ""
        if not link:
            continue
        stats["wa_links"] += 1
        sr = r.get("lead_id") or r.get("sr_no")
        if not WA_RE.match(link):
            errs.append(f"sr {sr}: bad wa.me format")
        else:
            if not link.startswith(f"https://wa.me/{r.get('phone_e164', '').lstrip('+')}?"):
                errs.append(f"sr {sr}: wa.me number != phone_e164")
            if unquote(link.split("?text=", 1)[1]) != r.get("message"):
                errs.append(f"sr {sr}: wa.me text != message")
        errs += [f"sr {sr}: {x}" for x in validate(r.get("message", ""), r.get("name", ""),
                                                   r.get("preview_url", ""))]
        url = r.get("preview_url", "")
        slug = url.rstrip("/").rsplit("/", 1)[-1]
        if not url.startswith(cfg.base_url + "/") or not (cfg.docs / slug / "index.html").exists():
            errs.append(f"sr {sr}: preview_url does not map to a built page")
    return errs, stats
