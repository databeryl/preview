"""One command for a full round: tests -> build pages -> messages -> verify -> push -> summary.

Usage (from the project folder):
    .venv\\Scripts\\python run.py                      # use LEADS_CSV from .env
    .venv\\Scripts\\python run.py "New Leads.csv"      # switch to a new list (saved into .env)
Options:
    --lang en        English messages instead of Hinglish
    --no-push        build + check only; don't commit/push docs/
    --no-open        don't open out/messages.csv at the end
    --accept-renames allow a Sr. No. whose class name changed (only for spelling fixes)
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from sitegen import cli  # noqa: E402
from sitegen.config import SENDER_PLACEHOLDER, from_env  # noqa: E402
from sitegen.messages import read_rows  # noqa: E402
from sitegen.parse import load_leads  # noqa: E402


def say(msg: str) -> None:
    print(msg, flush=True)


def stop(msg: str) -> int:
    say(f"\nSTOPPED: {msg}\nNothing was pushed.")
    return 1


def set_env(key: str, value: str) -> None:
    env = ROOT / ".env"
    lines = env.read_text("utf-8").splitlines() if env.exists() else []
    out, done = [], False
    for line in lines:
        if line.split("=", 1)[0].strip() == key:
            out.append(f"{key}={value}")
            done = True
        else:
            out.append(line)
    if not done:
        out.append(f"{key}={value}")
    env.write_text("\n".join(out) + "\n", "utf-8")


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build previews + messages for a leads CSV and publish them.")
    ap.add_argument("csv", nargs="?", help="leads CSV to use (saved as LEADS_CSV in .env)")
    ap.add_argument("--lang", choices=["hinglish", "en"], default="hinglish")
    ap.add_argument("--no-push", action="store_true")
    ap.add_argument("--no-open", action="store_true")
    ap.add_argument("--accept-renames", action="store_true")
    a = ap.parse_args(argv)

    say("== 1/6 Setup")
    if a.csv:
        p = Path(a.csv).expanduser().resolve()
        if not p.exists():
            return stop(f"CSV not found: {p}")
        try:
            value = str(p.relative_to(ROOT))
        except ValueError:
            value = str(p)
        set_env("LEADS_CSV", value)
        say(f"LEADS_CSV set to: {value}")
    cfg = from_env()
    if not cfg.leads_csv.exists():
        return stop(f"leads CSV not found: {cfg.leads_csv}  (pass it: run.py \"file.csv\")")
    if not cfg.salt:
        return stop("SALT missing in .env")
    if cfg.sender.strip().lower() in ("", SENDER_PLACEHOLDER.lower(), cfg.agency.strip().lower()):
        return stop(f"SENDER in .env is '{cfg.sender}'. Set it to your first name (e.g. SENDER=Rohan); "
                    "messages would otherwise read 'Main Databeryl, Databeryl se'.")
    say(f"List: {cfg.leads_csv.name} | sender: {cfg.sender} | language: {a.lang}")

    say("\n== 2/6 Self-test")
    t = subprocess.run([sys.executable, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"],
                       cwd=ROOT, capture_output=True, text=True)
    say((t.stdout.strip().splitlines() or ["(no output)"])[-1])
    if t.returncode:
        say(t.stdout[-2000:])
        return stop("self-tests failed; the generator itself is broken")

    say("\n== 3/6 Build pages")
    if cli.cmd_build(cfg, accept_renames=a.accept_renames):
        return stop("build refused (see above)")

    say("\n== 4/6 Messages")
    cli.cmd_messages(cfg, a.lang)

    say("\n== 5/6 Verify")
    if cli.cmd_verify(cfg):
        return stop("verify found errors (listed above)")

    say("\n== 6/6 Publish")
    if a.no_push:
        say("Skipped (--no-push).")
    else:
        git("add", "docs")
        if git("diff", "--cached", "--quiet").returncode == 0:
            say("No page changes to publish.")
        else:
            c = git("commit", "-q", "-m", f"Previews update {dt.date.today().isoformat()}")
            if c.returncode:
                return stop(f"git commit failed: {c.stderr.strip()}")
            pr = git("push", "-q", "origin", "main")
            if pr.returncode:
                return stop(f"git push failed: {pr.stderr.strip()}\nRun 'git push' yourself, then re-check the links.")
            say("Pushed. Pages go live in ~1-2 minutes.")

    domains = sorted({l.domain for l in load_leads(cfg.leads_csv, cfg.salt)[0]})
    say("\n================ RESULT ================")
    rejects = read_rows(cfg.out / "rejects.csv")
    for domain in domains:
        rows = read_rows(cfg.sheet(domain))
        ready = [r for r in rows if r.get("wa_link")]
        pending = [r for r in ready if (r.get("status") or "pending") == "pending"]
        today = [r for r in pending if r.get("batch_day") == "1"]
        flagged = read_rows(cfg.flagged_sheet(domain))
        say(f"[{domain}] messages ready: {len(ready)} (not yet sent: {len(pending)}, batch day 1: {len(today)}),"
            f" flagged: {len(flagged)} -> {cfg.flagged_sheet(domain)}")
        say(f"[{domain}] sending sheet : {cfg.sheet(domain)}")
        for r in today[:3]:
            say(f"    #{r['priority_rank']} {r['name']} -> {r['preview_url']}")
    say(f"Rejected rows: {len(rejects)} -> {cfg.out / 'rejects.csv'}")
    say("Next: open each wa_link on the WhatsApp Business phone, check, send; then set status=sent + sent_at.")
    if not a.no_open and os.name == "nt":
        for domain in domains:
            if cfg.sheet(domain).exists():
                os.startfile(cfg.sheet(domain))  # noqa: S606 - opens the sheet in Excel
    return 0


if __name__ == "__main__":
    sys.exit(main())
