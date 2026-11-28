"""Domain packs: domains/<name>/ holds everything domain-specific.

    domain.toml      copy, themes + palettes, photos, message rules, detection keywords
    theme.css        extra CSS for this domain only (may reference its own photos by file name)
    messages/        hinglish.txt, en.txt  (Jinja, plain text)
    assets/          optimised photos (published to docs/assets/<name>/)
    images/          source photos (gitignored)  -> `build.py images <name>`
    leads/           lead CSVs (gitignored)
    fixture.csv      3-5 hand-written rows used by the tests
    prompts.md       how the photos were generated

Folders starting with "_" (e.g. _template) are not real domains.
"""
from __future__ import annotations

import re
import shutil
import tomllib
from dataclasses import dataclass
from pathlib import Path

from .config import DOMAINS_DIR

NAME_RE = re.compile(r"^[a-z][a-z0-9-]{1,30}$")
_cache: dict[tuple[str, str], "Domain"] = {}


@dataclass
class Domain:
    name: str
    root: Path
    cfg: dict

    @property
    def prefix(self) -> str:
        """URL folder under the site root ("" = pages live at the root, used by coaching for links already sent)."""
        return str(self.cfg.get("url_prefix", "")).strip("/")

    @property
    def rules(self) -> dict:
        return self.cfg.get("messages", {})

    def pages_dir(self, docs: Path) -> Path:
        return docs / self.prefix if self.prefix else docs

    def rel(self) -> str:
        """Relative path from a page (docs/[prefix/]<slug>/index.html) back to docs/."""
        return "../" * (2 if self.prefix else 1)

    def theme_for(self, category: str) -> str:
        low = category.lower()
        themes = self.cfg["themes"]
        for t in themes:
            if any(k in low for k in t.get("match", [])):
                return t["name"]
        return next((t["name"] for t in themes if not t.get("match")), themes[-1]["name"])

    def theme(self, name: str) -> dict:
        return next(t for t in self.cfg["themes"] if t["name"] == name)

    def looks_like(self, category: str) -> bool:
        low = category.lower()
        return any(k in low for k in self.cfg.get("detect", []))

    def copy(self, name: str) -> dict:
        c = dict(self.cfg["copy"])
        c["enquiry_text"] = c["enquiry_text"].format(name=name)
        return c

    def sample(self, theme: str, area: str) -> dict:
        t = self.theme(theme)
        where = area or "your area"
        return {"title": t["title"], "items": t["items"], "why": [w.format(area=where) for w in t["why"]]}

    def theme_css(self) -> str:
        lines = [f'[data-theme={t["name"]}][data-v="{i}"]{{--p:{p};--d:{d};--a:{a}}}'
                 for t in self.cfg["themes"] for i, (p, d, a) in enumerate(t["palettes"])]
        extra = self.root / "theme.css"
        return "\n".join(lines) + "\n" + (extra.read_text("utf-8") if extra.exists() else "")


def list_domains(base: Path = DOMAINS_DIR) -> list[str]:
    if not base.exists():
        return []
    return sorted(d.name for d in base.iterdir()
                  if d.is_dir() and not d.name.startswith("_") and (d / "domain.toml").exists())


def load_domain(name: str, base: Path = DOMAINS_DIR) -> Domain:
    key = (str(base), name)
    if key not in _cache:
        f = base / name / "domain.toml"
        if not f.exists():
            raise SystemExit(f"Unknown domain '{name}'. Available: {', '.join(list_domains(base)) or 'none'}")
        with open(f, "rb") as fh:
            cfg = tomllib.load(fh)
        _cache[key] = Domain(name, base / name, cfg)
    return _cache[key]


def new_domain(name: str, base: Path = DOMAINS_DIR) -> Path:
    """Scaffold domains/<name>/ from domains/_template/."""
    if not NAME_RE.match(name):
        raise SystemExit("Domain name: lowercase letters, digits and dashes, e.g. 'gym' or 'beauty-salon'")
    dst = base / name
    if dst.exists():
        raise SystemExit(f"domains/{name} already exists")
    shutil.copytree(base / "_template", dst)
    for f in dst.rglob("*"):
        if f.is_file() and f.suffix in {".toml", ".md", ".txt", ".css", ".csv"}:
            f.write_text(f.read_text("utf-8").replace("__DOMAIN__", name), "utf-8")
    return dst
