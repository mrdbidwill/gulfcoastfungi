from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path, re_path
from django.views.generic import RedirectView

from config.mail import mail_health
from pages.seo import SITEMAPS

urlpatterns = [
    path("accounts/", include("allauth.urls")),
    path("events/", include("events.urls")),
    path("manage/", include("events.manage_urls")),
    path("manage/people/", include("accounts.urls")),
    path("manage/", include("tracking.manage_urls")),
    path("manage/guides/", include("builds.manage_urls")),
    path("guides/", include("builds.urls")),
    # Tools was renamed Guides (docs/DECISIONS.md 2026-12-24): every old address goes to its new one.
    re_path(
        r"^manage/tools/(?P<rest>.*)$",
        RedirectView.as_view(url="/manage/guides/%(rest)s", permanent=True, query_string=True),
    ),
    re_path(r"^tools/(?P<rest>.*)$", RedirectView.as_view(url="/guides/%(rest)s", permanent=True, query_string=True)),
    path("track/", include("tracking.urls")),
    path("django-admin/", admin.site.urls),
    path("health/mail/", mail_health, name="mail_health"),
    path("sitemap.xml", sitemap, {"sitemaps": SITEMAPS}, name="django.contrib.sitemaps.views.sitemap"),
    path("", include("pages.urls")),
]
