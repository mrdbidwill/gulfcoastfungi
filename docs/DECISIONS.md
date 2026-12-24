# Decisions: code and structure

Code and structure decisions only, dated. The site's plan, research and anything private stay in
`~/Documents/Claude_AI/Gulf_Coast_Fungi/PLAN.md`.

## 2026-11-27 — One repository, one Django site (Will, 2026-11-27 09:05)
- The site's code moved from `Claude_AI/Gulf_Coast_Fungi/` (static pages written by `build_site.py` and
  `build_data_pages.py`, plus a Django app for accounts, events and the tracker) into this repository: one Django site
  that serves every page. Fresh history; nothing from the Claude_AI git repository.
- Shape copied from fungalcharacters: `config/` (was the package `gcf`), one app per area (`accounts`, `audit`,
  `events`, `tracking`, and `pages` for the public pages), `templates/`, `static/`, `deploy/`, `docs/`, `tools/`.
- Quality bar in CLAUDE.md, enforced by tests and GitHub Actions. Nothing old came in as it was: each file was reviewed
  against the bar and rewritten where it fell short (list in Website_Admin/GCF_REPO_SETUP_result.txt).

## 2026-11-27 — Pages app
- The public pages keep their text exactly; the old and new pages were compared line by line (visible text). Changes
  on purpose: the shared disclaimer at the top and bottom of every page (top removed 2026-12-02), a "Skip to content"
  link, and the footer's "Updated" date now set by hand (`TEXT_UPDATED`).
- Clean addresses: `/help/`, `/wanted/`, `/permission/`, `/connections/`, `/bench/`, `/field/`, `/about/`, `/data/`,
  `/data/all/`, `/data/counties/`, `/data/inat-help/` (help, wanted, bench and field removed 2026-12-02). Every old `.html` address answers 301 to its new one
  (`pages/urls.py`, `OLD_ADDRESSES`), keeping any query string. `events.html` (the unlinked static Events page)
  redirects to `/events/`, the live Events list since 2026-11-03.
- The Data pages read the newest dated CSV in `data/` on each request (cached per process), as the builders did.
- The iNaturalist Help page's builder script moved, unchanged, to `static/js/inat-help.js`.
- Brian Hunt's page is served from `hosted/` byte for byte, with the shared disclaimer added around its body as it is
  served (`pages/hosted.py`). Its one `<style>` block is allowed by its hash on that page only.

## 2026-11-27 — Content-Security-Policy without 'unsafe-inline'
- Django's own CSP (`SECURE_CSP`, Django 6.0+): only files from this site; no inline styles or scripts. Everything that
  pages set with `style=""` became a class in `static/gcf.css`. nginx no longer sets CSP or the other security headers;
  Django does, so there is one source.

