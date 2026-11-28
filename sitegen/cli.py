from __future__ import annotations

import argparse
import shutil
import sys
from datetime import timedelta

from . import manifest as mf
from .config import SENDER_PLACEHOLDER, Config, from_env
from .messages import FIELDS, FLAG_FIELDS, generate, mark_rows, sync_from_csv, write_rows
from .parse import load_leads, write_rejects
from .render import build_pages
from .verify import verify_all


def cmd_build(cfg: Config, only: list[str] | None = None, now=None, accept_renames: bool = False) -> int:
    now = now or mf.now_utc()
    leads, rejects = load_leads(cfg.leads_csv, cfg.salt)
    m = mf.load(cfg.manifest_path)
    # A Sr. No. is the lead's identity: reusing one for a different class would hand it the old
    # lead's history (sent / STOP). Refuse unless explicitly told it's only a spelling fix.
    clash = [(l.key, m["leads"][l.key].get("name", ""), l.name) for l in leads
             if l.key in m["leads"] and m["leads"][l.key].get("name") not in (None, "", l.name)]
    if clash and not accept_renames:
        print(f"build: REFUSED - {len(clash)} Sr. No. value(s) now belong to a different class name:")
        for sr, old_name, new_name in clash[:10]:
            print(f"  Sr {sr}: was '{old_name}', now '{new_name}'")
        print("Give new rows new Sr. No. values (never reuse old numbers). "
              "If you only fixed a spelling, re-run with --accept-renames.")
        return 2
    write_rejects(rejects, cfg.out / "rejects.csv")
    built, skipped = build_pages(cfg, leads, m, only, now)
    mf.save(m, cfg.manifest_path)
    flagged = [f"{l.sr_no}:{','.join(l.flags)}" for l in leads if l.flags and l.key in built]
    print(f"build: {len(built)} pages, {len(skipped)} skipped (stop/pruned), {len(rejects)} rejects")
    if flagged:
        print("flagged:", " ".join(flagged))
    return 0


def cmd_messages(cfg: Config, lang: str) -> int:
    leads, _ = load_leads(cfg.leads_csv, cfg.salt)
    m = mf.load(cfg.manifest_path)
    sync_from_csv(cfg, m)
    for domain in sorted({l.domain for l in leads}):
        rows, flagged = generate(cfg, [l for l in leads if l.domain == domain], m, lang)
        write_rows(cfg.sheet(domain), rows, FIELDS)
        write_rows(cfg.flagged_sheet(domain), flagged, FLAG_FIELDS)
        ready = sum(1 for r in rows if r.get("wa_link"))
        print(f"messages[{domain}/{lang}]: {ready} ready, {len(flagged)} flagged, {len(rows) - ready} inactive"
              f" -> {cfg.sheet(domain).name}")
    mf.save(m, cfg.manifest_path)
    if not cfg.base_url:
        print("WARNING: BASE_URL empty in .env")
    if cfg.sender in ("", SENDER_PLACEHOLDER):
        print("WARNING: SENDER is a placeholder; set it in .env and rerun before sending")
    return 0


def cmd_verify(cfg: Config) -> int:
    m = mf.load(cfg.manifest_path)
    sync_from_csv(cfg, m)
    mf.save(m, cfg.manifest_path)
    errs, st = verify_all(cfg)
    print(f"verify: {st['pages']} pages (max {st['max_page_bytes']}B), css {st['css_bytes']}B, "
          f"{st['wa_links']} wa links, {len(errs)} errors")
    for e in errs[:30]:
        print("  -", e)
    return 1 if errs else 0


def cmd_suppress(cfg: Config, sr_no: str, now=None) -> int:
    now = now or mf.now_utc()
    m = mf.load(cfg.manifest_path)
    sync_from_csv(cfg, m, now)
    e = m["leads"].get(sr_no)
    if e is None:
        lead = next((l for l in load_leads(cfg.leads_csv, cfg.salt)[0] if sr_no in (l.key, l.sr_no)), None)
        if lead is None:
            print(f"suppress: {sr_no} not found (restaurant leads use ids like food-3)")
            return 1
        sr_no = lead.key
        e = m["leads"].get(sr_no) or {"slug": lead.slug, "name": lead.name, "phone": lead.phone_e164 or ""}
        m["leads"][sr_no] = e
    if e.get("slug"):
        shutil.rmtree(cfg.docs / e["slug"], ignore_errors=True)
    e.update(status="stop", page=False, status_updated=mf.iso(now))
    mf.save(m, cfg.manifest_path)
    mark_rows(cfg, {sr_no}, "stop")
    print(f"suppress: sr {sr_no} page deleted, status=stop (future builds skip this sr_no/phone)")
    return 0


def cmd_prune(cfg: Config, days: int, now=None, dry_run: bool = False) -> int:
    now = now or mf.now_utc()
    m = mf.load(cfg.manifest_path)
    sync_from_csv(cfg, m, now)
    cutoff = now - timedelta(days=days)
    gone = []
    for sr, e in m["leads"].items():
        if not e.get("page"):
            continue
        st = e.get("status") or "pending"
        if st == "pending":
            ref = mf.parse_time(e.get("built_at"))
        elif st == "declined":
            ref = mf.parse_time(e.get("status_updated")) or mf.parse_time(e.get("sent_at")) \
                or mf.parse_time(e.get("built_at"))
        else:
            continue
        if ref and ref <= cutoff:
            gone.append(sr)
            if not dry_run:
                shutil.rmtree(cfg.docs / e["slug"], ignore_errors=True)
                e.update(page=False, status="pruned", pruned_from=st, status_updated=mf.iso(now))
    if not dry_run:
        mf.save(m, cfg.manifest_path)
        mark_rows(cfg, set(gone), "pruned")
    print(f"prune{' (dry run)' if dry_run else ''}: {len(gone)} pages older than {days}d"
          + (f": {','.join(gone)}" if gone else ""))
    return 0


def main(argv: list[str] | None = None, cfg: Config | None = None) -> int:
    p = argparse.ArgumentParser(prog="build.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="render docs/<slug>/index.html")
    b.add_argument("--only", type=lambda s: [x.strip() for x in s.split(",") if x.strip()])
    b.add_argument("--accept-renames", action="store_true")
    mm = sub.add_parser("messages", help="write out/messages.csv")
    mm.add_argument("--lang", choices=["hinglish", "en"], default="hinglish")
    sub.add_parser("verify", help="links, external requests, size budget, wa.me format")
    s = sub.add_parser("suppress", help="delete page and mark STOP")
    s.add_argument("sr_no")
    pr = sub.add_parser("prune", help="remove unsent/declined pages older than N days")
    pr.add_argument("--days", type=int, required=True)
    pr.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)
    cfg = cfg or from_env()
    if a.cmd == "build":
        return cmd_build(cfg, a.only, accept_renames=a.accept_renames)
    if a.cmd == "messages":
        return cmd_messages(cfg, a.lang)
    if a.cmd == "verify":
        return cmd_verify(cfg)
    if a.cmd == "suppress":
        return cmd_suppress(cfg, a.sr_no)
    return cmd_prune(cfg, a.days, dry_run=a.dry_run)


if __name__ == "__main__":
    sys.exit(main())
