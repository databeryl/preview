"""out/manifest.json: per-lead page + outreach state, keyed by sr_no."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

STATUSES = ("pending", "sent", "replied", "interested", "declined", "stop", "pruned")
INACTIVE = {"stop", "pruned"}


def now_utc() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def iso(t: dt.datetime) -> str:
    return t.isoformat()


def parse_time(s: str | None) -> dt.datetime | None:
    if not s:
        return None
    try:
        t = dt.datetime.fromisoformat(s.strip())
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def load(path: str | Path) -> dict:
    p = Path(path)
    return json.loads(p.read_text("utf-8")) if p.exists() else {"leads": {}}


def save(m: dict, path: str | Path) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(m, indent=1, ensure_ascii=False, sort_keys=True), "utf-8")
