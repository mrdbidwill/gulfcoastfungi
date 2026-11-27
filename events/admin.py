from django.contrib import admin

from .models import Event


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ["title", "group", "starts_at", "where", "published", "deleted_at"]
    list_filter = ["group", "published"]
    search_fields = ["title", "where"]
