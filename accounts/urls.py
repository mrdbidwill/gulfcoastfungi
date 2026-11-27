from django.urls import path

from . import views

urlpatterns = [
    path("", views.people, name="people"),
    path("add/", views.person_add, name="person_add"),
    path("<int:pk>/", views.person_edit, name="person_edit"),
]