## 2026-11-27 — Search engines (as fungalcharacters, "Search engines": honest only)
- `sitemap.xml` (pages, upcoming public events, hosted page) named in `robots.txt`; one official address
  (https://gulfcoastfungi.com) in every canonical link; a title and description on every page; link previews with a
  share image (`static/og-image.png`, 1200×630); WebSite and Organization on the home page; Dataset (CC0) on the three
  data pages. Sign-in, account and manage pages, and `/track/` lookups, carry `noindex`.
- Search Console and Bing verification are the Website Administrator's (DNS records).

## 2026-11-27 — Versions
- Python 3.13, Django 6.1 (6.1.3). Django's supported-versions page (djangoproject.com/download, read 2026-11-27):
  6.1 mainstream support ends April 2027, extended (security) support ends **December 2027**. Plan unchanged from
  2026-11-01: move to 6.2 LTS after its April 2027 release (6.2 supported to April 2030).
- PostgreSQL 17 with PostGIS 3.5 (`postgis/postgis:17-3.5`, on Docker Hub; published for amd64 only, so the Mac runs it
  emulated). Was PostgreSQL 16 + PostGIS 3.5. Matches fungalcharacters' PostgreSQL 17; same PostGIS version as before,
  so the restored extension needs no upgrade. Tested 2026-11-27 by restoring the newest server dump (see the report).
- Database volume `gulfcoastfungi_pgdata` (new); the data moves by dump and restore, the old volume is not reused.
- Every dependency pinned, including indirect ones (requirements.txt).

## 2026-11-27 — Settings
- Settings come from environment variables like fungalcharacters (`DATABASE_HOST`, `DATABASE_PASSWORD`, …) instead of
  `DATABASE_URL`/`EMAIL_URL`. No SQLite fallback: tests run on PostgreSQL, as the server does.
- Production: HTTPS redirect, secure cookies, HSTS (one hour to start; `SECURE_HSTS_SECONDS`), includeSubDomains.
  HSTS preload is not set and its check (security.W021) is silenced on purpose: joining the preload list is hard to
  undo, so it waits for Will.
- The audit log records the visitor's address from the last X-Forwarded-For entry (the one nginx adds); the first entry
  can be forged by the visitor.

## 2026-11-27 — Tools and the one throttle
- The iNaturalist scripts moved from `data/` to `tools/` and share one throttle (`tools/throttle.py`): 1 request a
  second, a descriptive User-Agent, stop on HTTP 429, retry only network or server errors. A test fails if any other
  file opens a network connection. The site itself makes no outside calls.

## 2026-11-27 — Data kept off GitHub
- `hosted/` (Brian Hunt's page) and `data/held/` (field descriptions written by others on iNaturalist; also the output
  of `tools/inat_dna_quality.py`, which names iNaturalist users) are git-ignored and deployed from the Mac until Will
  confirms their terms (DATA_LICENSE.md). `deploy/deploy.sh` refuses to deploy without them.
- `data/groups.csv` keeps only the columns the Connections page shows; the old file's notes (names of people, private
  remarks) stayed in Claude_AI.

## 2026-12-02 — Home page reorganized (Will, 2026-12-02: "cluttered … keep all of the information, but not necessarily as is")
- New "What you have to do" card, Will's five steps: have an iNaturalist account, take good pictures, dry the specimen
  properly, bag it with its iNaturalist number, send it to us (email first, as every other page says).
- Order: what this is and who can take part (with an "Email for an invitation" button), then the five steps, then
  what we do for you and the free/paid limits, then other ways in, who we are, background. Every fact the page carried
  is still on it; text that duplicated the new steps was folded into them.
- Cards in two columns (one on phones) with real h3 headings instead of bold spans, so the page has a heading outline.
- On phones the header no longer stays on screen while scrolling: the menu wraps to two lines and covered too much.

## 2026-12-02 — One path: get started collecting (Will, 2026-12-02)
- "Focus all on motivating people to GET STARTED with collecting process … I don't want confusion, just a direct
  method." The How to help, Wanted, Field volunteers and Bench volunteers pages are removed, with every link to them
  and every call for volunteers. Their addresses (and the old `.html` names) answer 301 to the home page
  (`REMOVED_PAGES` in pages/urls.py), so shared links still land somewhere useful.
- The home page is one path: what this is, "Get started: 5 steps", the five steps with MycoMap's photo, drying, bag and
  mailing details (each linked to that section of mycomap.org/protocols, read 2026-12-02), then what we do, the
  limits, collecting with others, why it matters, who we are. Dates speak of now through Spring 2027.
- The background cards not about getting started (Built on others' work, How we think about being wrong, Lumen Granuli
  Praecisi, Not the Gulf Coast Fungi Fest) moved, unchanged, to About.
- The menu's Sign in is a plain link; the highlighted button in the header is "Get started" (/#steps).
- The shared disclaimer is at the bottom of every page only, Brian Hunt's hosted page included; the exception is noted
  in Claude_AI/shared_reference/disclaimer/README.md.
- The Track page explains failed sequences itself (sources on the page), since the help page that did is gone.

## 2026-12-04 — iNaturalist Help page reworked for use (Will: "needs a big user experience improvement")
- Order: ready-made searches first (cards), then the builder, then the reference. Same facts, links and example
  searches as before (tools/inat_help_check.py still finds every example link).
- Builder: two columns; the common boxes shown, the rest under "More options"; long label notes moved into hints
  under each box (aria-describedby); the search address and its buttons stay in view at the bottom of the screen
  while the builder is (not on phones, where the box would cover too much).
- The address-piece tables and the 247-row field list are folded (`<details>`); typing in the field filter opens the
  list. Repeated "open" links carry the row's name for screen readers.
