from django.urls import path
from django.views.generic import RedirectView

from . import manage_views as v
from . import scan_views as sv

urlpatterns = [
    path("specimens/", v.specimens, name="specimens"),
    path("specimens/add/", v.specimen_add, name="specimen_add"),
    path("specimens/<int:pk>/edit/", v.specimen_edit, name="specimen_edit"),
    path("plates/", v.plates, name="plates"),
    path("trays/", RedirectView.as_view(pattern_name="plates")),  # old address (renamed 2026-11-08), for bookmarks
    path("plates/add/", v.plate_add, name="plate_add"),
    path("plates/<int:pk>/", v.plate_detail, name="plate_detail"),
    path("plates/<int:pk>/edit/", v.plate_edit, name="plate_edit"),
    path("plates/<int:pk>/ship/", v.plate_ship, name="plate_ship"),
    path("plates/<int:pk>/scan/", sv.scan, name="plate_scan"),
    path("plates/<int:pk>/scan/skip/", sv.skip, name="plate_skip"),
    path("plates/<int:pk>/scan/undo/", sv.undo, name="plate_undo"),
    path("plates/<int:pk>/verify/<int:strip>/", sv.verify, name="plate_verify"),
    path("plates/<int:pk>/mycomap.csv", sv.mycomap_csv, name="plate_csv"),
]
