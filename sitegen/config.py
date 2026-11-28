from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .parse import load_env

ROOT = Path(__file__).resolve().parent.parent
DOMAINS_DIR = ROOT / "domains"
SENDER_PLACEHOLDER = "YourName"


@dataclass
class Config:
    salt: str
    agency: str
    sender: str
    base_url: str
    docs: Path
    out: Path
    domains_dir: Path = field(default=DOMAINS_DIR)

    # Every domain keeps its own state under out/<domain>/ so domains never touch each other.
    def manifest(self, domain: str) -> Path:
        return self.out / domain / "manifest.json"

    def sheet(self, domain: str) -> Path:
        return self.out / domain / "messages.csv"

    def flagged_sheet(self, domain: str) -> Path:
        return self.out / domain / "messages_flagged.csv"

    def rejects(self, domain: str) -> Path:
        return self.out / domain / "rejects.csv"

    def page_url(self, prefix: str, slug: str) -> str:
        return f"{self.base_url}/{prefix + '/' if prefix else ''}{slug}/"


def from_env(root: Path = ROOT) -> Config:
    e = load_env(root / ".env")
    return Config(
        salt=e.get("SALT", ""),
        agency=e.get("AGENCY_NAME", "Databeryl"),
        sender=e.get("SENDER", ""),
        base_url=e.get("BASE_URL", "").rstrip("/"),
        docs=root / "docs",
        out=root / "out",
    )
