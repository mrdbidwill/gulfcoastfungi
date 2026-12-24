"""Values every page template uses: the main menu, the official address, and whether to ask search engines to skip
the page (sign-in, account and manage pages, and lookups on /track/)."""

from django.conf import settings

from builds.models import Tool

MAIN_NAV = [
    {"key": "home", "href": "/", "label": "Home"},
    {"key": "events", "href": "/events/", "label": "Events"},
    {"key": "track", "href": "/track/", "label": "Track"},
    {"key": "data", "href": "/data/", "label": "Data"},
    {"key": "about", "href": "/about/", "label": "About"},
]
TOOLS_NAV = {"key": "tools", "href": "/guides/", "label": "Guides"}  # in the menu once a guide is published
PRIVATE_PREFIXES = ("/accounts/", "/manage/", "/django-admin/", "/guides/preview/", "/tools/preview/")
# The date the public page text last changed; shown in the footer. Change it with the text (CLAUDE.md).
TEXT_UPDATED = "2026-12-24"


def site(request):
    noindex = request.path.startswith(PRIVATE_PREFIXES) or (request.path == "/track/" and bool(request.GET))
    return {
        "SITE_NAME": settings.SITE_NAME,
        "site_url": settings.SITE_URL,
        "canonical_url": settings.SITE_URL + request.path,
        "main_nav": [*MAIN_NAV[:-1], TOOLS_NAV, MAIN_NAV[-1]] if Tool.objects.public().exists() else MAIN_NAV,
        "noindex": noindex,
        "text_updated": TEXT_UPDATED,
    }
