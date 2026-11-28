"""Publish shared + domain assets under content-hashed (immutable) file names.

A published file is never overwritten: changing a source file produces a new name, so pages that are
already live keep pointing at exactly the files they were built with. Only rebuilding a domain moves
its pages to the new files. Returns a map  logical name -> path relative to docs/.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from .config import ROOT, Config
from .domain import Domain

CORE_DIR = ROOT / "assets"                       # shared engine assets
CORE_FILES = ("site.css", "i.svg", "agency-logo.jpg")
INDEX_HTML = ('<!doctype html><html lang="en"><meta charset="utf-8">'
              '<meta name="robots" content="noindex,nofollow"><title>Previews</title>'
              '<p>Concept previews.</p></html>\n')


def short_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:8]


TEXT_SUFFIXES = {".css", ".svg", ".html", ".txt"}


def _norm(suffix: str, data: bytes) -> bytes:
    """LF line endings for text files so hashes are identical on every machine/checkout."""
    return data.replace(b"\r\n", b"\n") if suffix in TEXT_SUFFIXES else data


def _put(dest: Path, stem: str, suffix: str, data: bytes) -> str:
    data = _norm(suffix, data)
    name = f"{stem}-{short_hash(data)}{suffix}"
    p = dest / name
    if not p.exists():
        dest.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    return name


def publish(cfg: Config, dom: Domain) -> dict[str, str]:
    amap: dict[str, str] = {}
    for fn in CORE_FILES:
        f = CORE_DIR / fn
        amap[fn] = "assets/core/" + _put(cfg.docs / "assets" / "core", f.stem, f.suffix, f.read_bytes())
    ddir = cfg.docs / "assets" / dom.name
    local: dict[str, str] = {}
    src = dom.root / "assets"
    if src.exists():
        for f in sorted(src.iterdir()):
            if f.is_file() and not f.name.startswith("."):
                local[f.name] = _put(ddir, f.stem, f.suffix, f.read_bytes())
                amap[f.name] = f"assets/{dom.name}/{local[f.name]}"
    css = re.sub(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)",
                 lambda m: f"url({local.get(m.group(1), m.group(1))})", dom.theme_css())
    amap["theme.css"] = f"assets/{dom.name}/" + _put(ddir, "theme", ".css", css.encode("utf-8"))
    cfg.docs.mkdir(parents=True, exist_ok=True)
    if not (cfg.docs / ".nojekyll").exists():
        (cfg.docs / ".nojekyll").write_text("")
    if not (cfg.docs / "index.html").exists():
        (cfg.docs / "index.html").write_text(INDEX_HTML, encoding="utf-8", newline="\n")
    return amap


def core_fingerprint() -> str:
    return " ".join(f"{fn}={short_hash(_norm(Path(fn).suffix, (CORE_DIR / fn).read_bytes()))}" for fn in CORE_FILES)
