"""Values every page template uses: the main menu, the official address, and whether to ask search engines to skip
the page (sign-in, account and manage pages, and lookups on /track/)."""

from django.conf import settings

MAIN_NAV = [
    {"key": "home", "href": "/", "label": "Home"},
    {"key": "help", "href": "/help/", "label": "How to help"},
    {"key": "events", "href": "/events/", "label": "Events"},
    {"key": "track", "href": "/track/", "label": "Track"},
    {"key": "data", "href": "/data/", "label": "Data"},
    {"key": "about", "href": "/about/", "label": "About"},
]
PRIVATE_PREFIXES = ("/accounts/", "/manage/", "/django-admin/")
# The date the public page text last changed; shown in the footer. Change it with the text (CLAUDE.md).
TEXT_UPDATED = "2026-12-02"


def site(request):
    noindex = request.path.startswith(PRIVATE_PREFIXES) or (request.path == "/track/" and bool(request.GET))
    return {
        "SITE_NAME": settings.SITE_NAME,
        "site_url": settings.SITE_URL,
        "canonical_url": settings.SITE_URL + request.path,
        "main_nav": MAIN_NAV,
        "noindex": noindex,
        "text_updated": TEXT_UPDATED,
    }
