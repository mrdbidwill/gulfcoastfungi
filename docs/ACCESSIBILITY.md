# Accessibility

Standard: WCAG 2.2 level AA everywhere, and AAA contrast (at least 7:1) for text in light and dark modes, the same
standard as fungalcharacters.org.

## What the site does
- Follows the reader's light or dark setting; all text reaches 7:1 contrast in both (colors in `static/gcf.css`,
  adjusted 2026-11-27).
- A "Skip to content" link; the current page marked in the menu (`aria-current`); a visible focus outline.
- One `h1` per page and headings in order; every table column has a header; every form field has a label.
- Works at phone width (tables scroll on their own).

## Automated audit (run after any change to pages or styles)
Tool: `tools/a11y/audit.js` (axe-core 4.10.3 through Chrome), copied from fungalcharacters. It checks every rule
tagged WCAG 2.0/2.1/2.2 A, AA, AAA and best-practice, in light and dark mode.

How to run (Claude runs it): start the local site (`docker compose up -d`), then
`cd tools/a11y && npm install && npm run install-browser` (once), and
`node audit.js http://127.0.0.1:8010 - / /about/ ...` (pass a session id instead of `-` to audit signed-in pages).
The tool starts its own headless test browser (Chrome for Testing's chrome-headless-shell, version pinned in
package.json, kept in tools/a11y/.browsers/) with a fresh throwaway profile, and closes it and deletes the profile when
the run ends, fails or is interrupted; the next run also sweeps any left by a run killed outright. It never uses
/Applications/Google Chrome.app, which once left hidden browsers that caught Will's file opens (2026-12-15).
Screenshots and PDF prints of pages (the flyer) use the same test browser, never Will's Chrome.

Run 2026-12-24 (Tools renamed Guides): signed in as an admin, Manage Guides, a guide's work page, People, and a
guide's private preview, 0 violations in light and dark.

Run 2026-12-24 (a draft's "Before it can be published" note says where to fix each item and links there): signed
in as an admin, a tool's work page with the note, 0 violations in light and dark.

Run 2026-12-23 (only Tools photos larger than shown are links): two tools' previews, 0 violations in light and
dark.

Run 2026-12-23 (Tools photos open full size when clicked): a tool's private preview with 12 photos, 0 violations
in light and dark.

Run 2026-12-23 (a draft's Manage page gains "Preview this draft"): signed in as an admin, a tool's work page with a
draft, 0 violations in light and dark. (A missing page audited locally shows Django's debug page, not the site's.)

Run 2026-12-23 (the footer's sign-in link reads "Sign in"): home, tools, events, 0 violations in light and dark.

Run 2026-12-22 (a tool's work page with no open draft: the line that published versions are locked and how to
start a new one): signed in as an admin, that page and the flyer, 0 violations in light and dark. The checker now
waits for its test browser to close before deleting the profile, so the delete no longer races it.

Run 2026-12-19 (Tools: the list, a tool and one of its versions, the private preview, the creators' work page, its forms
and delete page, Manage tools, add person, home): 0 violations in light and dark, after the dark-mode red of Delete
buttons was lightened (6.74:1). The work page again after it showed each part's source and the license: 0 violations. Also the FAQ and the problem
report form and list: 0 violations.

Run 2026-12-17 (home: Tammy's card reads its figures from the monthly refresh): home, 0 violations in light and
dark.

Run 2026-12-17 (home: Tammy's card gains her full name, the museum and a line of thanks; iNaturalist Help: the
field list of 2026-12-17): home and iNaturalist Help, 0 violations in light and dark.

Run 2026-12-17 (Baseline page: new table "Since the baseline"; dates on the Data pages): the three count pages,
0 violations in light and dark.

Run 2026-12-13 (again after step 3 became "Take good pictures and post them to iNaturalist": 0 violations).

Run 2026-12-13 (home: beginner "one step" box, the six steps folded under their titles with details and summary;
flyer reworked; dark mode gives the box the card background, since a link on the green tint measured 6.37:1): home and
flyer, 0 violations in light and dark.

Run 2026-12-12 (Track page: new step "Sequence back; being checked" and its line in "What the steps mean"):
track, 0 violations in light and dark.

Run 2026-12-12 (printable flyer at /flyer/: QR code image with alt text, the shared diagram, print styles; link
from home): home and flyer, 0 violations in light and dark.

Run 2026-12-12 ("How the pieces fit together" diagram on the home page: inline SVG with title, description and
the steps as a list; scrolls sideways on phones with a keyboard stop): home, 0 violations in light and dark.

Run 2026-12-12 (grey "(limits apply)" in the home notice): home, 0 violations in light and dark.

Run 2026-12-11 (review fixes: all-day dates, event write-up paragraphs, sign-in text): events, sign-in,
sign-up, 0 violations in light and dark.

Run 2026-12-11 (sign-in moved to the footer and Events page; event dates with both ends): home, events, about,
sign-in, 0 violations in light and dark.

Run 2026-12-11 (sign-in page without the sign-up line; new sign-up-closed page): /accounts/login/ and
/accounts/signup/, 0 violations in light and dark.

Run 2026-12-10 (review fixes: notice, blitz card, US dates): home, about, data, data/all, data/counties,
data/inat-help, permission: 0 violations in light and dark. Earlier the same day (Winter MycoBlitz card): home and
about, 0 violations.

Run 2026-12-06 (scanner-ready tracker, four-state coverage): public pages (home, permission, connections, about,
data, data/all, data/counties, data/inat-help, events, track empty, with a slip lookup and with bad input, sign-in) and,
signed in as an admin, specimens (with the Practice tab), add specimen (empty and from a scan), plates, add plate, a
practice plate, edit plate, Scan tubes (before and after a scan), Verify strip (verified and checking again), people:
0 violations in light and dark. Fixed on the way: the Practice badge, `.badge.warn` and `.badge.ok` in dark mode
(below 7:1), the plate page's heading order, and a keyboard stop on the scrolling strip table.

Run 2026-12-02 (public pages after the pages were cut to one path): home, permission, connections, about,
data, data/all, data/counties, data/inat-help, events, track (empty and with a lookup), sign-in: 24 page views,
0 violations. Full run 2026-11-27 (help, wanted, bench and field have since been removed): 27 pages × 2 color schemes = 54 page views, **0 violations** on the site's own pages:
home, help, wanted, permission, connections, bench, field, about, data, data/all, data/counties, data/inat-help,
events, track (empty and with a lookup), sign-in; signed in as an admin: manage events, add event, people, add person,
specimens, add specimen, plates, add plate, a plate's tube grid, change password, sign-in security.
Not audited: Django's own admin pages (used only by admins).

## Known limits
- Brian Hunt's hosted page (/documents/lumen-granuli-praecisi/) is served exactly as he sent it. The audit finds
  contrast and landmark issues inside his page (34 + 1 + 1 + 31 in each color scheme on 2026-11-27); they are his to
  change, not ours.
- Not yet tested with a screen reader (VoiceOver, NVDA) by a person.
