"""One command for a full round of ONE domain: tests -> build -> messages -> verify -> push (that domain only).

Usage (from the project folder):
    .venv\\Scripts\\python run.py food                         # newest CSV in domains\\food\\leads\\
    .venv\\Scripts\\python run.py food "Hotels Dec.csv"        # a file in leads\\ or any path
    .venv\\Scripts\\python run.py --list                       # show domains
Options:
    --lang en        English messages instead of the domain default
    --no-push        build + check only; don't commit/push
    --no-open        don't open the sending sheet at the end
    --accept-renames allow a Sr. No. whose name changed (only for spelling fixes)
New domain: .venv\\Scripts\\python build.py new-domain gym   (then follow domains\\gym\\prompts.md)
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
from sitegen.domain import list_domains, load_domain  # noqa: E402
from sitegen.messages import read_rows  # noqa: E402


def say(msg: str) -> None:
    print(msg, flush=True)


def stop(msg: str) -> int:
    say(f"\nSTOPPED: {msg}\nNothing was pushed.")
    return 1


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def publish_paths(cfg, dom) -> list[str]:
    """Pathspecs for exactly this domain's published files (+ shared, immutable core assets)."""
    paths = [f"docs/assets/core", f"docs/assets/{dom.name}"]
    if dom.prefix:
        return paths + [f"docs/{dom.prefix}"]
    others = [load_domain(n, cfg.domains_dir).prefix for n in list_domains(cfg.domains_dir) if n != dom.name]
    return paths + ["docs", ":(exclude)docs/assets"] + [f":(exclude)docs/{p}" for p in others if p]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build previews + messages for one domain and publish them.")
    ap.add_argument("domain", nargs="?", help="domain name, e.g. coaching or food")
    ap.add_argument("csv", nargs="?", help="lead CSV (default: newest in domains/<domain>/leads/)")
    ap.add_argument("--lang", choices=["hinglish", "en"])
    ap.add_argument("--no-push", action="store_true")
    ap.add_argument("--no-open", action="store_true")
    ap.add_argument("--accept-renames", action="store_true")
    ap.add_argument("--list", action="store_true", help="list domains and exit")
    a = ap.parse_args(argv)
    cfg = from_env()
    names = list_domains(cfg.domains_dir)
    if a.list or not a.domain:
        say("Domains: " + ", ".join(names) + "\nUsage: run.py <domain> [file.csv]")
        return 0 if a.list else 1
    if a.domain not in names:
        return stop(f"unknown domain '{a.domain}'. Available: {', '.join(names)}")
    dom = load_domain(a.domain, cfg.domains_dir)

    say(f"== 1/6 Setup [{dom.name}]")
    try:
        csv_path = cli.resolve_csv(dom, a.csv)
    except SystemExit as e:
        return stop(str(e))
    if not cfg.salt:
        return stop("SALT missing in .env")
    if cfg.sender.strip().lower() in ("", SENDER_PLACEHOLDER.lower(), cfg.agency.strip().lower()):
        return stop(f"SENDER in .env is '{cfg.sender}'. Set it to your first name (e.g. SENDER=Harsh).")
    lang = a.lang or dom.rules.get("default_lang", "hinglish")
    say(f"List: {csv_path.name} | sender: {cfg.sender} | language: {lang} | "
        f"pages: {cfg.page_url(dom.prefix, '<slug>')}")

    say("\n== 2/6 Self-test")
    t = subprocess.run([sys.executable, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"],
                       cwd=ROOT, capture_output=True, text=True)
    say((t.stdout.strip().splitlines() or ["(no output)"])[-1])
    if t.returncode:
        say(t.stdout[-2500:])
        return stop("self-tests failed; the generator itself is broken (or a snapshot changed - see above)")

    say("\n== 3/6 Build pages")
    if cli.cmd_build(cfg, dom, csv_path, accept_renames=a.accept_renames):
        return stop("build refused (see above)")

    say("\n== 4/6 Messages")
    cli.cmd_messages(cfg, dom, csv_path, lang)

    say("\n== 5/6 Verify")
    if cli.cmd_verify(cfg, dom):
        return stop("verify found errors (listed above)")

    say("\n== 6/6 Publish")
    if a.no_push:
        say("Skipped (--no-push).")
    else:
        add = git("add", "-A", "--", *publish_paths(cfg, dom))
        if add.returncode:
            return stop(f"git add failed: {add.stderr.strip()}")
        if git("diff", "--cached", "--quiet").returncode == 0:
            say("No page changes to publish.")
        else:
            c = git("commit", "-q", "-m", f"Previews update: {dom.name} {dt.date.today().isoformat()}")
            if c.returncode:
                return stop(f"git commit failed: {c.stderr.strip()}")
            pr = git("push", "-q", "origin", "main")
            if pr.returncode:
                return stop(f"git push failed: {pr.stderr.strip()}\nRun 'git push' yourself, then re-check the links.")
            say("Pushed. Pages go live in ~1-2 minutes.")

    rows = read_rows(cfg.sheet(dom.name))
    ready = [r for r in rows if r.get("wa_link")]
    pending = [r for r in ready if (r.get("status") or "pending") == "pending"]
    today = [r for r in pending if r.get("batch_day") == "1"]
    say("\n================ RESULT ================")
    say(f"[{dom.name}] messages ready: {len(ready)} (not yet sent: {len(pending)}, batch day 1: {len(today)})")
    say(f"[{dom.name}] flagged (no message): {len(read_rows(cfg.flagged_sheet(dom.name)))} -> {cfg.flagged_sheet(dom.name)}")
    say(f"[{dom.name}] rejected rows: {len(read_rows(cfg.rejects(dom.name)))} -> {cfg.rejects(dom.name)}")
    say(f"[{dom.name}] sending sheet: {cfg.sheet(dom.name)}")
    for r in today[:3]:
        say(f"    #{r['priority_rank']} {r['name']} -> {r['preview_url']}")
    say("Next: open each wa_link on the WhatsApp Business phone, check, send; then set status=sent + sent_at.")
    if not a.no_open and os.name == "nt" and cfg.sheet(dom.name).exists():
        os.startfile(cfg.sheet(dom.name))  # noqa: S606 - opens the sheet in Excel
    return 0


if __name__ == "__main__":
    sys.exit(main())
