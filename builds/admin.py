from django.contrib import admin

from .models import ProblemReport, Tool, Version


@admin.register(Tool)
class ToolAdmin(admin.ModelAdmin):
    list_display = ["name", "creator_name", "owner", "hidden"]
    list_filter = ["hidden"]
    search_fields = ["name", "creator_name"]


@admin.register(Version)
class VersionAdmin(admin.ModelAdmin):
    list_display = ["tool", "number", "state", "license", "published_at", "published_by"]
    list_filter = ["state"]

    # To look at only: versions are edited and published in Manage, Tools, which keeps published ones locked
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(ProblemReport)
class ProblemReportAdmin(admin.ModelAdmin):
    list_display = ["created_at", "reporter", "page", "done"]
    list_filter = ["done"]
    readonly_fields = ["reporter", "text", "page", "browser"]
