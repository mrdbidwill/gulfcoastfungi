from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Group, Membership, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ["email"]
    list_display = ["email", "display_name", "role", "must_change_password", "is_active", "last_login"]
    list_filter = ["role", "is_active", "must_change_password"]
    search_fields = ["email", "display_name", "inat_login"]
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Profile", {"fields": ("display_name", "first_name", "last_name", "phone", "inat_login")}),
        (
            "Role",
            {
                "fields": (
                    "role",
                    "tool_creator",
                    "tool_trusted",
                    "must_change_password",
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "created_by",
                )
            },
        ),
        ("Dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "display_name", "role", "password1", "password2")}),
    )


class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 0


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ["name", "county", "state", "contact_email", "trusted"]
    list_editable = ["trusted"]
    prepopulated_fields = {"slug": ("name",)}
    inlines = [MembershipInline]
