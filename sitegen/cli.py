"""build.py <command> <domain> ...  Every command works on exactly one domain."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

from . import manifest as mf
from .config import ROOT, SENDER_PLACEHOLDER, Config, from_env
from .domain import Domain, list_domains, load_domain, new_domain
from .messages import FIELDS, FLAG_FIELDS, generate, mark_rows, sync_from_csv, write_rows
from .parse import load_leads, write_rejects
from .render import build_pages
from .verify import verify_domain


def resolve_csv(dom: Domain, csv: str | None) -> Path:
    """Explicit path, a file name inside domains/<d>/leads/, or (default) the newest CSV there."""
    if csv:
        for p in (Path(csv), dom.root / "leads" / csv):
            if p.exists():
                return p.resolve()
        raise SystemExit(f"CSV not found: {csv}")
    files = sorted((dom.root / "leads").glob("*.csv"), key=lambda p: p.stat().st_mtime)
    if not files:
        raise SystemExit(f"No CSV given and none in domains/{dom.name}/leads/ - drop the list there or pass a path.")
    return files[-1]


def other_prefixes(cfg: Config, dom: Domain) -> tuple[str, ...]:
    return tuple(p for n in list_domains(cfg.domains_dir) if n != dom.name
                 for p in [load_domain(n, cfg.domains_dir).prefix] if p)


def cmd_build(cfg: Config, dom: Domain, csv_path: Path, only: list[str] | None = None, now=None,
              accept_renames: bool = False) -> int:
    now = now or mf.now_utc()
    leads, rejects = load_leads(csv_path, cfg.salt, dom)
    m = mf.load(cfg.manifest(dom.name))
    # A Sr. No. is the lead's identity within a domain: reusing one for a different business would hand it
    # the old lead's history (sent / STOP). Refuse unless explicitly told it's only a spelling fix.
    clash = [(l.sr_no, m["leads"][l.sr_no].get("name", ""), l.name) for l in leads
             if l.sr_no in m["leads"] and m["leads"][l.sr_no].get("name") not in (None, "", l.name)]
    if clash and not accept_renames:
        print(f"build[{dom.name}]: REFUSED - {len(clash)} Sr. No. value(s) now belong to a different name:")
        for sr, old_name, new_name in clash[:10]:
            print(f"  Sr {sr}: was '{old_name}', now '{new_name}'")
        print("Give new rows new Sr. No. values (never reuse old numbers). "
              "If you only fixed a spelling, re-run with --accept-renames.")
        return 2
    others = [load_domain(n, cfg.domains_dir) for n in list_domains(cfg.domains_dir) if n != dom.name]
    odd = [(l.sr_no, l.category, [o.name for o in others if o.looks_like(l.category)])
           for l in leads if not dom.looks_like(l.category)]
    odd = [x for x in odd if x[2]]
    for sr, cat, names in odd[:10]:
        print(f"  WARNING row {sr}: category '{cat}' looks like {'/'.join(names)}, not {dom.name}")
    write_rejects(rejects, cfg.rejects(dom.name))
    built, skipped = build_pages(cfg, dom, leads, m, only, now)
    mf.save(m, cfg.manifest(dom.name))
    flagged = [f"{l.sr_no}:{','.join(l.flags)}" for l in leads if l.flags and l.sr_no in built]
    print(f"build[{dom.name}]: {len(built)} pages, {len(skipped)} skipped (stop/pruned), {len(rejects)} rejects")
    if flagged:
        print("flagged:", " ".join(flagged))
    return 0


def cmd_messages(cfg: Config, dom: Domain, csv_path: Path, lang: str | None = None) -> int:
    lang = lang or dom.rules.get("default_lang", "hinglish")
    leads, _ = load_leads(csv_path, cfg.salt, dom)
    m = mf.load(cfg.manifest(dom.name))
    sync_from_csv(cfg, dom, m)
    rows, flagged = generate(cfg, dom, leads, m, lang)
    write_rows(cfg.sheet(dom.name), rows, FIELDS)
    write_rows(cfg.flagged_sheet(dom.name), flagged, FLAG_FIELDS)
    mf.save(m, cfg.manifest(dom.name))
    ready = sum(1 for r in rows if r.get("wa_link"))
    print(f"messages[{dom.name}/{lang}]: {ready} ready, {len(flagged)} flagged, {len(rows) - ready} inactive")
    if not cfg.base_url:
        print("WARNING: BASE_URL empty in .env")
    if cfg.sender in ("", SENDER_PLACEHOLDER):
        print("WARNING: SENDER is a placeholder; set it in .env and rerun before sending")
    return 0


def cmd_verify(cfg: Config, dom: Domain) -> int:
    m = mf.load(cfg.manifest(dom.name))
    sync_from_csv(cfg, dom, m)
    if m["leads"]:
        mf.save(m, cfg.manifest(dom.name))
    errs, st = verify_domain(cfg, dom, other_prefixes(cfg, dom))
    print(f"verify[{dom.name}]: {st['pages']} pages (max {st['max_page_bytes']}B), css {st['css_bytes']}B, "
          f"{st['wa_links']} wa links, {len(errs)} errors")
    for e in errs[:30]:
        print("  -", e)
    return 1 if errs else 0


def cmd_suppress(cfg: Config, dom: Domain, sr_no: str, csv_path: Path | None = None, now=None) -> int:
    now = now or mf.now_utc()
    m = mf.load(cfg.manifest(dom.name))
    sync_from_csv(cfg, dom, m, now)
    e = m["leads"].get(sr_no)
    if e is None:
        lead = None
        if csv_path:
            lead = next((l for l in load_leads(csv_path, cfg.salt, dom)[0] if l.sr_no == sr_no), None)
        if lead is None:
            print(f"suppress[{dom.name}]: Sr. No. {sr_no} not found")
            return 1
        e = m["leads"][sr_no] = {"slug": lead.slug, "name": lead.name, "phone": lead.phone_e164 or ""}
    if e.get("slug"):
        shutil.rmtree(dom.pages_dir(cfg.docs) / e["slug"], ignore_errors=True)
    e.update(status="stop", page=False, status_updated=mf.iso(now))
    mf.save(m, cfg.manifest(dom.name))
    mark_rows(cfg, dom, {sr_no}, "stop")
    print(f"suppress[{dom.name}]: Sr {sr_no} page deleted, status=stop (future builds skip this Sr. No./phone)")
    return 0


def cmd_prune(cfg: Config, dom: Domain, days: int, now=None, dry_run: bool = False) -> int:
    now = now or mf.now_utc()
    m = mf.load(cfg.manifest(dom.name))
    sync_from_csv(cfg, dom, m, now)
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
                shutil.rmtree(dom.pages_dir(cfg.docs) / e["slug"], ignore_errors=True)
                e.update(page=False, status="pruned", pruned_from=st, status_updated=mf.iso(now))
    if not dry_run:
        mf.save(m, cfg.manifest(dom.name))
        mark_rows(cfg, dom, set(gone), "pruned")
    print(f"prune[{dom.name}]{' (dry run)' if dry_run else ''}: {len(gone)} pages older than {days}d"
          + (f": {','.join(gone)}" if gone else ""))
    return 0


def cmd_images(dom: Domain) -> int:
    """Compress domains/<d>/images/* into domains/<d>/assets/ as listed in [[photos]] of domain.toml."""
    photos = dom.cfg.get("photos", [])
    if not photos:
        print(f"images[{dom.name}]: no [[photos]] in domain.toml")
        return 1
    script = ROOT / "tools" / "optimize-image.ps1"
    rc = 0
    for ph in photos:
        src = dom.root / "images" / ph["src"]
        if not src.exists():
            print(f"  MISSING {src.relative_to(ROOT)}")
            rc = 1
            continue
        args = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
                "-Src", str(src), "-OutDir", str(dom.root / "assets"), "-Name", ph["name"],
                "-Widths", ",".join(str(w) for w in ph["widths"])]
        if ph.get("scrub"):
            args += ["-Scrub", ",".join(str(v) for v in ph["scrub"])]
        r = subprocess.run(args, capture_output=True, text=True)
        print((r.stdout or r.stderr).rstrip())
        rc |= r.returncode
    return rc


def cmd_new_domain(name: str, base: Path) -> int:
    dst = new_domain(name, base)
    print(f"Created {dst.relative_to(ROOT) if dst.is_relative_to(ROOT) else dst}. Next steps are in its prompts.md.")
    return 0


def main(argv: list[str] | None = None, cfg: Config | None = None) -> int:
    p = argparse.ArgumentParser(prog="build.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, hlp in (("build", "render this domain's pages"), ("messages", "write out/<domain>/messages.csv"),
                      ("verify", "check this domain's pages, assets and sheet")):
        s = sub.add_parser(name, help=hlp)
        s.add_argument("domain")
        if name != "verify":
            s.add_argument("--csv", help="lead CSV (default: newest in domains/<domain>/leads/)")
        if name == "build":
            s.add_argument("--only", type=lambda v: [x.strip() for x in v.split(",") if x.strip()])
            s.add_argument("--accept-renames", action="store_true")
        if name == "messages":
            s.add_argument("--lang", choices=["hinglish", "en"])
    s = sub.add_parser("suppress", help="delete a page and mark STOP")
    s.add_argument("domain")
    s.add_argument("sr_no")
    s.add_argument("--csv")
    s = sub.add_parser("prune", help="remove unsent/declined pages older than N days")
    s.add_argument("domain")
    s.add_argument("--days", type=int, required=True)
    s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("images", help="compress domains/<domain>/images into assets")
    s.add_argument("domain")
    s = sub.add_parser("new-domain", help="scaffold domains/<name>/ from the template")
    s.add_argument("name")
    sub.add_parser("domains", help="list domains")
    a = p.parse_args(argv)
    cfg = cfg or from_env()
    if a.cmd == "domains":
        for n in list_domains(cfg.domains_dir):
            d = load_domain(n, cfg.domains_dir)
            print(f"{n:12} url: {cfg.page_url(d.prefix, '<slug>')}")
        return 0
    if a.cmd == "new-domain":
        return cmd_new_domain(a.name, cfg.domains_dir)
    dom = load_domain(a.domain, cfg.domains_dir)
    if a.cmd == "build":
        return cmd_build(cfg, dom, resolve_csv(dom, a.csv), a.only, accept_renames=a.accept_renames)
    if a.cmd == "messages":
        return cmd_messages(cfg, dom, resolve_csv(dom, a.csv), a.lang)
    if a.cmd == "verify":
        return cmd_verify(cfg, dom)
    if a.cmd == "suppress":
        return cmd_suppress(cfg, dom, a.sr_no, resolve_csv(dom, a.csv) if a.csv else None)
    if a.cmd == "prune":
        return cmd_prune(cfg, dom, a.days, dry_run=a.dry_run)
    return cmd_images(dom)


if __name__ == "__main__":
    sys.exit(main())
