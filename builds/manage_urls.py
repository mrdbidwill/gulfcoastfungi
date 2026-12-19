from django.urls import path

from . import manage_views as v

urlpatterns = [
    path("", v.tools, name="manage_tools"),
    path("add/", v.tool_add, name="tool_add"),
    path("problem/", v.problem_report, name="problem_report"),
    path("problem/<int:pk>/done/", v.problem_done, name="problem_done"),
    path("<int:pk>/", v.tool_work, name="tool_work"),
    path("<int:pk>/details/", v.tool_edit, name="tool_edit"),
    path("<int:pk>/new-link/", v.preview_renew, name="preview_renew"),
    path("version/<int:pk>/", v.version_edit, name="version_edit"),
    path("version/<int:pk>/new/", v.version_new, name="version_new"),
    path("version/<int:pk>/discard/", v.version_discard, name="version_discard"),
    path("version/<int:pk>/<str:action>/", v.version_action, name="version_action"),
    path("version/<int:pk>/add/<str:kind>/", v.item_add, name="item_add"),
    path("item/<str:kind>/<int:pk>/", v.item_edit, name="item_edit"),
    path("item/<str:kind>/<int:pk>/delete/", v.item_delete, name="item_delete"),
    path("item/<str:kind>/<int:pk>/move/", v.item_move, name="item_move"),
]
