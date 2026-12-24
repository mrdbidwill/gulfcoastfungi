# gulfcoastfungi — working rules for Claude Code

[docs/DECISIONS.md](docs/DECISIONS.md) records the code and structure decisions; read it first and add new ones there,
dated. The site's plan stays private in `~/Documents/Claude_AI/Gulf_Coast_Fungi/PLAN.md` and never enters this repo.

- Never give Will Terminal commands to type. Claude Code runs them. Number any steps Will must do.
- Be concise. Commit with clear messages and push after each completed piece of work.
- Server, DNS, certificates and GitHub settings belong to the Website Administrator project (WORKSPACE.md §5a). Any
  change to them beyond deploying the app gets one line in `~/Documents/Claude_AI/Website_Admin/ADMIN.md` under
  Incoming: `- YYYY-MM-DD — <item> (source: gulfcoastfungi)`.
- When a decision is final, apply it everywhere it affects in the same piece of work.

## Quality bar (Will: firm; nothing enters the repo below it)
Every file that enters the repository meets all of these, or is rewritten until it does. That includes code brought
from the old site, from dna.mrdbid.com, or from any other tool. GitHub Actions (`.github/workflows/checks.yml`) runs
the checks on every push; run them locally before committing:

1. `ruff check .` and `ruff format --check .` clean (settings in pyproject.toml).
2. All tests pass: `docker compose exec web python manage.py test` and `python3 -m unittest discover -s tools -t .`
3. `manage.py check --deploy` clean with production settings (DJANGO_DEBUG=0).
4. `pip-audit -r requirements.txt` and `gitleaks` clean. pip-audit skips only the advisories named in checks.yml,
   each with a dated DECISIONS.md entry, until a fixed release can be pinned.
5. Secrets only in `.env` (never committed; `.env.example` lists the names).
6. Content-Security-Policy without 'unsafe-inline': no `style=""`, no `<style>`, no inline `<script>` and no `on…=`
   handlers in templates; styles go in `static/gcf.css`, scripts in `static/js/`. Tests enforce this.
7. The accessibility audit (docs/ACCESSIBILITY.md) after any change to pages or styles: 0 violations.
8. Every call to someone else's service goes through `tools/throttle.py` (1 request a second, stop on HTTP 429).
   A test fails if any other file opens a network connection.
9. No dead code, no commented-out code, no TODO (ruff ERA and FIX rules). Open work goes in PLAN.md, not the code.
10. Every version pinned in requirements.txt and requirements-dev.txt.

## Page text rules (from build_site.py, which these pages replaced)
- Nothing about eating mushrooms, anywhere (tests check the site's own words; the shared disclaimer is the exception).
  In Guides (formerly Tools) only, taste words are allowed: tasting a small piece and spitting it out is not eating (Will, 2026-12-23).
- US English. A source for every factual claim, on the page.
- Every page carries, unchanged: the poison-control line, the AI disclosure (PLAN.md Decisions 2026-11-07, change
  only at Will's word), the CC0 line, and the shared disclaimer at the bottom (base.html, `_disclaimer.html`; the
  top copy removed at Will's word, 2026-12-02).
- When page text changes, set `TEXT_UPDATED` in pages/context_processors.py to that date.

## Experiments
Read docs/EXPERIMENTS.md before adding one: each experiment is its own removable Django app.
