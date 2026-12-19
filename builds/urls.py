from django.urls import path

from . import views as v

urlpatterns = [
    path("", v.tool_list, name="tool_list"),
    path("photo/<str:name>.jpg", v.photo, name="tool_photo"),
    path("preview/<str:token>/", v.tool_preview, name="tool_preview"),
    path("<slug:slug>/", v.tool_detail, name="tool"),
    path("<slug:slug>/v/<str:number>/", v.tool_version, name="tool_version"),
]
