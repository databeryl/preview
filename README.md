# Preview site + outreach generator (multi-domain)

Turns a lead list (Google-listing export) into one mobile-first static preview page per business, hosted on GitHub
Pages, plus a ready-to-send WhatsApp sheet. ₹0: Python 3.11+ stdlib + Jinja2, manual WhatsApp sending.

Every business type (**domain**: coaching, food, …) is a self-contained pack. Running one domain never changes another
domain's pages, links, history or sending sheet.

## Setup (Windows, once)
```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env     # set SALT (random, never change it), SENDER (your first name), BASE_URL
```
`SALT` changes every slug. Changing it breaks every preview link already sent.

## Every round: one command
1. Drop the lead CSV into `domains\<domain>\leads\` (e.g. `domains\food\leads\Hotels Dec.csv`).
2. Run:
```powershell
.venv\Scripts\python run.py food          # uses the newest CSV in domains\food\leads\
.venv\Scripts\python run.py coaching "Coaching Jan.csv"
.venv\Scripts\python run.py --list        # show domains
```
`run.py` runs self-tests, builds that domain's pages, writes its messages, verifies, commits and pushes **only that
domain's files**, prints a summary and opens its sending sheet. It stops without pushing if anything is wrong.
Flags: `--lang en`, `--no-push`, `--no-open`, `--accept-renames` (only after fixing a spelling in a name).

| Domain | Pages | Sending sheet |
|---|---|---|
| coaching | `https://databeryl.github.io/preview/<slug>/` (root: links already sent, never moved) | `out\coaching\messages.csv` |
| food | `https://databeryl.github.io/preview/food/<slug>/` | `out\food\messages.csv` |
| new ones | `https://databeryl.github.io/preview/<domain>/<slug>/` | `out\<domain>\messages.csv` |

Output per domain in `out\<domain>\`: `messages.csv` (send from here), `messages_flagged.csv` (no message, with the
reason), `rejects.csv` (unusable rows), `manifest.json` (internal tracking).

**Never reuse a Sr. No. inside a domain.** Keep one master list per domain and append new rows with new numbers.
Different domains can share numbers. If a row's category looks like another domain, you get a warning.

## Sending and tracking
Sending is manual. Open each `wa_link` on the phone with WhatsApp Business, check the text, and tap send. Then set
`status` / `sent_at` / `notes` in that domain's `messages.csv`. Re-running keeps your edits.

| status | meaning |
|---|---|
| pending | page built, not sent |
| sent | you sent it (set `sent_at`, e.g. `2026-12-01`). **Sent pages are never pruned.** |
| replied / interested | conversation in progress |
| declined | they said no; pruned after N days |
| stop | opt-out; never messaged or rebuilt again |
| pruned | page removed by `prune` |

```powershell
.venv\Scripts\python build.py suppress food 12          # replied STOP / "not interested": deletes page, blocks forever
.venv\Scripts\python build.py prune coaching --days 21 --dry-run
.venv\Scripts\python run.py food --no-open              # publish the change
```
**Before ever running `prune` on a domain, mark every message you already sent as `sent`.** Otherwise those pages
count as unsent and get removed, breaking links you sent.

## Adding a new domain (e.g. gym)
```powershell
.venv\Scripts\python build.py new-domain gym
```
Then follow the checklist in `domains\gym\prompts.md`:
1. Fill the `TODO`s in `domain.toml`: wording, sections, colours, chips, gallery captions.
2. Adapt `messages\hinglish.txt` and `en.txt`.
3. Generate the 6 images in Gemini, save them into `images\`, then run `build.py images gym`.
4. Put 3 realistic rows in `fixture.csv`, then run `.venv\Scripts\python -m pytest -q` with `UPDATE_SNAPSHOTS=1` once.
5. Drop leads into `leads\` and run `run.py gym`.

## Why domains can't affect each other
- **Separate packs and state:** `domains\<d>\` for settings and photos, `out\<d>\` for history, `docs\<d>\` for pages.
- **Immutable assets:** shared CSS, icons and photos are published under content-hashed names and never overwritten.
  A live page keeps its exact look until its own domain is rebuilt.
- **Scoped publishing:** `run.py <d>` only commits `docs\<d>\` and that domain's assets.
- **Snapshot tests:** `tests\snapshots\<d>.html`. If a shared-engine change would alter a domain's page, the tests fail
  until you approve it (`UPDATE_SNAPSHOTS=1`).

## Photos
Each domain's source photos live in `domains\<d>\images\` (not uploaded). `build.py images <d>` compresses them into
`domains\<d>\assets\` as listed under `[[photos]]` in `domain.toml`. Every photo on a page is labelled "Sample photo".
Use only images you have rights to, and check AI images for real brand or institution names.

## Hosting (GitHub Pages)
Repo `databeryl/preview`, Settings → Pages → `main` / `/docs`. **Verify yourself on GitHub's current docs:** Pages
size/bandwidth/build limits; that private-repo Pages needs a paid plan (so page HTML is public); and that GitHub's terms
allow hosting client sales previews. `noindex` is a request to search engines, not access control.

## Compliance: confirm with a lawyer before sending
DPDP Act 2023 (business phones from listings may be personal data), WhatsApp Business policies on unsolicited
messages, TRAI TCCCPR, Google Maps terms on reusing listing content, passing-off risk (the disclaimer and `noindex` are
mitigation, not clearance).

## Content rules (enforced by templates and tests)
Facts come only from the CSV: name, area, address, category, timings, Google rating and review count, and phone.
Everything else is generic and labelled **Sample content**. There are no fees, results, testimonials or awards.

## Tests
```powershell
.venv\Scripts\python -m pytest -q
```
