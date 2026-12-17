import json
import re
from datetime import timedelta
from html.parser import HTMLParser

from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.models import Group
from events.models import Event

from . import data, hosted, inat_help
from .urls import OLD_ADDRESSES
from .views import _read_on

PUBLIC = [
    "/",
    "/permission/",
    "/connections/",
    "/about/",
    "/flyer/",
    "/data/",
    "/data/all/",
    "/data/counties/",
    "/data/inat-help/",
    "/events/",
    "/track/",
    "/accounts/login/",
]
DISCLAIMER = '<p class="disclaimer"><strong>No advice about consumption.</strong>'
POISON = "<strong>If you suspect a mushroom poisoning:</strong> call US Poison Control"
AI_LINE = (
    "Built with help from Claude, an AI assistant made by Anthropic. Will Johnston reviews and approves what is "
    "published here. AI can make mistakes, and so can people: please report errors to"
)
# build_site.py's text rules: nothing about eating mushrooms; US English.
EATING = re.compile(
    r"\b(edible|edibility|eat|eats|eating|eaten|ingest\w*|cook|cooks|cooked|cooking|recipes?|tast(e|es|ed|ing|y)|delicious|"
    r"psychedelic|psilocybin|hallucinogen\w*)\b",
    re.IGNORECASE,
)
BRITISH = re.compile(
    r"\b(licence|colour\w*|organis\w+|centre|behaviour|favour\w*|catalogue|analys(e|ed|ing)|programme|metre|"
    r"recognis\w+|travell\w+|grey)\b",
    re.IGNORECASE,
)


class _Text(HTMLParser):
    """Visible text, without scripts, styles and the head; without the shared disclaimer (which must name eating);
    and without the iNaturalist field table, whose descriptions are quoted as their creators wrote them."""

    SKIP = {"script", "style", "head"}

    def __init__(self):
        super().__init__()
        self.parts, self.stack, self.handlers = [], [], []

    def handle_starttag(self, tag, attrs):
        self.handlers += [name for name, _ in attrs if name.startswith("on")]
        a = dict(attrs)
        skip = tag in self.SKIP or a.get("class") == "disclaimer" or a.get("id") == "f_t"
        if tag not in ("br", "img", "input", "meta", "link", "option", "col", "hr"):
            self.stack.append(bool(skip or (self.stack and self.stack[-1])))

    def handle_endtag(self, tag):
        if tag not in ("br", "img", "input", "meta", "link", "option", "col", "hr") and self.stack:
            self.stack.pop()

    def handle_data(self, data):
        if not (self.stack and self.stack[-1]):
            self.parts.append(data)


def parse(body):
    p = _Text()
    p.feed(body)
    return " ".join(" ".join(p.parts).split()), p.handlers


def visible_text(body):
    return parse(body)[0]


