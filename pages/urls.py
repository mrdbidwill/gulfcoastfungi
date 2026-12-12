"""Public page addresses. The old static file names (about.html …) answer 301 to the new clean addresses, and the
addresses of removed pages answer 301 to the home page."""

from django.templatetags.static import static
from django.urls import path, re_path
from django.views.generic import RedirectView

from . import hosted, views

app_name = "pages"

TEXT_PAGES = ["permission", "connections", "about", "flyer"]
# Removed 2026-12-02 (DECISIONS.md, "One path: get started collecting"); links to them land on the home page.
REMOVED_PAGES = ["help", "wanted", "bench", "field"]

# Old address -> new address (DECISIONS.md, "Pages app"). events.html was the unlinked static Events page; the
# Events list has been /events/ since 2026-11-03.
OLD_ADDRESSES = {
    "index.html": "/",
    **{f"{n}.html": f"/{n}/" for n in TEXT_PAGES},
    **{f"{n}.html": "/" for n in REMOVED_PAGES},
    **{f"{n}/": "/" for n in REMOVED_PAGES},
    "events.html": "/events/",
    "data.html": "/data/",
    "data-all.html": "/data/all/",
    "counties.html": "/data/counties/",
    "inat-help.html": "/data/inat-help/",
    "documents/lumen-granuli-praecisi/index.html": "/documents/lumen-granuli-praecisi/",
}


class StaticRedirect(RedirectView):
    """The old stylesheet and logo addresses, for anything that linked to them."""

    permanent = True
    name = ""

    def get_redirect_url(self, *args, **kwargs):
        return static(self.name)


urlpatterns = [
    path("", views.text_page, {"name": "home"}, name="home"),
    *[path(f"{n}/", views.text_page, {"name": n}, name=n) for n in TEXT_PAGES],
    path("data/", views.baseline, name="data"),
    path("data/all/", views.every_state, name="data_all"),
    path("data/counties/", views.counties, name="counties"),
    path("data/inat-help/", views.inat_help_page, name="inat_help"),
    path("documents/<slug:slug>/", hosted.page, name="hosted"),
    path("documents/<slug:slug>/images_web/<str:name>", hosted.image, name="hosted_image"),
    path("robots.txt", views.robots_txt, name="robots"),
    *[
        re_path("^" + old.replace(".", r"\.") + "$", RedirectView.as_view(url=new, permanent=True, query_string=True))
        for old, new in OLD_ADDRESSES.items()
    ],
    path("style.css", StaticRedirect.as_view(name="gcf.css")),
    path("logo.svg", StaticRedirect.as_view(name="logo.svg")),
]
