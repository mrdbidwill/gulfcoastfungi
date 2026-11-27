from django.urls import path

from . import manage_views as v

urlpatterns = [
    path("", v.dashboard, name="manage_events"),
    path("events/add/", v.event_add, name="event_add"),
    path("events/<int:pk>/edit/", v.event_edit, name="event_edit"),
    path("events/<int:pk>/delete/", v.event_delete, name="event_delete"),
    path("events/<int:pk>/restore/", v.event_restore, name="event_restore"),
]
