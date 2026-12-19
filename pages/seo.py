"""Search engines (docs/DECISIONS.md, "Search engines"): one official address per page, structured data, sitemap.

Honest by design: everything here describes what is already on the page; nothing is shown only to search engines.
"""

import json

from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.urls import reverse
from django.utils.safestring import mark_safe

CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
ORGANIZATION = {
    "@type": "Organization",
    "@id": f"{settings.SITE_URL}/#organization",
    "name": "Gulf Coast Fungi",
    "url": f"{settings.SITE_URL}/",
    "email": settings.CONTACT_EMAIL,
    "logo": f"{settings.SITE_URL}/static/logo.svg",
    "areaServed": [{"@type": "State", "name": state} for state in ("Louisiana", "Mississippi", "Alabama", "Florida")],
}


def jsonld(data):
    """A <script type="application/ld+json"> block, escaped so the data can never close the tag."""
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    text = text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return mark_safe(f'<script type="application/ld+json">{text}</script>')  # noqa: S308 (escaped above)


def home_data():
    return jsonld(
        {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "WebSite",
                    "@id": f"{settings.SITE_URL}/#website",
                    "name": "Gulf Coast Fungi",
                    "url": f"{settings.SITE_URL}/",
                    "inLanguage": "en-US",
                    "publisher": {"@id": ORGANIZATION["@id"]},
                },
                ORGANIZATION,
            ],
        }
    )


def dataset(path, name, description, date, spatial):
    """Dataset markup for a Data page (Google Dataset Search). The numbers are CC0, like all text on the site."""
    return jsonld(
        {
            "@context": "https://schema.org",
            "@type": "Dataset",
            "name": name,
            "description": description,
            "url": settings.SITE_URL + path,
            "license": CC0,
            "isAccessibleForFree": True,
            "creator": ORGANIZATION,
            "dateModified": date,
            "spatialCoverage": spatial,
            "isBasedOn": "https://www.inaturalist.org/observations",
            "measurementTechnique": "Counts from the iNaturalist API: verifiable observations in the iconic taxon Fungi, "
            "and those carrying the observation fields DNA Barcode ITS or DNA Barcode LSU.",
        }
    )


class _Site(Sitemap):
    protocol = "https"

    def get_domain(self, site=None):
        return settings.SITE_URL.split("://", 1)[1]


class PageSitemap(_Site):
    def items(self):
        from .hosted import available
        from .views import PAGES

        return [*PAGES, "events", "track"] + (["lumen"] if available("lumen-granuli-praecisi") else [])

    def location(self, item):
        if item == "events":
            return reverse("event_list")
        if item == "track":
            return reverse("track")
        if item == "lumen":
            return reverse("pages:hosted", args=["lumen-granuli-praecisi"])
        return reverse(f"pages:{item}")


class ToolSitemap(_Site):
    def items(self):
        from builds.models import Tool

        tools = list(Tool.objects.public())
        return ["list", *tools] if tools else []

    def location(self, obj):
        return reverse("tool_list") if obj == "list" else obj.get_absolute_url()

    def lastmod(self, obj):
        return None if obj == "list" else obj.current.published_at


class EventSitemap(_Site):
    def items(self):
        from events.models import Event

        return Event.objects.public().upcoming()

    def location(self, obj):
        return reverse("event_detail", args=[obj.pk])

    def lastmod(self, obj):
        return obj.updated_at


SITEMAPS = {"pages": PageSitemap, "tools": ToolSitemap, "events": EventSitemap}
