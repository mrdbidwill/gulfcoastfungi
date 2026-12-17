"""The public pages of gulfcoastfungi.com. Until 2026-11-27 these were static files written by build_site.py and
build_data_pages.py; the text is unchanged (docs/DECISIONS.md, "Pages app")."""

from dataclasses import dataclass
from datetime import date

from django.http import HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_safe

from . import data, inat_help, seo


@dataclass(frozen=True)
class Page:
    path: str
    title: str
    description: str
    nav: str = ""


# Titles and descriptions as the builders wrote them.
PAGES = {
    "home": Page(
        "",
        "Home",
        "Get your mushroom sequenced. Improve science for everyone. A volunteer effort on the U.S. Gulf Coast to increase the number of DNA-sequenced fungi, through MycoMap and iNaturalist.",
        "home",
    ),
    "permission": Page(
        "permission/",
        "Permission",
        "Where collecting fungi for science is and is not allowed, with the published rules as checked for Baldwin County, "
        "Alabama.",
    ),
    "connections": Page(
        "connections/",
        "Connections",
        "The organizations and tools Gulf Coast Fungi works with: MycoMap, iNaturalist, FunDiS, Mycota Lab, dikarya.us.",
    ),
    "about": Page(
        "about/",
        "About",
        "What Gulf Coast Fungi is, who is behind it, how to get in touch, and what this site will and will not say.",
        "about",
    ),
    "flyer": Page(
        "flyer/",
        "Flyer",
        "A one-page flyer to print: how to get a Gulf Coast mushroom specimen DNA sequenced through Gulf Coast Fungi, "
        "in six steps, with a diagram and a QR code to the site.",
    ),
    "data": Page(
        "data/",
        "Baseline",
        "DNA-sequenced fungi observations on iNaturalist for the Gulf states, the US, Canada, and the MycoMap BC example.",
        "data",
    ),
    "data_all": Page(
        "data/all/",
        "Every state and province",
        "iNaturalist fungi observations with DNA barcodes for every US state and Canadian province.",
        "data",
    ),
    "counties": Page(
        "data/counties/",
        "Counties",
        "iNaturalist fungi observations with DNA barcodes for every county of Texas, Louisiana, Mississippi, Alabama, and Florida.",
        "data",
    ),
    "inat_help": Page(
        "data/inat-help/",
        "iNaturalist Help",
        "How to search anyone's iNaturalist observations by observer, taxon, place, date, DNA barcode, provisional name and other observation fields, with a link builder and a searchable list of field names.",
        "data",
    ),
}
DATA_SUBNAV = [
    ("data", "Baseline"),
    ("counties", "Counties"),
    ("data_all", "Every state and province"),
    ("inat_help", "iNaturalist Help"),
]


def _us_date(iso):
    """2026-11-03 -> November 3, 2026 (US style in running text)."""
    d = date.fromisoformat(iso)
    return f"{d:%B} {d.day}, {d.year}"


def _read_on(c):
    """The day the counts were read, or the first and last: January 1 to January 2, 2027."""
    first, last = _us_date(c["first_read"]), _us_date(c["date"])
    if first == last:
        return last
    return f"{first.removesuffix(last[-6:])} to {last}"


def _render(request, name, template=None, **extra):
    page = PAGES[name]
    ctx = {"title": page.title, "description": page.description, "nav": page.nav, "page": name}
    if page.nav == "data":
        ctx["subnav"] = [{"href": reverse(f"pages:{k}"), "label": label, "on": k == name} for k, label in DATA_SUBNAV]
    ctx.update(extra)
    return render(request, template or f"pages/{name}.html", ctx)


@require_safe
def text_page(request, name):
    extra = {}
    if name == "home":
        extra["structured_data"] = seo.home_data()
        t = data.tammy()
        extra["tammy"] = t | {
            "read_on": _read_on(t),
            "nearly_all": t["fungi_in_baldwin"] >= 0.9 * t["fungi_verifiable"],
        }
    if name == "connections":
        extra["groups"] = data.groups()
    return _render(request, name, **extra)


@require_safe
def baseline(request):
    c = data.state_counts()
    sd = seo.dataset(
        "/data/",
        "DNA-barcoded fungi observations on iNaturalist: the five Gulf states and comparisons",
        PAGES["data"].description,
        c["date"],
        "Alabama, Florida, Louisiana, Mississippi and Texas, United States",
    )
    p = data.progress()
    return _render(
        request,
        "data",
        counts=c,
        read_on=_read_on(c),
        progress=p["rows"],
        baseline_on=_us_date(p["baseline"]),
        structured_data=sd,
    )


@require_safe
def every_state(request):
    c = data.state_counts()
    sd = seo.dataset(
        "/data/all/",
        "DNA-barcoded fungi observations on iNaturalist by US state and Canadian province",
        PAGES["data_all"].description,
        c["date"],
        "United States and Canada",
    )
    return _render(request, "data_all", counts=c, read_on=_read_on(c), structured_data=sd)


@require_safe
def counties(request):
    c = data.county_counts()
    sd = seo.dataset(
        "/data/counties/",
        "DNA-barcoded fungi observations on iNaturalist by county of the five Gulf states",
        PAGES["counties"].description,
        c["date"],
        "Counties and parishes of Alabama, Florida, Louisiana, Mississippi and Texas, United States",
    )
    return _render(request, "counties", counties=c, read_on=_read_on(c), structured_data=sd)


@require_safe
def inat_help_page(request):
    ctx = {**inat_help.context()}
    ctx["read_on"] = _read_on(ctx)
    return _render(request, "inat_help", help=ctx, read_on=ctx["read_on"], footer_label="Field list")


@require_safe
def robots_txt(request):
    lines = ["User-agent: *", "Allow: /", "", "Sitemap: https://gulfcoastfungi.com/sitemap.xml", ""]
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")