- Long code samples wrap, so the page no longer scrolls sideways on phones. The page went from about 23,000 to
  3,500 pixels tall on a desktop.

## 2026-12-06 — Scanner-ready tracker (Will's go, 2026-12-05 07:06; GCF_UPDATE_2026-12-06)
- One code reader, `tracking/codes.py`, used by the specimen form, the specimens search, Scan tubes, Verify strip and
  the public /track/. An iNaturalist number is 5 to 15 digits, or a link to `/observations/<n>` on an inaturalist
  domain; a slip number is 2 to 4 hyphen-separated letter-and-digit parts with at least one digit, upper-cased. This
  fixed /track/ reading `AL26-00018` as observation 18. A bare number under 5 digits is no longer accepted.
- Specimen gains `slip_number` (unique when not blank, stored upper-case) and `practice`; Plate gains `orientation`
  (H to A, MycoMap's "Left to Right", by default), `practice`, `skipped`, `verified_strips` and `scan_trail` (JSON
  lists on the plate rather than new tables: one plate holds at most 96 tubes). Migration 0003. The "Invited" status
  is shown as "Told where to send it"; the stored value stays `invited`.
- Scan tubes and Verify strip live in `tracking/scan_views.py`. Each scan is a POST, then a redirect. A refusal
  changes nothing and says why. Undo takes back the last fill or skip on that plate, and refuses if that tube was
  changed since. Verify progress is kept in the session and restarts if the strip's tubes change; any change to a
  strip (scan, skip, undo, a specimen form edit or add) clears its verified mark.
- Practice records never appear on /track/ and sit only under the specimens list's Practice tab; the other tabs and
  counts are real specimens only. Practice and real never share a plate (Specimen.clean and Scan tubes).
- Download for MycoMap: filled tubes only, in plate order; Order is the tube's place in that order (1 to 96), so a
  left-empty tube shows as a gap. To be checked against MycoMap's Pending Plates CSV before the first real plate.
- `static/js/scan-fields.js`: in forms marked `data-scan-form`, Enter moves to the next field (a scanner ends each code
  with Enter); Enter on the last field or the Save button submits.

## 2026-12-06 — Coverage: Louisiana, Mississippi, Alabama and Florida (Will, 2026-12-06)
- Every place the site says where it works names the four states (read on mycomap.org/network/ the same day: Alabama
  and Florida as Mycota Lab, Mississippi and Louisiana as "2026 Addition"); the header's county line is gone and the
  link-preview image was remade without it. Statements that are still true about Baldwin County stay (Will's own
  county, the first plate, Tammy, the Permission page's rules, iNaturalist Help's examples).
- Home page: the invitation notice, the "Then we do the rest" cards and the free/paid card are gone; six steps, the
  new second step being field data slips. Pages tests now check the home page's six steps and that no header or footer
  names the county.
- Pages tests: `_Text` had appended its own (empty) stack list as the first entry, so every page read as hidden text
  and the eating-words and US-English checks ran on nothing. Fixed; every public page passes them.
- Narrowed to coastal areas of the four states (Will, 2026-12-06): Home notice, About, Data and README.

## 2026-12-07 — About's acknowledgments rest on Will's own contact (Will, 2026-12-07)
- The people in "Built on others' work" are there because Will worked with them directly (Harte Singer, Elora Adamson
  and Marshall Archibald each led the validation training meetings Will attended). That is first-hand fact, not
  third-party information, so these credits need no outside source on the page.
- Roles change. Each entry gives the person's role as it stands when written, and the entry is updated when Will
  says it has changed; earlier credit stays.

## 2026-12-10 — Mail health page and capped error emails (Will, 2026-12-10)
- Resend's free plan (100 emails a day, shared by three sites) refuses mail over the quota without telling anyone, and
  Django logged a refused error email only to the server log. Two changes, both in `config/mail.py`:
- `config.mail.EmailBackend` (the default `EMAIL_BACKEND`) is Django's SMTP backend that records any batch that does
  not go out, by exception or by a short count under `fail_silently`. `/health/mail/` answers plain text, never
  cached: "mail ok", or "mail failing since <UTC time>, <reason>" until a send succeeds or a day passes. UptimeRobot
  watches it with a keyword monitor (Website Administrator), and its alerts do not go through Resend.
