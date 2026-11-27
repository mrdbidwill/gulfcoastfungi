"""The public pages of gulfcoastfungi.com. Until 2026-11-27 these were static files written by build_site.py and
build_data_pages.py; the text is unchanged (docs/DECISIONS.md, "Pages app")."""

from dataclasses import dataclass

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
        "Get your mushroom sequenced. Improve science for everyone. A Baldwin County, Alabama effort to increase the number of DNA-sequenced fungi, through MycoMap and iNaturalist.",
        "home",
    ),
    "help": Page(
        "help/",
        "How to help",
        "What a collector, a bench volunteer, a foray leader, or a landowner can do now for Gulf Coast Fungi.",
        "help",
    ),
    "wanted": Page(
        "wanted/",
        "Wanted",
        "The genus wanted list: which fungi of Baldwin County, Alabama most need collections and DNA sequences, genus by genus.",
    ),
    "permission": Page(
        "permission/",
        "Permission",
        "Where collecting fungi for science is and is not allowed in Baldwin County, Alabama, with the published rules.",
    ),
    "connections": Page(
        "connections/",
        "Connections",
        "The organizations and tools Gulf Coast Fungi works with: MycoMap, iNaturalist, FunDiS, Mycota Lab, dikarya.us.",
    ),
    "bench": Page(
        "bench/",
        "Bench volunteers",
        "Bench volunteers take fungi specimens that collectors have already dried, bagged, and labeled, and get them ready for DNA sequencing.",
    ),
    "field": Page(
        "field/",
        "Field volunteers",
        "Mushrooms as a hobby: find, photograph, and collect fungi, and send your best finds for DNA sequencing.",
    ),
    "about": Page(
        "about/",
        "About",
        "What Gulf Coast Fungi is, who is behind it, how to get in touch, and what this site will and will not say.",
        "about",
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
    return _render(request, "data", counts=c, read_on=c["date"], structured_data=sd)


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
    return _render(request, "data_all", counts=c, read_on=c["date"], structured_data=sd)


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
    return _render(request, "counties", counties=c, read_on=c["date"], structured_data=sd)


@require_safe
def inat_help_page(request):
    ctx = inat_help.context()
    return _render(request, "inat_help", help=ctx, read_on=ctx["read_on"], footer_label="Field list")


@require_safe
def robots_txt(request):
    lines = ["User-agent: *", "Allow: /", "", "Sitemap: https://gulfcoastfungi.com/sitemap.xml", ""]
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")
