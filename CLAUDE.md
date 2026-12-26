# CLAUDE.md

manzill-surolia.github.io/AZ-700/: the AZ-700 study library (`src/az-700`), built into `_site/AZ-700/` by
`python build.py --strict` and deployed by `.github/workflows/pages.yml`. The homepage (`Climb-to-be-certified`) and the
other exams are repos of their own.

- **Content and code:** `README.md` has the content format and the build report's targets; `src/az-700/content/mcq-style.md` has how questions
  are written.
- **URLs:** every address follows `URLS.md` in the CCAF repo (e.g. `/AZ-700/application-delivery-services/azure-front-door/skill3c`).
  The rules are code in `src/sitekit.py`, the same file in every exam repo: change all the copies together. Earlier
  addresses keep working through redirect pages and `404.html`.
- **Checks:** `python build.py --strict` must pass (warnings, links, anchors, no links in old address forms, no baked-in
  AI key). Preview with `python serve.py` (`http://localhost:8000/AZ-700/`), light and dark and at phone width.
- **Never publish** a page with a baked-in API key.
