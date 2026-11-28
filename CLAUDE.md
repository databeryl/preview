# Sales Agent — static preview sites + outreach messages (multi-domain)

## Token rules (always)
- Never print the full CSV. Peek with `Get-Content <file> -TotalCount 3` only.
- Write each file once; don't re-read files just written.
- Run builds/tests with summary-only output: `.venv\Scripts\python -m pytest -q --no-header -p no:cacheprovider`.
- No web search.
- Stop after each milestone with a summary of at most 10 lines.

## Environment
- Windows, PowerShell 5.1. Python via `.venv\Scripts\python` (3.13). `python` is not on PATH; use `py` to bootstrap.
- Deps: stdlib (incl. tomllib) + Jinja2 (autoescape ON for pages, OFF for plain-text messages) + pytest. Nothing else.

## Domain isolation (the core rule)
- Each domain is a self-contained pack in `domains/<name>/`: domain.toml (copy, themes+palettes, photos, message
  rules, detect keywords), theme.css, messages/{hinglish,en}.txt, assets/ (optimised photos), images/ (sources,
  gitignored), leads/ (CSVs, gitignored), fixture.csv, prompts.md. `domains/_template/` is the scaffold, not a domain.
- Every command takes ONE domain. State lives in out/<domain>/ (manifest.json, messages.csv, messages_flagged.csv,
  rejects.csv). Pages: docs/<url_prefix>/<slug>/. Assets: docs/assets/core/ + docs/assets/<domain>/.
- Coaching has url_prefix "" (pages at the site root) because those links were already SENT. Never move them.
  Legacy files in docs/assets/*.css|svg|jpg (top level) are referenced by live coaching pages: never delete or edit.
- Published assets are content-hashed and never overwritten (assets.py). A live page changes only when its own
  domain is rebuilt. run.py commits only that domain's paths (publish_paths).
- Never edit one domain's pack to fix another. Shared changes go in sitegen/, templates/components/, assets/ and must
  keep tests/snapshots/<domain>.html identical unless the user approves (`UPDATE_SNAPSHOTS=1`).
- Domain-specific wording/palettes/photos never go into shared files (a test enforces no palettes/photos in site.css).

## Hard constraints
- ₹0 cost. No LLM calls at runtime. No JS frameworks. Generated pages make zero external requests
  (system fonts; Google Maps only as an outbound link, never an iframe).
- Page HTML at most 10 KB; shared site.css at most 16 KB; each asset at most 160 KB; no per-page CSS/JS.
- Show as fact only CSV data. Everything else is generic and labelled "Sample content" / "Sample photo".
- Every page: `<meta name="robots" content="noindex,nofollow">` plus the agency disclaimer footer.
- Agency logo appears only in the footer credit strip. Never automate message sending.
- coaching/images/student.png has a real university name on the tee; `scrub` in coaching/domain.toml paints it out.
- Message templates are the owner's exact wording (no STOP line by owner's choice; max_len 700). Don't reword.
  Food wording = coaching wording with only class->restaurant words swapped.

## Data/secrets
- .env, out/, all *.csv except domains/*/fixture.csv, domains/*/images/*, domains/*/leads/* are gitignored.
- WARNING: changing SALT changes every slug, so every preview URL already sent breaks.
- Variant choice uses sha256, never Python `hash()`, which is randomized per process.
- out/_backup-before-domain-packs/ holds the pre-migration state (2026-11-28).

## Commands
- Full round: `.venv\Scripts\python run.py <domain> ["file.csv"] [--lang en] [--no-push] [--no-open] [--accept-renames]`
  (default CSV = newest in domains/<domain>/leads/).
- `build.py build|messages|verify|suppress|prune|images <domain> ...`, `build.py new-domain <name>`, `build.py domains`.
- Sr. No. is lead identity within a domain; build refuses a Sr. No. whose name changed. Rows whose category looks like
  another domain only produce a WARNING.
- User edits status/sent_at/notes in out/<domain>/messages.csv; sync_from_csv pulls them into that domain's manifest.

## Layout
- run.py (one-command round), build.py (CLI) -> sitegen/: cli, config, domain, parse, assets, render, messages, verify, manifest.
- templates/components/* shared page components; assets/ shared core (site.css, i.svg, agency-logo.jpg).
- tools/optimize-image.ps1 (called by `build.py images <domain>`).
- tests/: parametrized over every domain; tests/snapshots/<domain>.html + core.txt guard against cross-domain changes.
