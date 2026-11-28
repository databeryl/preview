# __DOMAIN__: checklist and image prompts

1. **Wording**: fill every `TODO` in `domain.toml` (copy, themes, chips, gallery captions, detect keywords).
2. **Messages**: adapt `messages/hinglish.txt` and `en.txt`. Keep exactly one `?`, the `{{ link }}`, and the words
   "sample" and "Google listing". Placeholders: name, agency, sender, link, area, rating, reviews, great, short.
3. **Images**: generate the 6 images below in Gemini and save them into `images/` with these exact names, then run
   `.venv\Scripts\python build.py images __DOMAIN__`.
4. **Test data**: replace `fixture.csv` with 3 realistic rows for this domain.
5. **Check**: `.venv\Scripts\python -m pytest -q`. The first run creates `tests/snapshots/__DOMAIN__.html`
   (run with `UPDATE_SNAPSHOTS=1`).
6. **Go**: drop the lead list into `leads/` and run `.venv\Scripts\python run.py __DOMAIN__`.

Rules for every image: no text, letters, logos or signboards; no real brand or institution names; real-looking
Indian people and settings.

| File | Slot | Aspect | Prompt idea |
|---|---|---|---|
| hero.png | hero background; keep the left 40% calm for text | 16:9 | wide interior of a typical __DOMAIN__ business in Pune |
| feature.png | feature subject on a pure white background | 4:5 | the hero product or person, isolated |
| g1.png | gallery 1 | 3:2 | candid customers |
| g2.png | gallery 2 | 3:2 | close-up of the work being done |
| g3.png | gallery 3 | 1:1 | overhead flat-lay of products or tools |
| texture.png | enquiry backdrop, 75% empty | 16:9 | a few small objects in the bottom-right corner only |
