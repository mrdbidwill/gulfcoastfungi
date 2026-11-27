"""Events (BUILD_SPEC §4): one group per event; soft delete; every change audited in the views."""

from django.conf import settings
from django.db import models
from django.utils import timezone

from accounts.models import Group


class EventQuerySet(models.QuerySet):
    def live(self):
        return self.filter(deleted_at__isnull=True)

    def public(self):
        return self.live().filter(published=True)

    def upcoming(self):
        return self.filter(ends_at__gte=timezone.now())

    def past(self):
        return self.filter(ends_at__lt=timezone.now())


class Event(models.Model):
    group = models.ForeignKey(Group, on_delete=models.PROTECT, related_name="events")
    title = models.CharField(max_length=140)
    starts_at = models.DateTimeField("date and start time")
    ends_at = models.DateTimeField("end time")
    where = models.CharField(max_length=200, help_text="Shown publicly. Put meeting-point details in the description.")
    description = models.TextField(blank=True)
    contact_email = models.EmailField(blank=True, help_text="Leave blank to use the group's contact address")
    published = models.BooleanField(
        default=False, help_text="Unchecked saves a draft that only your group and admins can see"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    objects = EventQuerySet.as_manager()

    class Meta:
        ordering = ["starts_at"]

    def __str__(self):
        return f"{self.title} ({self.starts_at:%a %-d %b %Y})"

    @property
    def is_deleted(self):
        return self.deleted_at is not None

    @property
    def contact(self):
        return self.contact_email or self.group.contact_email

    def snapshot(self):
        return {
            "title": self.title,
            "starts_at": self.starts_at.isoformat(),
            "ends_at": self.ends_at.isoformat(),
            "where": self.where,
            "description": self.description,
            "contact_email": self.contact_email,
            "published": self.published,
            "group": self.group_id,
        }
