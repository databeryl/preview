# Preview site + outreach generator

Turns a leads CSV into one mobile-first static preview page per class (`docs/<slug>/index.html`)
and a ready-to-send `out/messages.csv`. ₹0: Python 3.11+ stdlib + Jinja2, GitHub Pages hosting,
manual WhatsApp sending.

## Setup (Windows)
```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env     # then set SALT (random, never change it), SENDER, BASE_URL
```
`SALT` changes every slug. Changing it breaks every preview link already sent.

## One command (recommended)
```powershell
.venv\Scripts\python run.py "New Leads.csv"    # or just: .venv\Scripts\python run.py
```
Runs self-tests, builds pages, writes messages, verifies, pushes `docs/` to GitHub, prints a summary and opens
`out\messages.csv`. It stops without pushing if anything is wrong: missing CSV, `SENDER` not set, a reused Sr. No., or a verify error.
Flags: `--lang en`, `--no-push`, `--no-open`, `--accept-renames` (only when you fixed a spelling of a class name).

**Two domains, one command.** Coaching lists and restaurant ("hotel") lists both work with `run.py`. The domain is
detected per row from the category, so you can even mix them. Each domain has its own page copy, photos, colour themes and
message template, and its own sending sheet: coaching goes to `out\messages.csv`, restaurants go to `out\messages-food.csv`.
Restaurant leads are identified as `food-<Sr. No.>` (e.g. `build.py suppress food-3`), so their numbers never clash with coaching numbers.

**Never reuse a Sr. No.** within the same domain. Give every new class a new number, e.g. keep one master list and append rows.

## Daily workflow (individual steps)
```powershell
.venv\Scripts\python build.py build              # or: build --only 1,2,3
.venv\Scripts\python build.py messages           # Hinglish (default); --lang en for English
.venv\Scripts\python build.py verify             # must report 0 errors before you push
git add docs; git commit -m "previews"; git push
```
- `out/rejects.csv`: rows that could not be parsed, plus duplicate phone numbers.
- `out/messages_flagged.csv`: leads with no message, because of an invalid phone or a validator failure (length, `?`, banned words, price...).
- `out/messages.csv`: sorted by `priority_rank` (rating × log10(reviews+1)). Send `batch_day` 1 first (20 per day).

Sending is manual. Open each `wa_link` on the phone that runs WhatsApp Business, check the text, and tap send.
Then edit `status` / `sent_at` / `notes` in `out/messages.csv`. Re-running `messages` keeps your edits.

| status | meaning |
|---|---|
| pending | page built, not sent |
| sent | you sent it (set `sent_at`, e.g. `2026-12-01`) |
| replied / interested | conversation in progress |
| declined | they said no; pruned after N days |
| stop | opt-out; set by `suppress`, never messaged or rebuilt again |
| pruned | page removed by `prune` |

## Opt-outs and cleanup
```powershell
.venv\Scripts\python build.py suppress 12        # someone replied STOP: deletes the page, blocks the sr_no and phone forever
.venv\Scripts\python build.py prune --days 21 --dry-run
.venv\Scripts\python build.py prune --days 21    # removes pending pages built >21d ago and declined pages >21d after the decline
```
Commit and push `docs/` after `suppress` or `prune` so the pages actually go offline.
Handle every STOP the same day.

## Hosting on GitHub Pages
1. Create a GitHub account or organisation named after the agency (e.g. `databeryl`).
2. Create a **public** repo named `preview`.
3. Run `git init`, add a remote, and commit. `.gitignore` already excludes `leads.csv`, `List - Sheet1.csv`, `.env`, `out/`, `.venv/`.
   Check with `git status` that no CSV and no `.env` is staged before the first push.
4. Repo **Settings → Pages → Build and deployment: Deploy from a branch → `main` / `/docs`**.
5. Set `BASE_URL=https://<account>.github.io/preview` in `.env`, then rerun `build.py messages`.
6. Open 2–3 preview URLs on your phone before sending anything.

**Verify these yourself on GitHub's current docs before relying on them:**
- Pages usage limits: published-site size, monthly bandwidth (soft limit), and build/deploy frequency.
- **Pages from a private repo requires a paid plan.** On the free plan the repo must be public, so
  the page HTML (business names, addresses, phones, ratings) is publicly readable in the repo. The leads CSV is not pushed.
- GitHub's acceptable-use terms for Pages: Pages is not meant to be free hosting for a commercial business.
  Check whether hosting client sales previews is allowed.
- `noindex` is a request to search engines, not access control. Anyone with the link, or the repo, can see the pages.

## Compliance: confirm with a lawyer before sending
- DPDP Act 2023: business phone numbers taken from listings may count as personal data (especially sole proprietors).
- WhatsApp Business/Commerce policies on unsolicited messages; heavy blocking can get your number banned.
- TRAI TCCCPR rules on unsolicited commercial communication.
- Google Maps/Platform terms on reusing listing content (ratings, review counts).
- Passing-off risk: every page has the disclaimer and `noindex`, but that is mitigation, not clearance.

## Content rules (enforced in templates and tests)
Facts come only from the CSV: name, area, address, category, timings, Google rating and review count (labelled "on Google"), and phone.
Everything else is generic and labelled **Sample content**. There are no fees, results, faculty, testimonials, or awards.
The agency logo appears only in the page footer (shared asset `docs/assets/agency-logo.jpg`).

## Photos
Source photos go in `images/` (gitignored). After adding or changing one, run:
```powershell
powershell -ExecutionPolicy Bypass -File tools\optimize-images.ps1
.venv\Scripts\python build.py build
```
This writes compressed `assets/ph-*.jpg` (about 15–80 KB each, in responsive sizes). Every photo on a page carries a "Sample photo" label.
Use only images you have the rights to. Check AI images for real brand or institution names (the optimiser already paints one out of `student.png`).

## Tests
```powershell
.venv\Scripts\python -m pytest -q
```
