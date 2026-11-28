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
- Page HTML at most 10 KB; shared site.css at most 16 KB; each shared asset at most 160 KB; no per-page CSS/JS.
- Visuals: SVG icon sprite assets/i.svg + user-supplied photos. Originals live in images/ (gitignored); run
  `powershell -ExecutionPolicy Bypass -File tools\optimize-images.ps1` to regenerate assets/ph-*.jpg. Every photo is labelled "Sample photo".
- student.png has a real university name on the tee; the optimiser paints it out. Never publish the raw file.
- Show as fact only CSV data. Everything else is generic and labelled "Sample content".
- Every page: `<meta name="robots" content="noindex,nofollow">` plus the agency disclaimer footer.
- Agency logo (`databeryl logo.jpg` -> docs/assets/agency-logo.jpg) appears only in the footer credit strip.
- Never automate message sending.

## Data/secrets
- leads.csv / `List - Sheet1.csv`, .env, out/ are gitignored. SALT lives in .env.
- WARNING: changing SALT changes every slug, so every preview URL already sent breaks.
- Variant choice uses sha256, never Python `hash()`, which is randomized per process.

## Commands
- Full round: `.venv\Scripts\python run.py ["file.csv"] [--lang en] [--no-push] [--no-open]`.
- Sr. No. is lead identity; build refuses a Sr. No. whose name changed (`--accept-renames` for typo fixes).
- `.venv\Scripts\python build.py build [--only 1,2] | messages [--lang en] | verify | suppress <sr> | prune --days N [--dry-run]`
- User edits status/sent_at/notes in out/messages.csv; `sync_from_csv` pulls them into out/manifest.json.
- Hinglish template is the user's exact wording (no STOP line by user's choice); limit 700 chars. Don't reword it.

## Domains (coaching + food)
- Domain is detected per row from the category (coaching words win; then restaurant/veg/thali/dining/cafe/mess...;
  then the name-column header "Hotel / Restaurant Name"). Lead.key = Sr. No. for coaching, `food-<Sr. No.>` for food.
- Per-domain copy/photos/steps live in sitegen/content.py (DOMAINS + SAMPLES); messages in templates/messages/<domain>/.
- Sending sheets: coaching -> out/messages.csv, food -> out/messages-food.csv (lead_id column = manifest key).
- Food Hinglish template = user's coaching wording with only class->restaurant words swapped. Don't reword.
- Suppress a restaurant with its id: `build.py suppress food-3`.

## Layout
- build.py: CLI. sitegen/: parse, render, messages, verify, manifest. templates/components/*, templates/messages/*.
- tests/fixtures/leads5.csv: hand-written edge cases.