- `ThrottledAdminEmailHandler` replaces Django's error email: each distinct error (exception type and the line it
  was raised on) at most once an hour, and at most 10 error emails a UTC day, so password resets keep their share.
  Suppressed errors still go to the server log.

## 2026-12-12 — Printable flyer
Will asked for a one-page flyer to post or hand out. It is a site page, `/flyer/`, linked from the home page's steps,
so it carries the footer lines every page does and stays current with the site. Print styles (`@media print` in
`static/gcf.css`) keep light colors and fit one letter-size sheet; the menu, buttons and the page's own note are left
off paper. The diagram is shared with the home page through `pages/_flow_svg.html`. The QR code
(`static/qr-home.svg`, to https://gulfcoastfungi.com/) is a static file made once with segno 1.6.6 outside the
repo (error correction Q, 4-module quiet zone) and checked by decoding it from the printed PDF; it is not a
dependency of the site. The flyer names the Winter Online MycoBlitz 2027 and comes off when the blitz is over.

## 2026-12-12 — Specimen status "Sequence back; being checked"
Will's diagram has three steps after shipping (sequence, monitor, validate) that the tracker had no status for: a
collector saw "Shipped to the lab" until the result was posted. A new status, `checking`, sits between `shipped` and
`posted`. It is set by hand in Manage when the sequence comes back, needs a plate like the other plate statuses, and
shows on the public Track page with a line saying we validate it if MycoMap has not done so automatically.

## 2026-12-13 — One step for beginners; steps folded; year-round
Will: beginners are wanted in numbers and should decide to start before meeting the details (slips, drying). The
home page and the flyer open with one step, "email us", and a short line for experienced collectors pointing to the
six steps. On the home page each step shows its bold title; its details open under it (`<details>`, no script). The
"through spring 2027" line becomes a planning nudge for the first plate, and the site says Gulf Coast Fungi runs
year-round with no end date; blitzes are extra pushes. On the printed flyer only the poison-control line is kept from
the footer (Will, 2026-12-13); the web page at /flyer/ keeps every footer line.
- 2026-12-13 (same day): the two beginner email links fill in the subject "Get started", and the flyer asks for it,
  so a Proton filter can send the welcome reply to beginners only, when Will turns it on.

## 2026-12-13 — Post to iNaturalist in step 3
Will: posting comes first because it gives the iNaturalist number that tracking uses; collectors in these projects
intend to post. Step 3 is now "Take good pictures and post them to iNaturalist" (Open or Obscured, slip number in
Voucher Number(s)); step 5, "Bag it with its slip", now writes the iNaturalist number on the slip and bags it. Same
order as the diagram. Field data slips stay (Will: too many other references depend on them).

## 2026-12-14 — Official address for the hosted page, in a header
Google Search Console listed /documents/lumen-granuli-praecisi/ as "Duplicate without user-selected canonical".
Brian Hunt's page is served exactly as he sent it, so its official address is sent in an HTTP `Link: <…>;
rel="canonical"` header instead of a tag in his page. The other reasons in the same email (404s for removed pages,
redirects from old addresses, noindex on sign-in, Manage and Track lookups) are intentional.

## 2026-12-15 — The accessibility checker runs its own test browser and always closes it
Shared DECISIONS.md 2026-12-15 (Website Administrator): runs of `tools/a11y` against /Applications/Google Chrome.app
left seven hidden Chrome copies that caught Will's double-clicked .html files. `audit.js` now launches a pinned
chrome-headless-shell (Chrome for Testing, `npm run install-browser`, in the gitignored `.browsers/`), headless, on a
port it picks itself, with a throwaway profile; it closes the browser and deletes the profile in a `finally` block and on
exit, Ctrl-C, SIGTERM and SIGHUP, and each run first sweeps orphans of a run killed with kill -9. Tested: a full run, an
interrupted run, a terminated run and a kill -9 followed by a run; nothing left running, no profile left. Usage drops the
port: `node audit.js <base> <session or -> <paths>`.

## 2026-12-15 — iNaturalist pace in the data tools
Shared DECISIONS.md 2026-12-09 (15:25), WORKSPACE.md R8 "iNaturalist pace": every iNaturalist request from the
workspace runs one every 3 seconds, at most 1,000 a run, one iNaturalist job at a time. In this repository it lives in
the one throttle: `tools/throttle.py` gains a per-run cap (`RequestCap`, raised before the request past it), and
`tools/inat.py` sets 3 seconds and 1,000 and holds a lock file (`.inat.lock`, gitignored) so a second iNaturalist job
stops at once. Jobs over 1,000 requests (county counts, about 1,600; the field list) keep each finished item in
`data/held/<job>_progress.json` and carry on when run again; the output is dated by the day the job started, and a job
older than 14 days starts over. The older copies in the project folder (Gulf_Coast_Fungi/data/) got the same 3 seconds
and cap; their county script points here, since it cannot carry on.

## 2026-12-17 — The counts refresh every month, and every count is kept
Will: "set up a regular monthly refresh. Keep historical records so we can compare progress over time."
- `data/inat_dna_counts_<date>.csv` and `data/inat_county_counts_<date>.csv`: one of each a month, in git, never
  overwritten or deleted. `tools/compare_counts.py` compares any two. The Baseline page keeps the first count
  (2026-11-03) beside the newest, under "Since the baseline".
- Every file counts the same places, by the place numbers in the file before it, so the once-only name lookups (about
  600 requests a refresh, and the Census county list) are gone.
- `tools/monthly_refresh.py`, started each morning by launchd on the Mac, does the month's work unattended within the
  iNaturalist pace: one run a morning, at most 1,000 requests. New counts wait in `data/held/new/` until checked
  against the last ones (places missing, sudden drops or jumps); wrong-looking counts are not published.
- Each row carries the day it was read (`read_on`), since a count can take two days; the pages show those days.
- It commits and deploys the count files alone (`deploy/deploy.sh --data`): never other work in the folder.
- Page text tied to a count is now computed or carries its own date (the states ahead of British Columbia; the MycoMap
  BC project's 14,296 on November 3, 2026).

## 2026-12-17 — The iNaturalist Help field list joins the monthly refresh
Will: "Yes add help to monthly refresh." `tools/inat_field_list.py` runs after the counts in the same unattended job;
`data/inat_fields_<date>.json` is kept each month like the counts, and the descriptions go to `data/held/` (not in
git) and the server. Nobody reads new fields before they show, so a field whose name or description mentions eating is
left out by `pages/inat_help.py`, and a list with many fields gone or an impossible count is held back (the month's counts still go up). The
example searches on the page are still re-tested by hand; the page gives the date of that test.

## 2026-12-17 — Tammy's full name and museum on the home page
Will: she approved her full name, Tammy Havel Kinney, in "Tammy got here first". The card names her with the Baldwin
County Heritage Museum in Elberta, Alabama, and ends with thanks to the museum for a foray location.

## 2026-12-17 — Tammy's figures refresh with the counts
Will: "Add Tammy's figures for the monthly refresh." The card's numbers (her fungi observations, her ITS barcodes in
all and in Baldwin County, the county's barcodes from everyone, and the fungi and species barcoded through her) come
from `data/inat_tammy319_<date>.csv`, eight requests a month (`tools/inat_observer_counts.py`). The first file holds the
figures of 2026-11-03 the card was written from (Gulf_Coast_Fungi/data/tammy319_2026-11-03.json). "Because of her" counts the fungi no one else has
barcoded in the county. She is found by user number, so a new login changes nothing. The first barcoded observation (a
wood ear, Foley, October 27, 2021) stays as written, and each month checks it is still her first; if not, or the
figures disagree with each other, her figures are held back alone (the counts still go up). The first file lacks the
species count (the card's 30 was counted in a way not recorded; 29 by rank "species" on 2026-12-17).

## 2026-12-19 — Tools: pages by invited creators (app `builds`)
Will: Brian Hunt's Lumen Granuli Praecisi becomes a permanent part of the site in a section where he and other creators
can list tools, with images, parts with source and comments, steps that move up and down, and versions kept as a history.
- By invitation only: an Admin makes someone a "Tool creator" in Manage, People. No public offer to list tools, and no
  public comments. Creators reach their own tools only; Admins all.
- A new version waits for an Admin, except from a creator marked trusted. A trusted creator's version also waits when it
  contains a word about eating (`EATING` in pages/inat_help.py), since the site says nothing about it.
- A version is edited as a private draft and locked when published. The next one starts as a copy of any published
  version. Every published version keeps its own address (`/tools/<tool>/v/1.0/`, not indexed).
- Nothing shows publicly, the menu item included, until a tool has a published version. The creator's
  private link shows the draft to whoever has it. It changes when a version is published, or when the creator asks for
  a new one, so an old link does not show later drafts. Hiding a tool also stops its private link and photos.
- Publish carries a stamp of what the page showed; if anything changed since, nothing is published. Every change locks
  the version. No creator can rename a tool while it waits for review, and a reviewed creator cannot after it is
  published. A trusted creator's new name is refused if it has a word about eating.
- Each version names its license (CC BY 4.0 unless the creator picks another); the footer's CC0 line is about the
  site's own text.
- Photos are resized to 1600 pixels, saved anew without the camera's hidden data (place, device), and kept in the
  database, so the nightly backup and the Mac's copy hold them with no server change. At about 250 KB each, 500 photos
  add about 125 MB to every dump; move them to files if it grows past that. The browser shrinks large photos before
  sending them, which keeps them under nginx's 5 MB limit.
- The app is called `builds` because `tools/` holds the data scripts.
- Brian's original page stays as it is at /documents/lumen-granuli-praecisi/. Its contents were put into a draft by
  `hosted/import/lumen_v1_0.py` (not in git, as his page is not). It is published only after he agrees.
- Will, the same day: his page is two entries, the light and "Taking Fungal Extractions", each with its own parts list,
  license and private link (split by `hosted/import/split_lumen.py`, not in git).
- Will, the same day: questions and answers are a general FAQ on each tool, reworded without names, so entries have no
  name fields.
- Creators tell Will when something does not work through "Report a problem" on every Tools page. A report is saved,
  shown to Admins in Manage, Tools until marked done, and emailed to the site's contact address.

## 2026-12-22 — pip-audit skips one Pillow advisory until a fix is released
Will chose this over leaving the check red. GHSA-rr9w-vmjp-9cg9 (CVE-2026-137940, published December 2026) reports that
Pillow's ImageMath can crash on a crafted image: "an application that runs an ImageMath divide or modulo against a `-1`
operand can be crashed." The site never uses ImageMath (only `Image.open`, `ImageOps` and saving, in
builds/images.py), so it cannot be reached here. Pillow 13.0.0 is the newest release and the advisory lists no fixed
version. checks.yml skips this one advisory and nothing else; when Pillow publishes a fix, pin it and remove the skip.

## 2026-12-23 — Tools allow taste words
Will: tasting a small piece and spitting it out is a widely used part of identifying mushrooms, so in Tools the word
rule allows it. `TOOL_WORDS` (builds/models.py) is `EATING` without "taste", "tastes", "tasted" and "tasting": those
no longer send a trusted creator's version for review or stop a creator's change of name. "Tasty" and every other
eating word still do. Only Tools: the site's own words (pages/tests.py) and the iNaturalist Help field list keep the
full rule. Like any factual claim, a tool page that says how to taste a fungus gives its source.

## 2026-12-23 — Tools photos open full size
Will: the page shows photos at most 640 by 560 pixels; they are kept at 1600. Each photo is a link to its full-size
image in a new tab, where the browser's zoom works; a "Photos" line in the tool's facts says so. No script, and the
page's layout is unchanged. A full-screen view on the same page (needs a script) can come later if wanted.
- Will, the same day: only a photo whose file is at least a fifth larger than the page draws it is a link
  (`mark_enlargeable` in builds/views.py, using gcf.css's desktop sizes); the facts line shows only when one is.

## 2026-12-24 — Tools renamed Guides
Will: the section now holds instructions as well as tools ("Specimen Collection"), so "Tools" was no longer accurate.
"Guides" keeps the menu's one-word pattern. Everything people see says Guides: the menu, headings, the eyebrow, Manage
(Guides, + Add a guide, Guide creator), the problem-report email and the field help. Addresses moved to `/guides/` and
`/manage/guides/`; every old `/tools/…` and `/manage/tools/…` address answers 301 to its new one, query string kept,
so links already sent (private previews included) keep working. The code keeps its names (app `builds`, model `Tool`,
URL names `tool_*`), as renaming them would change nothing people see.

