from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from config.mail import mail_health
from pages.seo import SITEMAPS

urlpatterns = [
    path("accounts/", include("allauth.urls")),
    path("events/", include("events.urls")),
    path("manage/", include("events.manage_urls")),
    path("manage/people/", include("accounts.urls")),
    path("manage/", include("tracking.manage_urls")),
    path("manage/tools/", include("builds.manage_urls")),
    path("tools/", include("builds.urls")),
    path("track/", include("tracking.urls")),
    path("django-admin/", admin.site.urls),
    path("health/mail/", mail_health, name="mail_health"),
    path("sitemap.xml", sitemap, {"sitemaps": SITEMAPS}, name="django.contrib.sitemaps.views.sitemap"),
    path("", include("pages.urls")),
]
