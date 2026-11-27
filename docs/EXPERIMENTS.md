# Experiments

New tools (for example the DNA tool now at dna.mrdbid.com, or describe-type tools) start as experiments. The rules
keep each one easy to judge and easy to remove.

1. **Its own Django app**, with its own address prefix (`/lab/<name>/` unless decided otherwise), its own tables and
   its own tests. Templates under `<app>/templates/<app>/`, static files under `<app>/static/<app>/`, so names never
   clash.
2. **A README in the app** stating its status: `experimental`, `stable` or `retired`, the date, and what it is for.
3. **No imports between experiments.** An experiment may use the core apps (accounts, audit, pages); the core apps
   never import an experiment.
4. **Removable cleanly:** delete the app folder and its one line in `config/urls.py` and `INSTALLED_APPS`, and drop its
   tables with a migration (`migrate <app> zero` before the code is removed). Nothing else should need to change.
5. **Outside code is never copied in.** Code from dna.mrdbid.com, mrdbid-web or anywhere else is rewritten to this
   repository's quality bar (CLAUDE.md), with tests, before it is merged. Its data comes in only under DATA_LICENSE.md.
6. The quality bar applies in full: an experiment is not a place for lower standards, only for uncertain value.

No experiments exist yet (2026-11-27).
