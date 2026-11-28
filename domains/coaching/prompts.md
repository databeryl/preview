# coaching: images and checklist

Photos were supplied as AI-generated images (Gemini) and saved into `domains/coaching/images/`.
Regenerate the web versions with `.venv\Scripts\python build.py images coaching`.

| File | Slot | Notes |
|---|---|---|
| library.png | hero background + gallery "Study space" | sunlit study space, calm left side for text |
| student.png | feature image (white background) | **has a real university name on the tee; `scrub` in domain.toml paints it out. Never publish the raw file.** |
| group.png | gallery "Learning together" | |
| study3d.png | gallery "Digital learning" | isometric laptop/books scene |
| notebook.png | enquiry-card backdrop | mostly empty white, notebook in corner |

If you replace a photo, keep the same file name, rerun `build.py images coaching`, check the result, then rebuild:
`.venv\Scripts\python run.py coaching`. Rules: no text, logos or real brand or institution names in any image.
