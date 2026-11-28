from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .parse import load_env

ROOT = Path(__file__).resolve().parent.parent
SENDER_PLACEHOLDER = "YourName"


@dataclass
class Config:
    salt: str
    agency: str
    sender: str
    base_url: str
    leads_csv: Path
    docs: Path
    out: Path

    @property
    def manifest_path(self) -> Path:
        return self.out / "manifest.json"

    @property
    def messages_path(self) -> Path:          # coaching sheet (original name kept)
        return self.out / "messages.csv"

    def sheet(self, domain: str) -> Path:
        return self.messages_path if domain == "coaching" else self.out / f"messages-{domain}.csv"

    def flagged_sheet(self, domain: str) -> Path:
        return self.out / ("messages_flagged.csv" if domain == "coaching" else f"messages_flagged-{domain}.csv")

    def sheets(self) -> list[Path]:
        return [p for p in sorted(self.out.glob("messages*.csv")) if "flagged" not in p.name]


def from_env(root: Path = ROOT) -> Config:
    e = load_env(root / ".env")
    return Config(
        salt=e.get("SALT", ""),
        agency=e.get("AGENCY_NAME", "Databeryl"),
        sender=e.get("SENDER", ""),
        base_url=e.get("BASE_URL", "").rstrip("/"),
        leads_csv=root / e.get("LEADS_CSV", "leads.csv"),
        docs=root / "docs",
        out=root / "out",
    )
