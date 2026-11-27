from django.contrib import admin

from .models import Plate, Specimen, StatusChange


class HistoryInline(admin.TabularInline):
    model = StatusChange
    extra = 0
    readonly_fields = ("status", "at", "by")


@admin.register(Specimen)
class SpecimenAdmin(admin.ModelAdmin):
    list_display = ("inat_id", "submitter_name", "status", "plate", "position", "updated_at")
    list_filter = ("status", "plate")
    search_fields = ("inat_id", "submitter_name", "submitter_email")
    inlines = [HistoryInline]
    readonly_fields = (
        "status",
        "status_changed_at",
    )  # change status in /manage/specimens/ so the public timeline is kept


@admin.register(Plate)
class PlateAdmin(admin.ModelAdmin):
    list_display = ("name", "mycomap_plate", "status", "shipped_on")