class PublicPages(TestCase):
    def test_every_page_answers(self):
        for url in PUBLIC:
            self.assertEqual(self.client.get(url).status_code, 200, url)
            self.assertEqual(self.client.head(url).status_code, 200, url)

    def test_footer_lines_and_disclaimer_on_every_page(self):
        for url in PUBLIC:
            body = self.client.get(url).content.decode()
            self.assertIn(POISON, body, url)
            self.assertIn('<a href="tel:18002221222">1-800-222-1222</a>', body, url)
            self.assertIn(AI_LINE, body, url)
            self.assertIn("Text on this site: CC0 (no rights reserved)", body, url)
            main = body.split('<main id="main"><div class="wrap">', 1)[1].split("</main>", 1)[0].strip()
            self.assertFalse(main.startswith(DISCLAIMER), url)  # not at the top (Will, 2026-12-02)
            self.assertEqual(main.count(DISCLAIMER), 1, url)
            last = main.removesuffix("</div>").strip()
            self.assertTrue(last.endswith("</p>") and DISCLAIMER in last[last.rfind("<p ") :], url)  # last thing

    def test_no_inline_styles_or_scripts(self):
        """The Content-Security-Policy allows no inline style or script; every page must work under it."""
        for url in PUBLIC:
            body = self.client.get(url).content.decode()
            self.assertNotIn("style=", body, url)
            self.assertNotIn("<style", body, url)
            self.assertEqual(parse(body)[1], [], url)  # no onclick= and the like
            for attrs in re.findall(r"<script([^>]*)>", body):
                self.assertTrue("src=" in attrs or 'type="application/ld+json"' in attrs, (url, attrs))

    def test_csp_header_has_no_unsafe_inline(self):
        csp = self.client.get("/").headers["Content-Security-Policy"]
        self.assertIn("default-src 'self'", csp)
        self.assertNotIn("unsafe-inline", csp)

    def test_text_rules(self):
        for url in PUBLIC:
            text = visible_text(self.client.get(url).content.decode())
            self.assertIsNone(EATING.search(text), (url, EATING.search(text)))
            self.assertIsNone(BRITISH.search(text), (url, BRITISH.search(text)))

    def test_internal_links_resolve(self):
        seen = set()
        for url in PUBLIC:
            body = self.client.get(url).content.decode()
            for href in re.findall(r'href="(/[^"#]*)', body):
                if href in seen or href.startswith("/static/"):
                    continue
                if href.startswith("/documents/") and not hosted.available("lumen-granuli-praecisi"):
                    continue  # hosted/ is kept on the Mac only (DATA_LICENSE.md)
                seen.add(href)
                self.assertIn(self.client.get(href).status_code, (200, 302), (url, href))

    def test_old_addresses_redirect_permanently(self):
        for old, new in OLD_ADDRESSES.items():
            r = self.client.get("/" + old)
            self.assertEqual(r.status_code, 301, old)
            self.assertEqual(r["Location"], new, old)
        self.assertEqual(self.client.get("/counties.html?x=1")["Location"], "/data/counties/?x=1")
        self.assertEqual(self.client.get("/style.css").status_code, 301)

    def test_records_stays_gone(self):
        self.assertEqual(self.client.get("/records/").status_code, 404)

    def test_data_pages_read_the_csv_files(self):
        body = self.client.get("/data/").content.decode()
        self.assertIn('<a href="/data/counties/#AL">Alabama</a>', body)
        newest = _read_on(data.state_counts())
        self.assertIn(f"Counts read from iNaturalist on {newest}.", body)
        counties = self.client.get("/data/counties/").content.decode()
        self.assertIn("<td>Baldwin County</td>", counties)
        self.assertIn("67 counties", counties)
        self.assertIn(
            f"Field list read from iNaturalist on {_read_on(data.field_list())}.",
            self.client.get("/data/inat-help/").content.decode(),
        )

    def test_baseline_stays_the_first_count(self):
        """Each month adds a file; the page compares the newest with the first (docs/DECISIONS.md 2026-12-17)."""
        p = data.progress()
        self.assertEqual(p["baseline"], "2026-11-03")
        self.assertEqual({r["place"]: r["then"] for r in p["rows"]}["Gulf states together"], 7301)
        gulf = data.state_counts()["gulf_its"]
        self.assertEqual({r["place"]: r["now"] for r in p["rows"]}["Gulf states together"], gulf)
        body = self.client.get("/data/").content.decode()
        self.assertIn('<th scope="col" class="num">November 3, 2026</th>', body)

    def test_dates_read(self):
        days = [{"read_on": "2027-01-02"}, {"read_on": "2027-01-01"}]
        self.assertEqual(_read_on(data._read_dates(days, "")), "January 1 to January 2, 2027")
        self.assertEqual(_read_on(data._read_dates([{}], "2026-11-03")), "November 3, 2026")
        days = [{"read_on": "2026-12-31"}, {"read_on": "2027-01-01"}]
        self.assertEqual(_read_on(data._read_dates(days, "")), "December 31, 2026 to January 1, 2027")

    def test_fields_about_eating_are_left_out(self):
        """The field list is refreshed unattended; fields created by other people must keep to the site's rule."""

        def left_out(fid, name, description=""):
            return inat_help.left_out({"id": fid, "name": name, "description": description})

        for name in ("Edibility", "Inedible or not", "Food quality", "Consumed by people", "Psychoactive"):
            self.assertTrue(left_out(1, name), name)
        self.assertTrue(left_out(1, "Notes", "Was it eaten?"))
        self.assertFalse(left_out(1, "Substrate", "What it grows on"))
        shown = {f["name"]: f["id"] for f in inat_help.context()["fields"]}
        self.assertIn("DNA Barcode ITS", shown)
        self.assertEqual([n for n, i in shown.items() if inat_help.EATING.search(n)], [])

    def test_tammy_card_reads_the_newest_figures(self):
        t = data.tammy()
        body = visible_text(self.client.get("/").content.decode())
        self.assertIn(f"so {t['its_in_baldwin']} of its {t['baldwin_its_all_users']} are hers", body)
        self.assertIn(f"Counts from the iNaturalist API, {_read_on(t)}, refreshed each month", body)
        self.assertNotIn("{{", body)

    def test_names_in_a_sentence(self):
        self.assertEqual([data._and(n) for n in ("", "A", "AB", "ABC")], ["", "A", "A and B", "A, B, and C"])

    def test_connections_groups_from_csv(self):
        body = self.client.get("/connections/").content.decode()
        self.assertIn('<a href="https://gsmyco.org/" rel="noopener">Gulf South Mycological Society (GSMS)</a>', body)
        self.assertIn("Checked 2026-11-04.", body)


