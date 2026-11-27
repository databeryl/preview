# Sales Agent — static preview sites + outreach messages

## Token rules (always)
- Never print the full CSV. Peek with `Get-Content <file> -TotalCount 3` only.
- Write each file once; don't re-read files just written.
- Run builds/tests with summary-only output: `.venv\Scripts\python -m pytest -q --no-header -p no:cacheprovider`.
- No web search.
- Stop after each milestone with a summary of at most 10 lines.

## Environment
- Windows, PowerShell 5.1. Python via `.venv\Scripts\python` (3.13). `python` is not on PATH; use `py` to bootstrap.
- Deps: stdlib + Jinja2 (autoescape ON) + pytest. Nothing else.

## Hard constraints
- ₹0 cost. No LLM calls at runtime. No JS frameworks. Generated pages make zero external requests
  (system fonts; Google Maps only as an outbound link, never an iframe).
- Page HTML at most 8 KB; shared site.css at most 16 KB; each shared asset at most 64 KB; no per-page CSS/JS.
- Visuals: hand-drawn SVG sprite assets/i.svg (icons + per-theme hero art), themed via CSS vars. No stock photos (licensing, external requests, would look like their real premises).
- Show as fact only CSV data. Everything else is generic and labelled "Sample content".
- Every page: `<meta name="robots" content="noindex,nofollow">` plus the agency disclaimer footer.
- Agency logo (`databeryl logo.jpg` -> docs/assets/agency-logo.jpg) appears only in the footer credit strip.
- Never automate message sending.

## Data/secrets
- leads.csv / `List - Sheet1.csv`, .env, out/ are gitignored. SALT lives in .env.
- WARNING: changing SALT changes every slug, so every preview URL already sent breaks.
- Variant choice uses sha256, never Python `hash()`, which is randomized per process.

## Commands
- `.venv\Scripts\python build.py build [--only 1,2] | messages [--lang en] | verify | suppress <sr> | prune --days N [--dry-run]`
- User edits status/sent_at/notes in out/messages.csv; `sync_from_csv` pulls them into out/manifest.json.
- Hinglish template is near the 450-char limit for long names; keep any template edits short.

## Layout
- build.py: CLI. sitegen/: parse, render, messages, verify, manifest. templates/components/*, templates/messages/*.
- tests/fixtures/leads5.csv: hand-written edge cases.