class SearchEngines(TestCase):
    def test_title_description_canonical_preview_on_every_page(self):
        for url in PUBLIC:
            body = self.client.get(url).content.decode()
            self.assertRegex(body, r"<title>\s*[^<\s][^<]* · Gulf Coast Fungi</title>", url)
            self.assertRegex(body, r'<meta name="description" content="[^"]{20,}">', url)
            self.assertIn(f'<link rel="canonical" href="https://gulfcoastfungi.com{url}">', body, url)
            self.assertIn('<meta property="og:image" content="https://gulfcoastfungi.com/static/og-image.png">', body)

    def test_flyer(self):
        """The printable flyer (Will, 2026-12-12): linked from home, six steps, the shared diagram, a QR code."""
        self.assertContains(self.client.get("/"), '<a class="b" href="/flyer/">Printable flyer</a>')
        body = self.client.get("/flyer/").content.decode()
        text = visible_text(body)
        self.assertIn(
            "New to this? Start with one step: email contact@gulfcoastfungi.com with the subject “Get started.”", text
        )
        self.assertIn(
            "The 6 steps: Have an iNaturalist account · Get field data slips · Take good pictures and post them to iNaturalist",
            text,
        )
        self.assertIn('<body class="flyer-page">', body)
        self.assertIn('<p class="foot mt10 poison">', body)  # the one footer line kept on paper (Will, 2026-12-13)
        self.assertIn("How a specimen moves between iNaturalist, Gulf Coast Fungi and MycoMap", body)
        self.assertIn('alt="QR code for gulfcoastfungi.com"', body)

    def test_home_page_coverage_and_six_steps(self):
        """GCF_UPDATE_2026-12-06: the four Gulf states, no invitation, no "Then we do the rest", six steps."""
        body = self.client.get("/").content.decode()
        text = visible_text(body)
        self.assertIn(
            "Send us your specimens (limits apply) from coastal areas of Louisiana, Mississippi, Alabama, or Florida",
            text,
        )
        self.assertIn("Texas and other states are not included for now.", text)
        self.assertIn("Winter Online MycoBlitz 2027: January 1–17", text)
        for gone in ("invitation", "Invited", "Then we do the rest", "up to 8", "Baldwin County, Alabama only"):
            self.assertNotIn(gone, text)
        steps = body.split('<ol class="steps">', 1)[1].split("</ol>", 1)[0]
        self.assertEqual(steps.count("<li>"), 6)
        self.assertEqual(steps.count("<details><summary>"), 6)  # details folded under the titles (Will, 2026-12-13)
        heads = re.findall(r"<li><details><summary><strong>([^<]+)</strong></summary>", steps)
        self.assertEqual(
            heads,
            [
                "Have an iNaturalist account.",
                "Get field data slips.",
                "Take good pictures and post them to iNaturalist.",
                "Dry the specimen properly.",
                "Bag it with its slip.",
                "Send it to us.",
            ],
        )
        self.assertIn("New to this? Start with one step: email us.", text)
        self.assertEqual(
            body.count('href="mailto:contact@gulfcoastfungi.com?subject=Get%20started"'), 2
        )  # Proton filter
        self.assertIn("Gulf Coast Fungi runs year-round, with no end date", text)
        self.assertNotIn("through spring 2027", text)
        self.assertIn('href="https://mycomap.org/field-data-slips"', steps)

    def test_no_county_in_header_or_footer(self):
        for url in PUBLIC:
            body = self.client.get(url).content.decode()
            header = body.split("<header>", 1)[1].split("</header>", 1)[0]
            footer = body.split('<footer class="site-foot">', 1)[1]
            self.assertNotIn("Baldwin County, Alabama", header, url)
            self.assertNotIn("Baldwin County, Alabama", footer, url)
            self.assertNotIn("Baldwin County", body.split('property="og:image:alt"', 1)[1].split(">", 1)[0], url)
        org = self._jsonld("/")[0]["@graph"][1]
        self.assertEqual([a["name"] for a in org["areaServed"]], ["Louisiana", "Mississippi", "Alabama", "Florida"])

    def _jsonld(self, url):
        body = self.client.get(url).content.decode()
        return [json.loads(m) for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>', body)]

    def test_structured_data(self):
        home = self._jsonld("/")[0]["@graph"]
        self.assertEqual({g["@type"] for g in home}, {"WebSite", "Organization"})
        for url in ("/data/", "/data/all/", "/data/counties/"):
            ds = self._jsonld(url)[0]
            self.assertEqual(ds["@type"], "Dataset", url)
            self.assertEqual(ds["license"], "https://creativecommons.org/publicdomain/zero/1.0/")

    def test_private_pages_not_indexed(self):
        self.assertContains(self.client.get("/accounts/login/"), '<meta name="robots" content="noindex">')
        self.assertContains(self.client.get("/track/?inat=5"), '<meta name="robots" content="noindex">')
        for url in ("/", "/track/", "/events/"):
            self.assertNotContains(self.client.get(url), 'name="robots"')

    def test_sitemap_and_robots(self):
        Event.objects.create(
            group=Group.objects.create(name="G", slug="g", trusted=True),
            title="Foray",
            starts_at=timezone.now() + timedelta(days=3),
            ends_at=timezone.now() + timedelta(days=3, hours=2),
            where="Park",
            published=True,
        )
        xml = self.client.get("/sitemap.xml").content.decode()
        for loc in ("https://gulfcoastfungi.com/", "https://gulfcoastfungi.com/data/counties/", "/events/"):
            self.assertIn(loc, xml)
        self.assertIn("https://gulfcoastfungi.com/events/", xml)
        self.assertNotIn("/accounts/", xml)
        robots = self.client.get("/robots.txt").content.decode()
        self.assertIn("Sitemap: https://gulfcoastfungi.com/sitemap.xml", robots)


class HostedPage(TestCase):
    def setUp(self):
        if not hosted.available("lumen-granuli-praecisi"):
            self.skipTest("hosted/ is kept on the Mac only (DATA_LICENSE.md)")

    def test_served_with_author_file_unchanged_and_disclaimer(self):
        r = self.client.get("/documents/lumen-granuli-praecisi/")
        self.assertEqual(r.status_code, 200)
        original = (hosted.HOSTED_DIR / "lumen_granuli_praecisi_v1_0" / "index.html").read_bytes()
        body = r.content
        self.assertEqual(body.count(DISCLAIMER.encode()), 1)
        stripped = re.sub(rb'<link rel="stylesheet" href="[^"]+"><p class="disclaimer">.*?</p>', b"", body)
        self.assertEqual(stripped, original)
        csp = r.headers["Content-Security-Policy"]
        self.assertIn("'sha256-", csp)
        self.assertNotIn("unsafe-inline", csp)
        self.assertEqual(
            r.headers["Link"], '<https://gulfcoastfungi.com/documents/lumen-granuli-praecisi/>; rel="canonical"'
        )

    def test_images_and_bad_names(self):
        self.assertEqual(self.client.get("/documents/lumen-granuli-praecisi/images_web/parts.jpg").status_code, 200)
        self.assertEqual(self.client.get("/documents/lumen-granuli-praecisi/images_web/..%2fx.jpg").status_code, 404)
        self.assertEqual(self.client.get("/documents/other/").status_code, 404)


@override_settings(DEBUG=False)
class Missing(TestCase):
    def test_unknown_address_is_404(self):
        self.assertEqual(self.client.get("/no-such-page/").status_code, 404)


class ProductionStaticFiles(TestCase):
    """With the production storage (hashed names from a manifest), a page that names a missing static file fails
    with a server error. Collect the files as the server does and render every page."""

    def test_every_page_renders_with_manifest_storage(self):
        import tempfile

        from django.core.management import call_command
        from django.test import override_settings as override

        with tempfile.TemporaryDirectory() as root:
            storages = {
                "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
                "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
            }
            with override(STATIC_ROOT=root, STORAGES=storages):
                call_command("collectstatic", interactive=False, verbosity=0)
                for url in PUBLIC:
                    self.assertEqual(self.client.get(url).status_code, 200, url)
